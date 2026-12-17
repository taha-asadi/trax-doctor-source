"""audio → user_patterns bridge — Phase 2A.3.

Maps the audio-analysis module outputs to the same flat `user_patterns`
dict the ReferenceComparison engine consumes. Fields the audio path
cannot infer (per-track bass syncopation, track count, EQ coverage,
voice-leading distribution) are simply absent — the comparison engine
already skips dimensions with no user value.

The result also carries an `analysis_source` marker so downstream
systems (frontend, scoring) can branch on data fidelity.
"""

from __future__ import annotations

from typing import Optional

from audio_analysis.audio_loader        import AudioFile
from audio_analysis.harmonic_analysis   import HarmonicResult
from audio_analysis.key_detection       import KeyResult
from audio_analysis.loudness_analysis   import LoudnessResult
from audio_analysis.spectral_analysis   import SpectralResult
from audio_analysis.stereo_analysis     import StereoResult
from audio_analysis.structure_detection import StructureResult
from audio_analysis.tempo_detection     import TempoResult


def build_user_patterns_from_audio(
    audio: AudioFile,
    tempo: TempoResult,
    key: KeyResult,
    structure: StructureResult,
    spectral: SpectralResult,
    loudness: LoudnessResult,
    stereo: Optional[StereoResult],
    harmonic: HarmonicResult,
) -> dict:
    """Build the flat user_patterns dict consumed by ReferenceComparison.

    Schema mirrors `analysis/user_patterns_builder.build_user_patterns()`
    (the .als path). Fields that audio cannot infer are absent rather
    than null so the engine's `if not in dict` check skips them cleanly.
    """
    harmonic_block: dict = {}
    if harmonic.chord_variety > 0:
        harmonic_block["unique_chords"] = harmonic.chord_variety
    if harmonic.harmonic_stagnation > 0:
        harmonic_block["harmonic_stagnation"] = harmonic.harmonic_stagnation

    rhythmic_block: dict = {"bpm": tempo.bpm}
    # Note: audio path doesn't separately resolve bass/kick syncopation,
    # so we deliberately omit those keys. The comparison engine will skip
    # the related dimensions and report fewer comparisons for audio
    # uploads — that's the right behavior for the data we have.

    structural_block: dict = {
        "section_count": structure.total_sections or len(structure.sections),
        "total_bars":    _duration_to_bars(audio.duration_seconds, tempo.bpm),
    }

    # Voice-leading isn't extracted from audio in v1 — leave empty.
    voice_leading_block: dict = {}

    # Production metrics: we know the loudness picture and stereo width.
    # We do NOT know track_count / eq_coverage from audio.
    production_block: dict = {}

    return {
        "harmonic":      harmonic_block,
        "rhythmic":      rhythmic_block,
        "structural":    structural_block,
        "voice_leading": voice_leading_block,
        "production":    production_block,
        # Marker downstream systems use to branch on data fidelity.
        "analysis_source": "audio",
    }


def _duration_to_bars(duration_sec: float, bpm: float,
                       beats_per_bar: int = 4) -> int:
    """Convert duration to bar count assuming 4/4. Audio doesn't carry
    time-signature info; 4/4 is overwhelmingly the dance-music default."""
    if bpm <= 0:
        return 0
    beats = duration_sec * (bpm / 60.0)
    return max(1, int(round(beats / beats_per_bar)))


__all__ = ["build_user_patterns_from_audio"]
