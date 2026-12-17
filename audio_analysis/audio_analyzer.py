"""AudioAnalyzer orchestrator — Phase 2A.3.

Runs the full audio analysis pipeline and packages the result in a shape
that main.py can serve through /analyze.

  load → loudness + spectral + stereo (acoustic)
       → tempo + key + structure + harmonic (MIR)
       → user_patterns bridge
       → final bundle

This module deliberately does NOT call the LLM analyzer — audio uploads
don't carry the per-track MIDI data analyze_project() needs. Future
phases can add an audio-specific LLM prompt; for now, audio uploads get
stats + scores + comparison + audio-specific metrics, and the comparison
engine's growth_opportunities drive the producer-facing roadmap.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional, Union

from audio_analysis.audio_loader        import AudioFile, AudioLoader, AudioLoadError
from audio_analysis.audio_to_user_patterns import build_user_patterns_from_audio
from audio_analysis.harmonic_analysis   import HarmonicResult, analyze_harmonic
from audio_analysis.key_detection       import KeyResult, detect_key
from audio_analysis.loudness_analysis   import LoudnessResult, analyze_loudness
from audio_analysis.spectral_analysis   import SpectralResult, analyze_spectral
from audio_analysis.stereo_analysis     import StereoResult, analyze_stereo
from audio_analysis.structure_detection import StructureResult, detect_structure
from audio_analysis.tempo_detection     import TempoResult, detect_tempo


logger = logging.getLogger(__name__)


@dataclass
class AudioAnalysisResult:
    """Bundle returned by AudioAnalyzer.analyze()."""
    user_patterns:    dict
    audio_specific:   dict
    metadata:         dict
    raw: dict        = field(default_factory=dict)
    # The loaded AudioFile is retained on the result so downstream
    # consumers (e.g. Phase 2B MixAnalysis) can run additional analyses
    # that need raw samples without re-loading the file.
    audio:            Optional[AudioFile] = None

    def to_dict(self) -> dict:
        return {
            "user_patterns":  dict(self.user_patterns),
            "audio_specific": dict(self.audio_specific),
            "metadata":       dict(self.metadata),
            "raw":            dict(self.raw),
        }


class AudioAnalyzer:
    """High-level pipeline. Stateless — construct once, call .analyze() per file."""

    def __init__(self, loader: Optional[AudioLoader] = None):
        self.loader = loader or AudioLoader()

    # ── Public entry ──────────────────────────────────────────────────

    def analyze(self, source: Union[Path, str, bytes],
                  *, filename_hint: Optional[str] = None
                  ) -> AudioAnalysisResult:
        """Run the full pipeline. Source may be a path or raw bytes
        (in which case filename_hint is required for format detection)."""
        t0 = time.time()
        audio = self.loader.load_audio(source, filename_hint=filename_hint)
        t_load = time.time() - t0

        # Acoustic analyses (no librosa needed beyond loading)
        t1 = time.time()
        loudness = analyze_loudness(audio)
        spectral = analyze_spectral(audio)
        stereo   = analyze_stereo(audio)
        t_acoustic = time.time() - t1

        # MIR analyses (librosa-heavy)
        t2 = time.time()
        tempo = detect_tempo(audio)
        key   = detect_key(audio)
        t_tempo_key = time.time() - t2

        t3 = time.time()
        structure = detect_structure(audio)
        t_struct = time.time() - t3

        t4 = time.time()
        harmonic = analyze_harmonic(audio, detected_key=key)
        t_harm = time.time() - t4

        # Build the user_patterns bridge
        user_patterns = build_user_patterns_from_audio(
            audio, tempo, key, structure, spectral, loudness, stereo, harmonic,
        )

        audio_specific = self._build_audio_specific(
            loudness=loudness, spectral=spectral, stereo=stereo,
            structure=structure, tempo=tempo, key=key, harmonic=harmonic,
        )

        metadata = {
            "analysis_source":    "audio",
            "original_format":    audio.original_format,
            "duration_seconds":   round(audio.duration_seconds, 2),
            "sample_rate":        audio.sample_rate,
            "is_stereo_source":   audio.is_stereo_source,
            "timing_ms": {
                "load":     int(t_load * 1000),
                "acoustic": int(t_acoustic * 1000),
                "tempo_key": int(t_tempo_key * 1000),
                "structure": int(t_struct * 1000),
                "harmonic":  int(t_harm * 1000),
                "total":     int((time.time() - t0) * 1000),
            },
            "loader_notes": list(audio.notes),
        }

        return AudioAnalysisResult(
            user_patterns=user_patterns,
            audio_specific=audio_specific,
            metadata=metadata,
            raw={
                "tempo":     tempo.to_dict(),
                "key":       key.to_dict(),
                "structure": structure.to_dict(),
                "spectral":  spectral.to_dict(),
                "loudness":  loudness.to_dict(),
                "stereo":    stereo.to_dict() if stereo else None,
                "harmonic":  harmonic.to_dict(),
            },
            audio=audio,
        )

    # ── audio_specific section builder ────────────────────────────────

    @staticmethod
    def _build_audio_specific(*,
                                loudness:  LoudnessResult,
                                spectral:  SpectralResult,
                                stereo:    Optional[StereoResult],
                                structure: StructureResult,
                                tempo:     TempoResult,
                                key:       KeyResult,
                                harmonic:  HarmonicResult,
                                ) -> dict:
        """Compose the response.audio_specific dict the frontend renders
        as the audio-mode-only sections."""
        return {
            "lufs_integrated":    loudness.integrated_lufs,
            "true_peak_dbtp":     loudness.true_peak_dbtp,
            "loudness_range_lu":  loudness.loudness_range_lu,
            "streaming_compatibility": {
                "targets":           dict(loudness.streaming_target_match),
                "over_compressed":   loudness.is_over_compressed,
                "under_compressed":  loudness.is_under_compressed,
                "notes":             list(loudness.notes),
            },
            "mix_balance": {
                "bass_energy_db":     spectral.bass_energy_db,
                "low_mid_energy_db":  spectral.low_mid_energy_db,
                "mid_energy_db":      spectral.mid_energy_db,
                "high_mid_energy_db": spectral.high_mid_energy_db,
                "treble_energy_db":   spectral.treble_energy_db,
                "is_muddy":           spectral.is_muddy,
                "is_thin":            spectral.is_thin,
                "is_harsh":           spectral.is_harsh,
                "spectral_centroid_mean": spectral.spectral_centroid_mean,
            },
            "stereo": stereo.to_dict() if stereo else None,
            "tempo": {
                "bpm":            tempo.bpm,
                "confidence":     tempo.confidence,
                "is_stable":      tempo.is_stable,
                "variations":     list(tempo.bpm_variations),
            },
            "key": {
                "key":            key.key,
                "mode":           key.mode,
                "confidence":     key.confidence,
                "second_best":    dict(key.second_best),
            },
            "structure": {
                "sections":       [s.to_dict() for s in structure.sections],
                "total_sections": structure.total_sections,
            },
            "harmonic_confidence": harmonic.confidence,
            "modal_character":     harmonic.modal_character,
            "chord_progression":   [c.to_dict() for c in harmonic.chord_progression],
        }


__all__ = ["AudioAnalyzer", "AudioAnalysisResult", "AudioLoadError"]
