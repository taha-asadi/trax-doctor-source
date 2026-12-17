"""Abstract base class for all TRAX asset generators.

Concrete subclasses (ChordReharmonizer, BassGenerator, MelodyAlternative)
implement `generate()` returning a dict[OutputMode, Path] keyed by the
output modes the caller requested. The base class provides:

  - construction with KnowledgeBaseQuery + NitoniaQuery preloaded
  - _write_outputs(): dispatches MIDI-data + sample/preset refs to the
    appropriate output writer per requested mode, raising
    NotImplementedYetError for unsupported modes
  - _generate_output_filename(): consistent naming convention
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Sequence

from generators.generation_context  import GenerationContext
from generators.knowledge_base_query import KnowledgeBaseQuery
from generators.nitonia_query        import NitoniaQuery
from generators.output_modes         import (
    NotImplementedYetError, OutputMode, SUPPORTED_OUTPUT_MODES,
)
from generators.output_writers       import (
    NoteEvent, write_audio, write_ableton, write_midi, write_preset,
)


logger = logging.getLogger(__name__)

_REPO_ROOT       = Path(__file__).resolve().parent.parent
_DEFAULT_KB_ROOT = _REPO_ROOT / "knowledge_base"


class BaseGenerator(ABC):
    """Abstract foundation for chord/bass/melody/etc generators."""

    # Concrete subclasses override with a short snake_case identifier used
    # in output filenames (e.g. "chord_reharmonizer", "bass_line").
    generator_name: str = "base"

    def __init__(self,
                 knowledge_base_path: Path = _DEFAULT_KB_ROOT,
                 nitonia_index_path:  Optional[Path] = None,
                 *,
                 load_nitonia: bool = True):
        """Args:
          knowledge_base_path: directory containing patterns/_manifest.json
          nitonia_index_path:  override location of Nitonia INDEX.json
          load_nitonia:        skip NitoniaQuery load (useful for tests
                               that don't need it, or for generators that
                               only consume the pattern knowledge base)
        """
        self.kb       = KnowledgeBaseQuery(knowledge_base_path)
        self.nitonia: Optional[NitoniaQuery]
        if load_nitonia:
            try:
                if nitonia_index_path:
                    self.nitonia = NitoniaQuery(nitonia_index_path)
                else:
                    self.nitonia = NitoniaQuery()
            except FileNotFoundError:
                logger.warning("Nitonia INDEX.json not found — Nitonia queries disabled")
                self.nitonia = None
        else:
            self.nitonia = None

    @abstractmethod
    def generate(self, context: GenerationContext) -> dict[OutputMode, list[Path]]:
        """Produce variations and write outputs in every mode the context
        requests.

        Returns: dict mapping OutputMode → list of output file paths
        (one per variation).
        """
        ...

    # ── Output dispatch helper ──────────────────────────────────────────

    def _write_outputs(self,
                       midi_notes: Sequence[NoteEvent],
                       context: GenerationContext,
                       variation_idx: int,
                       *,
                       output_dir: Path,
                       sample_ids:  Optional[Sequence[str]] = None,
                       preset_id:   Optional[str]            = None,
                       ) -> dict[OutputMode, Path]:
        """Write one variation in every mode in context.output_modes.

        Raises NotImplementedYetError when context.output_modes contains a
        mode not in SUPPORTED_OUTPUT_MODES.
        """
        results: dict[OutputMode, Path] = {}
        output_dir = Path(output_dir)

        for mode in context.output_modes:
            if mode == OutputMode.MIDI:
                fname = self._generate_output_filename(context, variation_idx, ext=".mid")
                results[mode] = write_midi(
                    midi_notes,
                    key=context.user_key,
                    bpm=context.user_bpm,
                    output_path=output_dir / fname,
                    track_name=f"{self.generator_name} v{variation_idx + 1}",
                )
            elif mode == OutputMode.AUDIO:
                # write_audio raises NotImplementedYetError — let it propagate
                fname = self._generate_output_filename(context, variation_idx, ext=".wav")
                write_audio(midi_notes, sample_ids or [], preset_id,
                            output_path=output_dir / fname)
            elif mode == OutputMode.PRESET:
                fname = self._generate_output_filename(context, variation_idx, ext=".fxp")
                write_preset(preset_id, output_path=output_dir / fname)
            elif mode == OutputMode.ABLETON:
                fname = self._generate_output_filename(context, variation_idx, ext=".als")
                write_ableton(midi_notes, sample_ids or [],
                              output_path=output_dir / fname)
            else:
                # New OutputMode added but writer not wired up — fail loudly
                raise NotImplementedYetError(mode)

        return results

    # ── Output filename convention ─────────────────────────────────────

    _SAFE_RE = re.compile(r"[^A-Za-z0-9_]+")

    def _generate_output_filename(self,
                                  context: GenerationContext,
                                  variation_idx: int,
                                  *,
                                  ext: str = ".mid") -> str:
        """Convention: {generator}_{genre}_{key}_{bpm}_v{idx}{ext}.

        All segments sanitized to [A-Za-z0-9_] so the filename works on
        every filesystem and downloads cleanly through browsers."""
        key_segment = self._SAFE_RE.sub("", context.user_key.replace(" ", "_"))
        genre_segment = self._SAFE_RE.sub("_", context.detected_genre)
        return (
            f"{self.generator_name}_{genre_segment}_"
            f"{key_segment}_{context.user_bpm}bpm_"
            f"v{variation_idx + 1}{ext}"
        )

    # ── Convenience for filtering modes ─────────────────────────────────

    def _supported_modes(self, context: GenerationContext) -> list[OutputMode]:
        """The subset of context.output_modes that this Phase implements."""
        return [m for m in context.output_modes if m in SUPPORTED_OUTPUT_MODES]
