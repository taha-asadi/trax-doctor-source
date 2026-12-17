"""TRAX generator architecture — Phase 2A.1.1.

Foundation layer for roadmap-action assets. Concrete asset producers:

  ChordReharmonizer  — MIDI variations of chord progressions (Phase 2A.1.2)
  BassGenerator      — MIDI bass-line variations (Phase 2A.1.3)
  MelodyDirection    — prose direction for melody work (Phase 2A.1.4)

ADR-018: Melody-related roadmap actions ship as prose direction, not MIDI.
Three iterations of rule-based melody MIDI generation failed listening
review; competing with ML melody systems would require training
infrastructure outside scope. TRAX's value on melody is analytical
direction (what to try, why, what targets to hit), not finished output.

The MIDI-output interface still supports four modes (MIDI / AUDIO /
PRESET / ABLETON) so TRAX Remix can extend chord/bass without refactoring.
See ADR-012 for the multi-output-mode rationale.
"""

from generators.base                import BaseGenerator
from generators.bass_generator      import BassGenerator
from generators.chord_parser        import ChordParseError, ChordSpec, parse_chord
from generators.chord_reharmonizer  import ChordReharmonizer
from generators.generation_context  import GenerationContext, KNOWN_GENRES, KNOWN_SECTIONS
from generators.knowledge_base_query import KnowledgeBaseQuery
from generators.melody_direction    import DirectionResponse, MelodyDirection
from generators.nitonia_query       import NitoniaQuery
from generators.output_modes        import OutputMode, SUPPORTED_OUTPUT_MODES, NotImplementedYetError
from generators.output_writers      import write_midi, write_audio, write_preset, write_ableton

__all__ = [
    "BaseGenerator",
    "BassGenerator",
    "ChordParseError",
    "ChordReharmonizer",
    "ChordSpec",
    "DirectionResponse",
    "GenerationContext",
    "KnowledgeBaseQuery",
    "MelodyDirection",
    "NitoniaQuery",
    "OutputMode",
    "SUPPORTED_OUTPUT_MODES",
    "NotImplementedYetError",
    "KNOWN_GENRES",
    "KNOWN_SECTIONS",
    "parse_chord",
    "write_midi",
    "write_audio",
    "write_preset",
    "write_ableton",
]
