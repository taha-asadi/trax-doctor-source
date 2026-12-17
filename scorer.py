"""
TRAX Score calibration (Phase 1B, locked-in 2026-05-10).

The 6-dimension TRAX score is the headline credibility number. The math here
is intentionally honest about strong inputs — full mix execution + sidechain +
master limiter + 75%+ drum processing IS A-territory in real producer reality.
Producers who hit all those signals are doing the work.

Reference target ranges this calibration was designed to produce:

  Beginner project (30 tracks, no master processing, harmonic mess):
      → 3-4   (D / D+ band)
  Solid first demo (4 drums + 2 bass, weak mix, no vocals):
      → 5-6   (C / C+ band)
  Polished demo with FULL mix execution (limiter + sidechain + 75%+ drum proc):
      → 8-8.5 (A- / A band)
      [Note: the formula reads "polished" as A-territory because real polished
       demos that hit all those signals ARE top-10%. Most "polished demos"
       in the wild don't actually achieve all of them.]
  Lange remix as-uploaded (this calibration's real-world reference point):
      → 6-7   (B- / B band)  [validated at 6.5]
  Lange + all critical/high actions completed:
      → 7.5-8.5 (B+ / A- band)
  Sparse minimal excellent (Eric Prydz / Cattaneo style, perfect execution):
      → 8-8.5 (A- / A band)
  Over-engineered with great mix BUT harmonic mess (45%+ pitch dominance):
      → 6-7   (B- / B band)
  Industry-defining (Above & Beyond / Drifting Away level):
      → 9-9.5 (A+ band, just below cap)
  Theoretical perfect:
      → 9.5   (cap — formula does not allow above)
  TRAX 10.0:
      → essentially impossible by design

Grade boundaries (Phase 1B):
  A+ ≥ 9.5  (essentially impossible)
  A  ≥ 8.5  (industry-defining)
  A- ≥ 8.0  (top 10% of submissions)
  B+ ≥ 7.5  (release-ready)
  B  ≥ 7.0  (close to release, work required)
  B- ≥ 6.5  (solid demo, multiple issues)
  C+ ≥ 6.0  (developing track, needs work)
  C  ≥ 5.0  (early stage)
  D  ≥ 4.0  (beginner / draft)
  F   < 4.0 (not yet a track)

The 6 dimensions: arrangement, harmony, groove, completion, complexity (state-based),
mix (NEW). Total = mean of all 6, where complexity contributes its numeric value
(BELOW=7, AT=9, ABOVE=7) so both extremes penalize equally vs hitting genre norm.

Key structural choices:
  - score_project takes genre_name to drive duration band (Arrangement) and
    track-count band (Complexity). Pass the genre_detector.detect output.
  - Mix dimension hard-caps at 4.5 when no master limiter is detected anywhere
    in the session. Releasing without a limiter is technically un-distributable.
  - Complexity is state-based ("below"|"at"|"above"), not a 0-10 score. The
    frontend renders a pill, not a number, for this dimension.
  - Sidechain detection is plugin-presence proxy (LFOTool / sidechain keywords),
    ceiling at 7.5/10. Verified explicit-routing detection is deferred to a
    later phase that does deeper .als parsing.
  - Validation harness lives at /tmp/phase1b_validate.py; rerun whenever the
    calibration changes to verify the reference targets still hold.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Literal

from als_parser import ProjectData


# ── Genre norm tables ─────────────────────────────────────────────────────────
# Hardcoded for now per Phase 1B-2 sign-off; refine with reference-catalog
# data in Phase 6. Keys MUST match genre_detector.GENRE_PROFILES names exactly.

GENRE_DURATION_BAND: dict[str, tuple[float, float]] = {
    "Progressive Trance": (6.0, 9.0),
    "Tech House":         (5.0, 7.0),
    "Melodic Techno":     (6.0, 8.0),
    "Deep House":         (5.0, 7.0),
    "Big Room EDM":       (3.0, 4.0),
    "Drum and Bass":      (4.0, 5.0),
    "Techno":             (5.0, 9.0),
    "Lo-Fi Hip Hop":      (2.0, 3.0),
    "Future Bass":        (3.0, 4.0),
    "Ambient":            (5.0, 15.0),
}
_DEFAULT_DURATION_BAND: tuple[float, float] = (4.0, 8.0)

GENRE_TRACK_COUNT_BAND: dict[str, tuple[int, int]] = {
    "Progressive Trance": (50, 70),
    "Tech House":         (25, 40),
    "Melodic Techno":     (30, 50),
    "Deep House":         (25, 40),
    "Big Room EDM":       (35, 55),
    "Drum and Bass":      (30, 50),
    "Techno":             (25, 45),
    "Lo-Fi Hip Hop":      (15, 30),
    "Future Bass":        (35, 55),
    "Ambient":            (15, 35),
}
_DEFAULT_TRACK_BAND: tuple[int, int] = (30, 60)

# Plugin keyword detectors (lowercase substring match)
_SIDECHAIN_KEYWORDS = {"lfotool", "sidechain", "kickstart", "duck"}


# ── ProjectScore (6 dimensions per Phase 1B sign-off) ─────────────────────────

ComplexityState = Literal["below", "at", "above"]


@dataclass
class ProjectScore:
    arrangement: float
    harmony: float
    groove: float
    completion: float
    complexity_state: ComplexityState   # "below" | "at" | "above" — frontend renders pill
    complexity_numeric: float           # 7.0 | 9.0 | 7.0 — used by total math
    mix: float
    has_master_limiter: bool = False    # surfaced so frontend can build diagnostic tooltips

    @property
    def total(self) -> float:
        return round(
            (self.arrangement + self.harmony + self.groove + self.completion +
             self.complexity_numeric + self.mix) / 6.0,
            1,
        )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _duration_minutes(data: ProjectData) -> float:
    return (data.arrangement_length_bars * data.time_signature_numerator) / max(data.bpm, 1.0)


def _has_master_limiter(data: ProjectData) -> bool:
    """als_parser only iterates MidiTrack/AudioTrack/ReturnTrack/GroupTrack —
    the actual MasterTrack is not currently parsed as a TrackInfo. As a
    proxy, treat 'any limiter anywhere in the session' as evidence of
    limiter discipline. False negative on a master Pro-L 2 we can't see is
    fine; false positive on a track-level limiter without master discipline
    is also acceptable since per-track limiting is a real pattern.
    """
    return any(t.has_limiter for t in data.tracks)


def _has_plugin_keyword(track, keywords: set[str]) -> bool:
    for p in track.plugin_names:
        pl = p.lower()
        if any(k in pl for k in keywords):
            return True
    return False


def _sidechain_quality(data: ProjectData) -> float:
    """Plugin-presence proxy for sidechain detection (LFOTool, sidechain plugins).
    Per Flag 3 sign-off: plugin-presence-proxy ceiling at 7.5 (not 9.0).
    Verified explicit routing detection is deferred to a later phase.
    """
    bass = [t for t in data.tracks if t.category == "bass"]
    if not bass:
        return 5.0  # no bass to measure — neutral

    bass_with_sc = sum(1 for t in bass if _has_plugin_keyword(t, _SIDECHAIN_KEYWORDS))

    # Group tracks named *bass* with sidechain plugin in chain
    bass_groups = [t for t in data.tracks
                   if t.track_type == "group" and "bass" in t.name.lower()]
    group_has_sc = any(_has_plugin_keyword(t, _SIDECHAIN_KEYWORDS) for t in bass_groups)

    # Tier 1: ≥50% of bass tracks have sidechain AND group has it too
    if group_has_sc and bass_with_sc >= len(bass) / 2:
        return 7.5
    # Tier 2: group has it OR at least one bass has it
    if group_has_sc or bass_with_sc >= 1:
        return 5.0
    # Tier 3: nothing detected
    return 2.0


def _drum_processing_score(data: ProjectData) -> float:
    drums = [t for t in data.tracks if t.category == "drums"]
    if not drums:
        return 5.0  # no drums detected — neutral
    n_proc = sum(1 for t in drums if t.has_eq or t.has_compressor)
    pct = n_proc / len(drums)
    if pct >= 0.90: return 10.0
    if pct >= 0.70: return 7.0 + (pct - 0.70) * 15.0   # 70% → 7, 90% → 10
    if pct >= 0.50: return 4.0 + (pct - 0.50) * 15.0   # 50% → 4, 70% → 7
    if pct >= 0.30: return 2.0 + (pct - 0.30) * 10.0   # 30% → 2, 50% → 4
    return pct * 6.67                                   # 0% → 0, 30% → 2


def _kick_presence_score(data: ProjectData) -> float:
    """Named 'kick' track that's processed (key-matched kick is the Tasadi rule)."""
    drums = [t for t in data.tracks if t.category == "drums"]
    kicks = [t for t in drums if "kick" in t.name.lower()]
    if not kicks:
        return 4.0  # no named kick (sample-based) — can't verify
    if any(t.has_eq or t.has_compressor for t in kicks):
        return 10.0
    return 5.0


def _section_completeness(data: ProjectData) -> float:
    """How many of {intro, build, drop, breakdown, outro} appear in detected sections."""
    expected = {"intro", "build", "drop", "breakdown", "outro"}
    sec_chords = data.harmonic_journey.get("section_chords", []) if data.harmonic_journey else []
    detected = {s.get("label", "").lower() for s in sec_chords}
    overlap = len(detected & expected)
    if overlap >= 5: return 10.0
    if overlap == 4: return 8.0
    if overlap == 3: return 6.0
    if overlap == 2: return 3.0
    if overlap == 1: return 1.0
    return 0.0


def _vocal_development_score(data: ProjectData) -> float:
    voc = [t for t in data.tracks if t.category == "vocals"]
    if not voc:
        return 7.0  # instrumental — neutral, not penalised
    total_clips = sum(t.clip_count for t in voc)
    if total_clips >= 8: return 10.0
    if total_clips >= 4: return 6.0
    if total_clips >= 1: return 3.0
    return 1.0  # vocal track exists but no clips — clearly unfinished


def _active_discipline_score(data: ProjectData) -> float:
    muted = sum(1 for t in data.tracks if t.is_muted)
    if muted == 0: return 10.0
    if muted <= 2: return 8.0
    if muted <= 5: return 5.0
    return 2.0


def _lead_development_score(data: ProjectData) -> float:
    leads = [t for t in data.tracks if t.category == "lead"]
    if not leads:
        return 5.0  # no lead detected — neutral
    leads_with_notes = sum(1 for t in leads if t.note_pitches)
    pct = leads_with_notes / len(leads)
    if pct >= 1.0:  return 10.0
    if pct >= 0.80: return 8.0
    if pct >= 0.50: return 5.0
    if pct >= 0.30: return 3.0
    return 2.0


def _harmony_motion_bonus(data: ProjectData) -> float:
    hj = data.harmonic_journey or {}
    unique_chords = hj.get("unique_chords", 0)
    section_chords = hj.get("section_chords", []) or []
    distinct_section_chords = len({s.get("chord") for s in section_chords if s.get("chord")})
    key_stab = hj.get("key_stability", 1.0)

    # Tier 1: rich palette + section variety → +1.0 (Lange qualifies)
    if unique_chords >= 5 and distinct_section_chords >= 4:
        return 1.0
    # Tier 2: modest palette + committed key → +0.5
    if unique_chords >= 3 and key_stab >= 0.7:
        return 0.5
    return 0.0


def _harmony_variety_score(unique_pcs: int) -> float:
    """Sweet spot 7-9 PCs (10/10), tapers either side. 12 PCs is chromatic, signals lack of focus."""
    if unique_pcs <= 3:  return 2.0
    if unique_pcs == 4:  return 4.0
    if unique_pcs == 5:  return 6.0
    if unique_pcs == 6:  return 8.0
    if 7 <= unique_pcs <= 9: return 10.0
    if unique_pcs == 10: return 9.5
    if unique_pcs == 11: return 9.0
    return 8.5  # 12 PCs


def _stagnation_penalty(max_pc_pct: float) -> float:
    if max_pc_pct > 0.40: return 4.0
    if max_pc_pct > 0.30: return 2.5
    if max_pc_pct > 0.20: return 1.0
    return 0.0


def _duration_curve(dur_min: float, band: tuple[float, float]) -> float:
    """Within band → 8 to 10 linear ramp. Outside → drops by distance from band."""
    lo, hi = band
    if dur_min <= 0:
        return 0.0
    if lo <= dur_min <= hi:
        # Linear ramp 8 → 10 across the band
        if hi == lo:
            return 9.0
        return 8.0 + (dur_min - lo) / (hi - lo) * 2.0
    # Outside — distance penalty
    distance = (lo - dur_min) if dur_min < lo else (dur_min - hi)
    if distance <= 1.0: return 7.0
    if distance <= 2.0: return 6.0
    if distance <= 3.0: return 5.5
    if distance <= 5.0: return 4.0
    return 2.5


def _density_score(clips_per_track: float) -> float:
    """Density caps EARLIER than the old curve: 15 clips/track → 10 (was 20)."""
    return min(10.0, clips_per_track / 1.5)


def _complexity_state(data: ProjectData, genre_name: str) -> ComplexityState:
    band = GENRE_TRACK_COUNT_BAND.get(genre_name, _DEFAULT_TRACK_BAND)
    n = len(data.tracks)
    if n < band[0]:  return "below"
    if n <= band[1]: return "at"
    return "above"


# ── Mix dimension helpers ────────────────────────────────────────────────────

_CRITICAL_TRACK_NAME_TOKENS = {"crash", "snare", "vocal", "vox", "kick"}


def _unprocessed_critical_count(data: ProjectData) -> int:
    """Count tracks whose name contains a critical-element token but have NO plugins."""
    n = 0
    for t in data.tracks:
        if t.track_type in ("return", "group"):
            continue
        nl = t.name.lower()
        is_critical = any(tok in nl for tok in _CRITICAL_TRACK_NAME_TOKENS)
        if is_critical and not t.plugin_names and not t.has_eq and not t.has_compressor:
            n += 1
    return n


def _mix_eq_coverage_score(data: ProjectData) -> float:
    """% EQ on key tracks (lead/bass/pad/vocals)."""
    key_tracks = [t for t in data.tracks if t.category in ("lead", "bass", "pad", "vocals")]
    if not key_tracks:
        return 5.0
    pct = sum(1 for t in key_tracks if t.has_eq) / len(key_tracks)
    if pct >= 1.0:  return 10.0
    if pct >= 0.80: return 8.0
    if pct >= 0.60: return 5.0
    if pct >= 0.40: return 3.0
    return 1.0


def _mix_compression_score(data: ProjectData) -> float:
    """Per-track + bus compression with floor: per-track work is required to
    score above 6, bus comps multiply on top. Replaces the old bus-rescue
    cliff (Underweight #5 in the audit).
    """
    playable = [t for t in data.tracks if t.category not in ("return", "group")]
    if not playable:
        return 5.0
    per_track_pct = sum(1 for t in playable if t.has_compressor) / len(playable)
    n_bus = sum(1 for t in data.tracks
                if t.track_type in ("group", "return") and t.has_compressor)

    if per_track_pct >= 0.30 and n_bus >= 1:
        return 10.0
    if per_track_pct >= 0.30:
        return 7.0
    if per_track_pct >= 0.15 and n_bus >= 1:
        return 6.0
    if per_track_pct >= 0.15:
        return 4.0
    # <15% per-track — bus rescue with cliff (capped at 5)
    if n_bus >= 2:
        return 5.0
    if n_bus >= 1:
        return 3.0
    return 1.0


def _mix_dead_tracks_score(data: ProjectData) -> float:
    playable = [t for t in data.tracks if t.category not in ("return", "group")]
    dead = sum(1 for t in playable if t.clip_count == 0)
    if dead == 0: return 10.0
    if dead == 1: return 9.0
    if dead <= 3: return 7.0
    return 4.0


def _mix_session_org_score(data: ProjectData) -> float:
    cat_counts = Counter(t.category for t in data.tracks)
    has_groups  = cat_counts.get("group", 0) > 0
    has_returns = cat_counts.get("return", 0) > 0
    if has_groups and has_returns: return 10.0
    if has_groups or has_returns:  return 6.0
    return 0.0


def _mix_orphaned_tracks_score(data: ProjectData) -> float:
    orph = [t for t in data.tracks
            if t.clip_count == 0 and t.category in ("lead", "bass", "pad", "vocals")]
    n = len(orph)
    if n == 0: return 10.0
    if n == 1: return 8.0
    if n == 2: return 5.0
    return 2.0


# ── score_project: the new 6-dimension TRAX score ────────────────────────────

def score_project(data: ProjectData, genre_name: str = "") -> ProjectScore:
    """Compute the 6-dimension TRAX score under the Phase 1B calibration.

    genre_name drives duration band (Arrangement) and track-count band
    (Complexity). Pass detected genre from genre_detector.detect_genre().
    Empty string falls back to default bands suitable for unknown genre.
    """
    cat_counts = Counter(t.category for t in data.tracks)
    n_tracks  = len(data.tracks)
    dur_min   = _duration_minutes(data)

    # ── ARRANGEMENT ──────────────────────────────────────────────────────────
    band = GENRE_DURATION_BAND.get(genre_name, _DEFAULT_DURATION_BAND)
    len_score = _duration_curve(dur_min, band)
    clips_per_track = data.total_clips / max(n_tracks, 1)
    density = _density_score(clips_per_track)
    arrangement = round(min(10.0, len_score * 0.55 + density * 0.45), 1)

    # ── HARMONY ──────────────────────────────────────────────────────────────
    if not data.raw_note_pool:
        harmony = 0.0
    else:
        pc_counts = Counter(n % 12 for n in data.raw_note_pool)
        unique_pcs = len(pc_counts)
        max_pct = max(pc_counts.values()) / len(data.raw_note_pool)
        variety = _harmony_variety_score(unique_pcs)
        penalty = _stagnation_penalty(max_pct)
        motion  = _harmony_motion_bonus(data)
        harmony = round(max(0.0, min(10.0, variety - penalty + motion)), 1)

    # ── GROOVE ───────────────────────────────────────────────────────────────
    drum_density = min(10.0, cat_counts.get("drums", 0) / 4.0 * 10.0)
    bass_density = min(10.0, cat_counts.get("bass",  0) / 2.0 * 10.0)
    rhythm_density = drum_density * 0.55 + bass_density * 0.45

    groove_components = (
        rhythm_density               * 0.30 +
        _sidechain_quality(data)     * 0.30 +
        _drum_processing_score(data) * 0.30 +
        _kick_presence_score(data)   * 0.10
    )
    groove = round(min(10.0, groove_components), 1)

    # ── COMPLETION ───────────────────────────────────────────────────────────
    completion_components = (
        _lead_development_score(data) * 0.30 +
        _section_completeness(data)   * 0.35 +
        _vocal_development_score(data) * 0.20 +
        _active_discipline_score(data) * 0.15
    )
    completion = round(min(10.0, completion_components), 1)

    # ── COMPLEXITY (state-based, not 0–10) ───────────────────────────────────
    state = _complexity_state(data, genre_name)
    complexity_numeric = 9.0 if state == "at" else 7.0

    # ── MIX (NEW dimension) ──────────────────────────────────────────────────
    has_lim = _has_master_limiter(data)
    limiter_check = 10.0 if has_lim else 0.0

    mix_components = (
        limiter_check                       * 0.25 +
        _mix_eq_coverage_score(data)        * 0.20 +
        _mix_compression_score(data)        * 0.15 +
        _drum_processing_score(data)        * 0.15 +
        _mix_dead_tracks_score(data)        * 0.05 +
        _mix_session_org_score(data)        * 0.10 +
        _mix_orphaned_tracks_score(data)    * 0.10
    )
    # Unprocessed-critical-track penalty: -0.5 each, capped at -1.5
    crit_penalty = min(_unprocessed_critical_count(data), 3) * 0.5
    mix_raw = max(0.0, mix_components - crit_penalty)
    # Hard cap when no master limiter detected (release-blocker signal)
    if not has_lim:
        mix_raw = min(mix_raw, 4.5)
    mix = round(mix_raw, 1)

    return ProjectScore(
        arrangement=arrangement,
        harmony=harmony,
        groove=groove,
        completion=completion,
        complexity_state=state,
        complexity_numeric=complexity_numeric,
        mix=mix,
        has_master_limiter=has_lim,
    )


# ── Mix Readiness (separate 0-100 view) ──────────────────────────────────────
# Kept intact — feeds the "Mix Ready" badge in the score header.
# Grade boundaries pushed up per Underweight #6 sign-off.

@dataclass
class MixCriterion:
    name: str
    points: float
    max_points: float
    detail: str


@dataclass
class MixReadiness:
    score: float           # 0–100
    grade: str             # A+ … F
    color: str             # green | yellow | red
    criteria: list[MixCriterion] = field(default_factory=list)


def _mix_grade(score: float) -> tuple[str, str]:
    """Phase 1B grade boundaries — pushed up significantly so 75 is no longer B."""
    if score >= 95: return "A+", "green"
    if score >= 90: return "A",  "green"
    if score >= 85: return "B+", "green"
    if score >= 80: return "B",  "yellow"
    if score >= 75: return "B-", "yellow"
    if score >= 70: return "C+", "yellow"
    if score >= 65: return "C",  "yellow"
    if score >= 60: return "C-", "red"
    if score >= 50: return "D",  "red"
    return "F", "red"


def mix_readiness_score(data: ProjectData) -> MixReadiness:
    cat_counts = Counter(t.category for t in data.tracks)
    playable = [t for t in data.tracks if t.category not in ("return", "group")]
    n_play = max(len(playable), 1)

    criteria: list[MixCriterion] = []
    total = 0.0

    # Limiter on master (NEW criterion per Underweight #4) — 15 pts
    has_lim = _has_master_limiter(data)
    lim_pts = 15.0 if has_lim else 0.0
    criteria.append(MixCriterion(
        "Master Limiter", lim_pts, 15.0,
        "Limiter detected ✓" if has_lim else
        "No limiter found anywhere in the session — track cannot be distributed at competitive loudness",
    ))
    total += lim_pts

    # EQ on key tracks — 20 pts (was 25)
    key_tracks = [t for t in playable if t.category in ("lead", "bass", "pad", "vocals")]
    n_key = max(len(key_tracks), 1)
    eq_count = sum(1 for t in key_tracks if t.has_eq)
    eq_pct = eq_count / n_key
    if eq_pct >= 0.85:
        eq_pts = 20.0
    elif eq_pct >= 0.65:
        eq_pts = round(10.0 + (eq_pct - 0.65) / 0.20 * 10.0, 1)
    else:
        eq_pts = round(eq_pct / 0.65 * 10.0, 1)
    criteria.append(MixCriterion("EQ Coverage", eq_pts, 20.0,
        f"{eq_count}/{n_key} key tracks have EQ ({int(eq_pct*100)}%)"))
    total += eq_pts

    # Compression coverage — 15 pts (per-track floor + bus credit)
    cmp_count = sum(1 for t in playable if t.has_compressor)
    cmp_pct = cmp_count / n_play
    n_bus = sum(1 for t in data.tracks
                if t.track_type in ("group", "return") and t.has_compressor)
    if cmp_pct >= 0.30 and n_bus >= 1:
        cmp_pts = 15.0; cmp_extra = f", {n_bus} bus comp(s) ✓"
    elif cmp_pct >= 0.30:
        cmp_pts = 11.0; cmp_extra = ""
    elif cmp_pct >= 0.15 and n_bus >= 1:
        cmp_pts = 9.0;  cmp_extra = f", {n_bus} bus comp(s) (per-track work needed)"
    elif cmp_pct >= 0.15:
        cmp_pts = 6.0;  cmp_extra = ""
    elif n_bus >= 2:
        cmp_pts = 7.5;  cmp_extra = f", {n_bus} bus comps (per-track work needed)"
    elif n_bus >= 1:
        cmp_pts = 4.5;  cmp_extra = f", {n_bus} bus comp"
    else:
        cmp_pts = round(cmp_pct / 0.30 * 6.0, 1); cmp_extra = ""
    criteria.append(MixCriterion("Compression Coverage", cmp_pts, 15.0,
        f"{cmp_count}/{n_play} tracks compressed ({int(cmp_pct*100)}%){cmp_extra}"))
    total += cmp_pts

    # Dead/empty tracks — 8 pts (was 10)
    empty = [t for t in playable if t.clip_count == 0]
    dead_pts = max(0.0, 8.0 - len(empty) * 1.6)
    criteria.append(MixCriterion("No Dead Tracks", dead_pts, 8.0,
        "No empty tracks" if not empty else
        f"{len(empty)} empty track(s): {', '.join(t.name for t in empty[:4])}"))
    total += dead_pts

    # Session organisation — 12 pts (was 15)
    has_groups  = cat_counts.get("group", 0) > 0
    has_returns = cat_counts.get("return", 0) > 0
    if has_groups and has_returns:
        org_pts = 12.0; org_detail = "Group tracks + return busses present"
    elif has_groups or has_returns:
        org_pts = 6.0;  org_detail = "Groups present, no returns" if has_groups else "Returns present, no groups"
    else:
        org_pts = 0.0;  org_detail = "No group tracks or return busses detected"
    criteria.append(MixCriterion("Session Organisation", org_pts, 12.0, org_detail))
    total += org_pts

    # Processed drums — 12 pts (was 15)
    drum_tracks = [t for t in playable if t.category == "drums"]
    n_drum = max(len(drum_tracks), 1)
    drum_proc = sum(1 for t in drum_tracks if t.has_eq or t.has_compressor)
    drum_pct = drum_proc / n_drum if drum_tracks else 1.0
    if drum_pct >= 0.80:   drum_pts = 12.0
    elif drum_pct >= 0.60: drum_pts = round(7.0 + (drum_pct - 0.60) / 0.20 * 5.0, 1)
    elif drum_pct >= 0.40: drum_pts = round(4.0 + (drum_pct - 0.40) / 0.20 * 3.0, 1)
    else:                  drum_pts = round(drum_pct / 0.40 * 4.0, 1)
    if not drum_tracks:
        drum_pts = 6.0; drum_detail = "No drum tracks detected"
    else:
        drum_detail = f"{drum_proc}/{len(drum_tracks)} drum tracks processed ({int(drum_pct*100)}%)"
    criteria.append(MixCriterion("Processed Drums", drum_pts, 12.0, drum_detail))
    total += drum_pts

    # Orphaned tracks — 8 pts (was 10)
    orphaned = [t for t in playable
                if t.clip_count == 0 and t.category in ("lead", "bass", "pad", "vocals")]
    orph_pts = max(0.0, 8.0 - len(orphaned) * 1.6)
    criteria.append(MixCriterion("No Orphaned Tracks", orph_pts, 8.0,
        "No orphaned melodic tracks" if not orphaned else
        f"{len(orphaned)} melodic track(s) with no clips: {', '.join(t.name for t in orphaned[:4])}"))
    total += orph_pts

    # Arrangement completion — 10 pts
    has_intro    = cat_counts.get("breakdown", 0) > 0 or cat_counts.get("fx", 0) > 0
    has_body     = cat_counts.get("drums", 0) > 0 and cat_counts.get("lead", 0) > 0
    dur_min      = _duration_minutes(data)
    has_duration = dur_min >= 5.0
    sections_ok  = sum([has_intro, has_body, has_duration])
    arr_pts      = round((sections_ok / 3) * 10.0, 1)
    arr_detail_parts = []
    if not has_intro:    arr_detail_parts.append("no intro/FX elements")
    if not has_body:     arr_detail_parts.append("missing drums or lead")
    if not has_duration: arr_detail_parts.append(f"only {dur_min:.1f} min (needs 5+)")
    arr_detail = "Arrangement structure complete" if not arr_detail_parts else \
                 "Incomplete: " + ", ".join(arr_detail_parts)
    criteria.append(MixCriterion("Arrangement Completion", arr_pts, 10.0, arr_detail))
    total += arr_pts

    score = round(min(100.0, total), 1)
    grade, color = _mix_grade(score)
    return MixReadiness(score=score, grade=grade, color=color, criteria=criteria)


# ── DJ / Release Readiness (unchanged) ───────────────────────────────────────

@dataclass
class DJCheckItem:
    name: str
    passed: bool
    detail: str


@dataclass
class DJReadiness:
    pass_count: int
    total: int
    badge: str             # green | yellow | red
    items: list[DJCheckItem] = field(default_factory=list)


def dj_readiness_check(data: ProjectData) -> DJReadiness:
    cat_counts = Counter(t.category for t in data.tracks)
    playable   = [t for t in data.tracks if t.category not in ("return", "group")]
    dur_min    = _duration_minutes(data)
    items: list[DJCheckItem] = []

    # 1 — Intro DJ-friendly
    has_intro_elements = cat_counts.get("breakdown", 0) > 0 or cat_counts.get("fx", 0) > 0
    long_enough_for_intro = data.arrangement_length_bars >= 16
    intro_pass = has_intro_elements and long_enough_for_intro
    items.append(DJCheckItem("Intro DJ-friendly", intro_pass,
        "Breakdown/FX tracks suggest a structured intro" if intro_pass else
        "No intro structure detected — DJs need 32+ bar intro to mix in"))

    # 2 — Outro DJ-friendly
    total_beats = data.arrangement_length_bars * data.time_signature_numerator
    outro_start_beats = total_beats * 0.85
    drum_tracks_all = [t for t in data.tracks if t.category == "drums"]
    if not drum_tracks_all:
        outro_pass = True
        outro_detail = "No drum tracks (instrumental) ✓"
    else:
        drums_in_outro = sum(
            1 for t in drum_tracks_all
            if any(cs < total_beats and ce > outro_start_beats
                   for cs, ce in t.clip_intervals)
        )
        drum_outro_ratio = drums_in_outro / len(drum_tracks_all)
        outro_pass = has_intro_elements and drum_outro_ratio < 0.45
        if outro_pass:
            outro_detail = f"Drum density drops in final 15% ({drums_in_outro}/{len(drum_tracks_all)} tracks active) ✓"
        else:
            outro_detail = (
                f"{drums_in_outro}/{len(drum_tracks_all)} drum tracks run to the end — no clear outro space for DJs"
                if drum_outro_ratio >= 0.45
                else "No breakdown/FX elements to structure an outro"
            )
    items.append(DJCheckItem("Outro DJ-friendly", outro_pass, outro_detail))

    # 3 — BPM in trance range
    bpm_pass = 132.0 <= data.bpm <= 142.0
    items.append(DJCheckItem("BPM in trance range (132–142)", bpm_pass,
        f"{data.bpm} BPM ✓" if bpm_pass else
        f"{data.bpm} BPM — outside 132–142 range"))

    # 4 — Track length
    dur_m, dur_s = int(dur_min), int((dur_min % 1) * 60)
    length_pass = 6.0 <= dur_min <= 9.0
    items.append(DJCheckItem("Track length (6–9 min)", length_pass,
        f"{dur_m}:{str(dur_s).zfill(2)} ✓" if length_pass else
        f"{dur_m}:{str(dur_s).zfill(2)} — {'too short, needs 6+ min' if dur_min < 6 else 'too long for club sets'}"))

    # 5 — Has breakdown
    breakdown_pass = cat_counts.get("breakdown", 0) > 0
    items.append(DJCheckItem("Has breakdown section", breakdown_pass,
        f"{cat_counts.get('breakdown', 0)} breakdown track(s) ✓" if breakdown_pass else
        "No breakdown tracks — emotional climax is missing"))

    # 6 — Vocal development
    voc_tracks = [t for t in data.tracks if t.category == "vocals"]
    if not voc_tracks:
        voc_pass = True
        voc_detail = "No vocals (instrumental) ✓"
    else:
        total_voc_clips = sum(t.clip_count for t in voc_tracks)
        voc_pass = total_voc_clips > 4
        voc_detail = (f"{total_voc_clips} vocal clips ✓" if voc_pass else
                      f"Only {total_voc_clips} vocal clips — needs development (4+)")
    items.append(DJCheckItem("Vocal development", voc_pass, voc_detail))

    # 7 — No dead tracks
    dead = [t for t in playable if t.clip_count == 0]
    dead_pass = len(dead) == 0
    items.append(DJCheckItem("No dead tracks", dead_pass,
        "All tracks have content ✓" if dead_pass else
        f"{len(dead)} empty track(s): {', '.join(t.name for t in dead[:3])}"))

    # 8 — Key detected
    key_pass = data.estimated_key not in ("Unknown", "")
    items.append(DJCheckItem("Key detected", key_pass,
        f"{data.estimated_key} {data.estimated_scale} ✓" if key_pass else
        "Could not detect key — session may have no MIDI or random pitches"))

    # 9 — Has return tracks
    ret_pass = cat_counts.get("return", 0) > 0
    items.append(DJCheckItem("Has return tracks (reverb/delay)", ret_pass,
        f"{cat_counts.get('return', 0)} return bus(es) ✓" if ret_pass else
        "No return tracks — add reverb/delay busses for depth"))

    # 10 — Arrangement sections complete
    has_drums = cat_counts.get("drums", 0) > 0
    has_break = cat_counts.get("breakdown", 0) > 0
    has_lead  = cat_counts.get("lead", 0) > 0
    sections_complete = has_drums and has_break and has_lead and dur_min >= 5.0
    missing = []
    if not has_drums: missing.append("drums")
    if not has_break: missing.append("breakdown")
    if not has_lead:  missing.append("lead")
    if dur_min < 5.0: missing.append("5+ min length")
    items.append(DJCheckItem("Arrangement sections complete", sections_complete,
        "Intro · Drop · Breakdown · Outro structure detected ✓" if sections_complete else
        f"Missing: {', '.join(missing)}"))

    pass_count = sum(1 for it in items if it.passed)
    badge = "green" if pass_count >= 8 else "yellow" if pass_count >= 6 else "red"
    return DJReadiness(pass_count=pass_count, total=len(items), badge=badge, items=items)
