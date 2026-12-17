"""Reference comparison engine — Phase 2A.2 (ADR-020).

Compares a user track's measured patterns to the genre's normative
percentile bands from the 19-genre knowledge base, and turns each
dimension into a producer-facing comparison result.

Pipeline:
  1. Caller builds a flat `user_patterns` dict (see user_patterns_builder)
     with measured values per dimension key.
  2. ReferenceComparison.compare(user_patterns, genre) walks each dimension
     it knows how to compare, reading p25/p50/p75 from the KB and
     determining position via percentile bands + IQR fences.
  3. genre_signatures.is_in_signature_range() flags style signatures —
     dimensions where being inside a specific band is the genre's
     deliberate identity, not a growth opportunity.
  4. comparison_narratives produces plain-language insight + optional
     actionable_suggestion text for each dimension.
  5. Result rolls up into ComparisonResult with three convenience buckets:
     standout_strengths, growth_opportunities, style_signatures.

The engine is intentionally tolerant: missing user values are skipped
(no DimensionComparison emitted), missing KB data is skipped, unknown
genres degrade to "no comparison available." Producers never see a
crash; they may just see fewer dimensions for low-sample genres.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional

from analysis.comparison_narratives import insight_for, suggestion_for
from analysis.genre_signatures      import get_signature, is_in_signature_range


logger = logging.getLogger(__name__)


# ── Position labels ────────────────────────────────────────────────────────

POSITION_WITHIN  = "within_range"
POSITION_BELOW   = "below_range"
POSITION_ABOVE   = "above_range"
POSITION_X_LOW   = "extreme_low"
POSITION_X_HIGH  = "extreme_high"


def _classify_position(value: float, p25: float, p50: float, p75: float) -> str:
    """Percentile-band classification with IQR fences for extremes.

    Returns one of: within_range / below_range / above_range / extreme_low / extreme_high.
    """
    iqr = max(p75 - p25, 1e-9)
    lo_fence = p25 - 2 * iqr
    hi_fence = p75 + 2 * iqr
    if value < lo_fence:
        return POSITION_X_LOW
    if value > hi_fence:
        return POSITION_X_HIGH
    if value < p25:
        return POSITION_BELOW
    if value > p75:
        return POSITION_ABOVE
    return POSITION_WITHIN


def _percentile_within(value: float, p25: float, p50: float, p75: float) -> float:
    """Approximate the user's percentile in the KB distribution using
    linear interpolation between the three quartile anchors. Clamps to
    [0, 1] outside the range."""
    if value <= p25:
        # 0-25th percentile: extrapolate from a notional p0 = p25 - (p50 - p25)
        p0 = p25 - max(p50 - p25, 1e-9)
        if value <= p0:
            return 0.0
        return 0.25 * (value - p0) / (p25 - p0)
    if value <= p50:
        return 0.25 + 0.25 * (value - p25) / max(p50 - p25, 1e-9)
    if value <= p75:
        return 0.50 + 0.25 * (value - p50) / max(p75 - p50, 1e-9)
    # 75-100th: extrapolate from a notional p100 = p75 + (p75 - p50)
    p100 = p75 + max(p75 - p50, 1e-9)
    if value >= p100:
        return 1.0
    return 0.75 + 0.25 * (value - p75) / (p100 - p75)


# ── Dataclasses ────────────────────────────────────────────────────────────

@dataclass
class DimensionComparison:
    dimension_key:         str
    dimension_name:        str
    icon:                  str
    user_value:            Any
    genre_norm_p25:        float
    genre_norm_p50:        float
    genre_norm_p75:        float
    user_percentile:       float
    position:              str
    insight:               str
    actionable_suggestion: Optional[str] = None
    is_style_signature:    bool = False
    pattern_family:        str = ""           # 'harmonic' | 'rhythmic' | 'structural' | 'melodic' | 'voice_leading' | 'production'

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ComparisonResult:
    overall_genre_fit:     float
    detected_genre:        str
    dimensions:            list[DimensionComparison] = field(default_factory=list)
    standout_strengths:    list[str]                  = field(default_factory=list)
    growth_opportunities:  list[str]                  = field(default_factory=list)
    style_signatures:      list[str]                  = field(default_factory=list)
    kb_low_sample:         bool                       = False
    skipped_dimensions:    list[str]                  = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "overall_genre_fit":    self.overall_genre_fit,
            "detected_genre":       self.detected_genre,
            "dimensions":           [d.to_dict() for d in self.dimensions],
            "standout_strengths":   list(self.standout_strengths),
            "growth_opportunities": list(self.growth_opportunities),
            "style_signatures":     list(self.style_signatures),
            "kb_low_sample":        self.kb_low_sample,
            "skipped_dimensions":   list(self.skipped_dimensions),
        }


# ── Dimension registry ─────────────────────────────────────────────────────
# Each entry: dimension_key → (display name, icon, pattern family, KB path)
# KB path is a dotted lookup against the loaded KB JSON; see _kb_lookup below.

@dataclass(frozen=True)
class _DimensionSpec:
    key:            str
    display:        str
    icon:           str
    family:         str
    user_path:      str       # dotted path in user_patterns
    kb_file:        str       # which *.json under by_genre/{genre}/
    kb_path:        str       # dotted path inside that file's quartile dict


# user_path defaults (callers can override via user_patterns nesting):
_DIMENSIONS: list[_DimensionSpec] = [
    # ── Harmonic ────────────────────────────────────────────────────────
    _DimensionSpec(
        key="unique_chord_count", display="Harmonic Variety", icon="🎵",
        family="harmonic", user_path="harmonic.unique_chords",
        kb_file="harmonic_motion.json", kb_path="chord_variety_norm",
    ),
    _DimensionSpec(
        key="harmonic_stagnation", display="Harmonic Stagnation", icon="🎶",
        family="harmonic", user_path="harmonic.harmonic_stagnation",
        kb_file="harmonic_motion.json", kb_path="stagnation_threshold_norm",
    ),
    # ── Rhythmic ────────────────────────────────────────────────────────
    _DimensionSpec(
        key="bass_syncopation", display="Bass Syncopation", icon="🥁",
        family="rhythmic", user_path="rhythmic.bass_syncopation",
        kb_file="rhythmic_profile.json", kb_path="per_element.bass.syncopation_norm",
    ),
    _DimensionSpec(
        key="bass_density", display="Bass Density", icon="🥁",
        family="rhythmic", user_path="rhythmic.bass_notes_per_bar",
        kb_file="rhythmic_profile.json", kb_path="per_element.bass.notes_per_bar_norm",
    ),
    _DimensionSpec(
        key="kick_density", display="Kick Density", icon="🦶",
        family="rhythmic", user_path="rhythmic.kick_notes_per_bar",
        kb_file="rhythmic_profile.json", kb_path="per_element.kick.notes_per_bar_norm",
    ),
    _DimensionSpec(
        key="bpm", display="Tempo", icon="⏱",
        family="rhythmic", user_path="rhythmic.bpm",
        kb_file="rhythmic_profile.json", kb_path="bpm_norm",
    ),
    # ── Structural ──────────────────────────────────────────────────────
    _DimensionSpec(
        key="section_count", display="Section Count", icon="📐",
        family="structural", user_path="structural.section_count",
        kb_file="structural_template.json", kb_path="section_count_norm",
    ),
    _DimensionSpec(
        key="total_bars", display="Track Length", icon="📐",
        family="structural", user_path="structural.total_bars",
        kb_file="structural_template.json", kb_path="total_bars_norm",
    ),
    # ── Voice leading ───────────────────────────────────────────────────
    _DimensionSpec(
        key="voice_leading_common_tone", display="Common-Tone Voice Leading", icon="🎼",
        family="voice_leading", user_path="voice_leading.common_tone_pct",
        kb_file="voice_leading.json", kb_path="common_motions.common_tone",
    ),
    # ── Production ──────────────────────────────────────────────────────
    _DimensionSpec(
        key="track_count", display="Track Count", icon="🎛",
        family="production", user_path="production.track_count",
        kb_file="production_pattern.json", kb_path="track_count_norm",
    ),
    _DimensionSpec(
        key="eq_coverage", display="EQ Coverage", icon="🎛",
        family="production", user_path="production.eq_coverage",
        kb_file="production_pattern.json", kb_path="eq_coverage_norm",
    ),
    _DimensionSpec(
        key="compression_coverage", display="Compression Coverage", icon="🎛",
        family="production", user_path="production.compression_coverage",
        kb_file="production_pattern.json", kb_path="compression_coverage_norm",
    ),
]


# ── Engine ─────────────────────────────────────────────────────────────────

_REPO_ROOT       = Path(__file__).resolve().parent.parent
_DEFAULT_KB_ROOT = _REPO_ROOT / "knowledge_base"


class ReferenceComparison:
    """Stateless comparison engine. Construct once, call .compare() per request."""

    def __init__(self, knowledge_base_path: Path = _DEFAULT_KB_ROOT):
        self.kb_root = Path(knowledge_base_path)
        self._kb_cache: dict[tuple[str, str], Optional[dict]] = {}
        self._low_sample = self._load_low_sample()

    def _load_low_sample(self) -> set[str]:
        manifest = self.kb_root / "patterns" / "_manifest.json"
        if not manifest.exists():
            return set()
        try:
            data = json.loads(manifest.read_text())
            return set(data.get("low_sample_genres", []))
        except Exception:
            return set()

    @staticmethod
    def _slugify_genre(genre: str) -> str:
        # genre_detector emits display-form keys ("Progressive Trance");
        # knowledge_base folders + low-sample manifest use snake_case
        # slugs ("progressive_trance"). Normalize at every boundary so
        # the engine never returns dims=[] from a string-form mismatch.
        return genre.strip().lower().replace(" ", "_").replace("-", "_")

    def _kb_load(self, genre: str, kb_file: str) -> Optional[dict]:
        slug = self._slugify_genre(genre)
        key = (slug, kb_file)
        if key in self._kb_cache:
            return self._kb_cache[key]
        path = self.kb_root / "patterns" / "by_genre" / slug / kb_file
        result = None
        if path.exists():
            try:
                result = json.loads(path.read_text())
            except Exception as e:
                logger.warning("Failed to load KB file %s: %s", path, e)
        else:
            logger.info(
                "KB miss: genre=%r slug=%r file=%r — dimension will be skipped",
                genre, slug, kb_file,
            )
        self._kb_cache[key] = result
        return result

    @staticmethod
    def _path_lookup(d: dict, dotted: str) -> Any:
        cur = d
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
        return cur

    # ── compare_* methods (one per pattern family) ──────────────────────
    # Each compares the relevant dimensions and returns a list[DimensionComparison].
    # Note: these are public for direct testability, but the main entry point is .compare().

    def compare_harmonic_motion(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "harmonic")

    def compare_rhythmic_profile(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "rhythmic")

    def compare_structural_template(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "structural")

    def compare_melodic_contour(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "melodic")

    def compare_voice_leading(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "voice_leading")

    def compare_production_pattern(self, user_patterns: dict, genre: str) -> list[DimensionComparison]:
        return self._compare_family(user_patterns, genre, "production")

    def _compare_family(self, user_patterns: dict, genre: str,
                          family: str) -> list[DimensionComparison]:
        out: list[DimensionComparison] = []
        for spec in _DIMENSIONS:
            if spec.family != family:
                continue
            cmp = self._compare_one(spec, user_patterns, genre)
            if cmp is not None:
                out.append(cmp)
        return out

    def _compare_one(self, spec: _DimensionSpec, user_patterns: dict,
                       genre: str) -> Optional[DimensionComparison]:
        user_value = self._path_lookup(user_patterns, spec.user_path)
        if user_value is None:
            return None
        # Coerce numerics
        try:
            user_value_num = float(user_value)
        except (TypeError, ValueError):
            return None

        kb_doc = self._kb_load(genre, spec.kb_file)
        if not kb_doc:
            return None
        kb_norm = self._path_lookup(kb_doc, spec.kb_path)
        if not isinstance(kb_norm, dict):
            # Some KB fields are scalars (e.g. common_motions.common_tone = 0.68).
            # Treat them as point estimates and synthesize a narrow band so the
            # engine can still report position.
            if isinstance(kb_norm, (int, float)):
                center = float(kb_norm)
                span = max(0.05, center * 0.15)
                kb_norm = {"p25": center - span, "p50": center, "p75": center + span}
            else:
                return None

        p25 = kb_norm.get("p25")
        p50 = kb_norm.get("p50")
        p75 = kb_norm.get("p75")
        if p25 is None or p50 is None or p75 is None:
            return None

        position = _classify_position(user_value_num, p25, p50, p75)
        user_pct = _percentile_within(user_value_num, p25, p50, p75)

        signature = get_signature(genre, spec.key)
        in_sig = is_in_signature_range(genre, spec.key, user_value_num)

        insight = insight_for(
            spec.key, spec.display, position=position,
            user_value=user_value_num, p25=p25, p50=p50, p75=p75,
            genre=genre, is_signature=in_sig,
            signature_description=(signature or {}).get("description") if in_sig else None,
        )
        sugg = suggestion_for(
            spec.key, spec.display, position=position,
            user_value=user_value_num, p25=p25, p50=p50, p75=p75,
            genre=genre, is_signature=in_sig,
        )
        return DimensionComparison(
            dimension_key=spec.key,
            dimension_name=spec.display,
            icon=spec.icon,
            user_value=user_value,
            genre_norm_p25=float(p25),
            genre_norm_p50=float(p50),
            genre_norm_p75=float(p75),
            user_percentile=round(user_pct, 3),
            position=position,
            insight=insight,
            actionable_suggestion=sugg,
            is_style_signature=in_sig,
            pattern_family=spec.family,
        )

    # ── Top-level entry ────────────────────────────────────────────────

    def compare(self, user_patterns: dict, detected_genre: str) -> ComparisonResult:
        """Run all dimension comparisons for a user track, returning a
        ComparisonResult bundle ready for the API response."""
        dims: list[DimensionComparison] = []
        skipped: list[str] = []
        for spec in _DIMENSIONS:
            cmp = self._compare_one(spec, user_patterns, detected_genre)
            if cmp is None:
                skipped.append(spec.key)
            else:
                dims.append(cmp)

        overall_fit = self._overall_fit_score(dims)
        strengths     = self._collect_strengths(dims)
        opportunities = self._collect_opportunities(dims)
        signatures    = self._collect_signatures(dims)

        return ComparisonResult(
            overall_genre_fit=overall_fit,
            detected_genre=detected_genre,
            dimensions=dims,
            standout_strengths=strengths,
            growth_opportunities=opportunities,
            style_signatures=signatures,
            kb_low_sample=(self._slugify_genre(detected_genre) in self._low_sample),
            skipped_dimensions=skipped,
        )

    @staticmethod
    def _overall_fit_score(dims: list[DimensionComparison]) -> float:
        """Aggregate genre fit: average of per-dimension proximity to p50.
        Dimensions marked style-signature contribute full credit when in range."""
        if not dims:
            return 0.0
        scores: list[float] = []
        for d in dims:
            if d.is_style_signature:
                scores.append(1.0)
                continue
            # Distance from the genre median, normalized by IQR. Within-range
            # earns at least 0.7; extreme positions earn 0.2.
            iqr = max(d.genre_norm_p75 - d.genre_norm_p25, 1e-9)
            try:
                u = float(d.user_value)
            except (TypeError, ValueError):
                continue
            distance = abs(u - d.genre_norm_p50) / iqr
            if d.position == POSITION_WITHIN:
                scores.append(max(0.7, 1.0 - distance * 0.3))
            elif d.position in (POSITION_BELOW, POSITION_ABOVE):
                scores.append(max(0.4, 0.7 - distance * 0.15))
            else:
                scores.append(0.2)
        if not scores:
            return 0.0
        return round(sum(scores) / len(scores), 3)

    @staticmethod
    def _collect_strengths(dims: list[DimensionComparison]) -> list[str]:
        """Dimensions where the user lands in the genre norm band — these are
        what the producer is already nailing."""
        return [
            f"{d.dimension_name}: {d.insight}"
            for d in dims
            if d.position == POSITION_WITHIN and not d.is_style_signature
        ][:6]

    @staticmethod
    def _collect_opportunities(dims: list[DimensionComparison]) -> list[str]:
        """Dimensions outside the norm + not a confirmed signature."""
        out: list[str] = []
        for d in dims:
            if d.is_style_signature:
                continue
            if d.position == POSITION_WITHIN:
                continue
            line = f"{d.dimension_name}: {d.insight}"
            if d.actionable_suggestion:
                line += f"  →  {d.actionable_suggestion}"
            out.append(line)
        return out[:6]

    @staticmethod
    def _collect_signatures(dims: list[DimensionComparison]) -> list[str]:
        return [f"{d.dimension_name}: {d.insight}" for d in dims if d.is_style_signature]


__all__ = [
    "ReferenceComparison",
    "ComparisonResult",
    "DimensionComparison",
    "POSITION_WITHIN", "POSITION_BELOW", "POSITION_ABOVE",
    "POSITION_X_LOW", "POSITION_X_HIGH",
]
