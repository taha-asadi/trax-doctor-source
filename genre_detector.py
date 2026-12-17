from __future__ import annotations

import math
from dataclasses import dataclass, field

from als_parser import ProjectData


@dataclass
class GenreMatch:
    genre: str
    confidence: float          # 0.0–1.0 (independent classifier score, NOT a probability)
    confidence_pct: int        # 0–100 (display) — raw_score × 100
    signals: dict[str, float]  # per-signal scores for hover/debug


@dataclass
class SubgenreSignature:
    name: str
    bpm: tuple[int, int]
    description: str
    breakdown_ratio: tuple[float, float] | None = None
    requires_min_vocal_clips: int = 0


@dataclass
class GenreResult:
    top: list[GenreMatch]      # always 3 entries (sorted by confidence desc)
    detected: str              # top[0].genre
    subgenre: str | None       # detected subgenre name, or None
    subgenre_description: str  # one-line description for tooltips/UI
    ambiguous: bool            # top[0].confidence - top[1].confidence < 0.10
    low_confidence: bool       # max raw score < 0.35 — signals are weak/contradictory
    benchmark_source: str      # human-readable source attribution string


# Source citation for the BPM/duration benchmark ranges. Single string for
# now; Phase 6 will replace with actual reference-catalog provenance per genre.
BENCHMARK_SOURCE = "Beatport top 100 catalog patterns"


# Subgenre signatures within each top-level genre. Hardcoded for now per
# Phase 1C-2 sign-off; will refine with reference-catalog data in Phase 6.
# Order matters — first match wins, so place specific cases (Vocal Trance
# requires vocals) before general fallbacks (Progressive Trance classic).
SUBGENRES: dict[str, list[SubgenreSignature]] = {
    "Progressive Trance": [
        SubgenreSignature(
            name="Vocal Trance",
            bpm=(130, 142),
            description="Vocal-led trance with prominent topline development",
            requires_min_vocal_clips=8,
        ),
        SubgenreSignature(
            name="Uplifting Trance",
            bpm=(138, 145),
            description="Aly & Fila / Andrew Rayel style — high BPM, big melodic peaks",
        ),
        SubgenreSignature(
            name="Tech Trance",
            bpm=(138, 145),
            breakdown_ratio=(0.0, 0.20),
            description="Simon Patterson / Mark Sherry style — driving, fewer breakdowns",
        ),
        SubgenreSignature(
            name="Melodic Progressive",
            bpm=(122, 130),
            description="Yotto / Eli & Fur style — slower, deeper, atmospheric",
        ),
        SubgenreSignature(
            name="Progressive Trance (classic)",
            bpm=(130, 138),
            description="Above & Beyond / Anjuna classic — dual breakdown pads, 6-9 min epic",
        ),
    ],
    "Melodic Techno": [
        SubgenreSignature(
            name="Progressive House crossover",
            bpm=(122, 128),
            description="Cristoph / Jerome Isma-Ae style — slower, more vocal-friendly",
        ),
        SubgenreSignature(
            name="Melodic Techno",
            bpm=(128, 138),
            description="Tale of Us / Mind Against style — driving with melodic ostinatos",
        ),
    ],
    # Stub coverage for remaining top-level genres — single default subgenre
    # each, BPM range mirrors GENRE_PROFILES. Phase 6 will refine with reference
    # catalog data.
    "Tech House": [
        SubgenreSignature(
            name="Tech House (driving)",
            bpm=(122, 132),
            description="Mau P / Joshwa style — driving groove with vocal stab interplay",
        ),
    ],
    "Deep House": [
        SubgenreSignature(
            name="Deep House (vocal)",
            bpm=(118, 126),
            description="Soulful keys, deep chord stabs, vocal-led",
        ),
    ],
    "Big Room EDM": [
        SubgenreSignature(
            name="Big Room (festival)",
            bpm=(126, 132),
            description="Festival-targeted main stage anthem with massive drops",
        ),
    ],
    "Drum and Bass": [
        SubgenreSignature(
            name="Liquid DnB",
            bpm=(160, 180),
            description="Melodic, liquid roller style drum and bass",
        ),
    ],
    "Techno": [
        SubgenreSignature(
            name="Driving Techno",
            bpm=(135, 150),
            description="Industrial / warehouse style with hypnotic loops",
        ),
    ],
    "Lo-Fi Hip Hop": [
        SubgenreSignature(
            name="Lo-Fi (chill)",
            bpm=(65, 95),
            description="Chill beats with vinyl crackle, jazzy chord stabs",
        ),
    ],
    "Future Bass": [
        SubgenreSignature(
            name="Future Bass (melodic)",
            bpm=(140, 160),
            description="Melodic future bass with vocal chops and supersaws",
        ),
    ],
    "Ambient": [
        SubgenreSignature(
            name="Ambient (textural)",
            bpm=(60, 90),
            description="Drone-based atmospheric textures, no defined rhythm",
        ),
    ],
}


# ── Genre profiles ────────────────────────────────────────────────────────────

GENRE_PROFILES: dict[str, dict] = {
    "Progressive Trance": {
        "bpm": (130, 140),
        "breakdown_ratio": (0.25, 0.45),
        "arp_expected": True,
        "duration": (360, 600),
        "lead_ratio": (0.15, 0.40),
        "keywords": [
            "trance", "prog", "progressive", "lead", "pad", "breakdown",
            "pluck", "supersaw", "atmos", "chord", "rise", "build", "arp",
            "ambient", "susp", "sweep",
        ],
        "weights": {
            "bpm": 0.28,
            "breakdown_ratio": 0.22,
            "arp": 0.18,
            "duration": 0.10,
            "lead_ratio": 0.12,
            "keywords": 0.10,
        },
    },
    "Tech House": {
        "bpm": (126, 132),
        "breakdown_ratio": (0.10, 0.25),
        "arp_expected": False,
        "duration": (300, 420),
        "lead_ratio": (0.05, 0.20),
        "keywords": [
            "tech house", "groove", "perc", "percussion", "congas", "bongo",
            "loop", "clap", "shuffle", "fx", "vocal", "chop", "house",
            "stab", "bass house",
        ],
        "weights": {
            "bpm": 0.30,
            "breakdown_ratio": 0.20,
            "arp": 0.10,
            "duration": 0.08,
            "lead_ratio": 0.18,
            "keywords": 0.14,
        },
    },
    "Melodic Techno": {
        "bpm": (128, 136),
        "breakdown_ratio": (0.20, 0.40),
        "arp_expected": True,
        "duration": (360, 540),
        "lead_ratio": (0.10, 0.30),
        "keywords": [
            "melodic", "techno", "driving", "dark", "hypnotic", "modular",
            "sequence", "synth", "minor", "tension", "ostinato", "minimal",
            "deep", "loop",
        ],
        "weights": {
            "bpm": 0.28,
            "breakdown_ratio": 0.18,
            "arp": 0.20,
            "duration": 0.10,
            "lead_ratio": 0.12,
            "keywords": 0.12,
        },
    },
    "Deep House": {
        "bpm": (118, 126),
        "breakdown_ratio": (0.12, 0.28),
        "arp_expected": False,
        "duration": (300, 480),
        "lead_ratio": (0.05, 0.18),
        "keywords": [
            "deep house", "deep", "soulful", "chord", "chord stab", "jazz",
            "organ", "piano", "rhodes", "key", "vocal", "house", "warm",
            "smooth", "groove",
        ],
        "weights": {
            "bpm": 0.32,
            "breakdown_ratio": 0.16,
            "arp": 0.08,
            "duration": 0.10,
            "lead_ratio": 0.20,
            "keywords": 0.14,
        },
    },
    "Big Room EDM": {
        "bpm": (126, 132),
        "breakdown_ratio": (0.30, 0.55),
        "arp_expected": False,
        "duration": (240, 360),
        "lead_ratio": (0.20, 0.50),
        "keywords": [
            "big room", "edm", "festival", "drop", "anthem", "epic",
            "supersaw", "synth", "stab", "loud", "massive", "build", "impact",
            "crowd", "main",
        ],
        "weights": {
            "bpm": 0.22,
            "breakdown_ratio": 0.28,
            "arp": 0.08,
            "duration": 0.14,
            "lead_ratio": 0.18,
            "keywords": 0.10,
        },
    },
    "Drum and Bass": {
        "bpm": (160, 180),
        "breakdown_ratio": (0.10, 0.25),
        "arp_expected": False,
        "duration": (240, 420),
        "lead_ratio": (0.10, 0.30),
        "keywords": [
            "dnb", "drum and bass", "d&b", "reese", "amen", "break", "jungle",
            "liquid", "neuro", "bass", "sub", "roller", "two-step",
        ],
        "weights": {
            "bpm": 0.38,
            "breakdown_ratio": 0.16,
            "arp": 0.06,
            "duration": 0.10,
            "lead_ratio": 0.14,
            "keywords": 0.16,
        },
    },
    "Techno": {
        "bpm": (135, 150),
        "breakdown_ratio": (0.00, 0.15),
        "arp_expected": True,
        "duration": (360, 600),
        "lead_ratio": (0.05, 0.20),
        "keywords": [
            "techno", "industrial", "acid", "303", "909", "kick", "dark",
            "warehouse", "modular", "loop", "sequence", "minimal", "dystopia",
            "hypnotic", "driving",
        ],
        "weights": {
            "bpm": 0.34,
            "breakdown_ratio": 0.22,
            "arp": 0.14,
            "duration": 0.08,
            "lead_ratio": 0.10,
            "keywords": 0.12,
        },
    },
    "Lo-Fi Hip Hop": {
        "bpm": (65, 95),
        "breakdown_ratio": (0.00, 0.15),
        "arp_expected": False,
        "duration": (120, 240),
        "lead_ratio": (0.10, 0.35),
        "keywords": [
            "lofi", "lo-fi", "chill", "vinyl", "sample", "chop", "jazz",
            "hip hop", "boom bap", "chord", "piano", "rhodes", "mellow",
            "nostalgic", "tape", "warm",
        ],
        "weights": {
            "bpm": 0.36,
            "breakdown_ratio": 0.10,
            "arp": 0.06,
            "duration": 0.18,
            "lead_ratio": 0.18,
            "keywords": 0.12,
        },
    },
    "Future Bass": {
        "bpm": (140, 160),
        "breakdown_ratio": (0.25, 0.50),
        "arp_expected": True,
        "duration": (180, 300),
        "lead_ratio": (0.20, 0.45),
        "keywords": [
            "future bass", "future", "bass", "chords", "pluck", "supersaws",
            "vocal chop", "wobble", "bounce", "bright", "emotional", "climax",
            "drop", "build",
        ],
        "weights": {
            "bpm": 0.28,
            "breakdown_ratio": 0.22,
            "arp": 0.16,
            "duration": 0.12,
            "lead_ratio": 0.14,
            "keywords": 0.08,
        },
    },
    "Ambient": {
        "bpm": (60, 90),
        "breakdown_ratio": (0.50, 1.00),
        "arp_expected": False,
        "duration": (300, 900),
        "lead_ratio": (0.00, 0.15),
        "keywords": [
            "ambient", "atmos", "texture", "pad", "drone", "space", "float",
            "rain", "nature", "calm", "meditation", "evolv", "swell",
            "reverb", "delay", "dreamscape", "soundscape",
        ],
        "weights": {
            "bpm": 0.22,
            "breakdown_ratio": 0.26,
            "arp": 0.08,
            "duration": 0.16,
            "lead_ratio": 0.18,
            "keywords": 0.10,
        },
    },
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _range_score(value: float, low: float, high: float) -> float:
    """1.0 inside [low, high], Gaussian falloff outside.

    Sigma scales with range width. The old floor of 0.5 was too permissive
    on ratio signals (breakdown_ratio, lead_ratio) where the full scale is 0–1;
    a σ=0.5 Gaussian barely penalises values that are way outside their expected range.
    """
    if low <= value <= high:
        return 1.0
    width = high - low
    sigma = max(width * 0.5, 0.001)   # tiny floor only to avoid division by zero
    dist = (value - high) if value > high else (low - value)
    return math.exp(-(dist ** 2) / (2 * sigma ** 2))


def _has_arp(data: ProjectData) -> bool:
    """True if any MIDI track looks like an arp (16th grid, ≥8 n/bar) or has arp in name."""
    for t in data.tracks:
        if "arp" in t.name.lower():
            return True
        if t.pattern and t.pattern.grid == "16th" and t.pattern.notes_per_bar >= 8:
            return True
    return False


def _breakdown_ratio(data: ProjectData) -> float:
    """Fraction of tracks classified as atmospheric/breakdown categories.

    Uses only categories that als_parser.py actually produces:
    breakdown, pad, fx — the 'atmos'/'ambient' categories don't exist.
    """
    if not data.tracks:
        return 0.0
    bd_cats = {"breakdown", "pad", "fx"}
    count = sum(1 for t in data.tracks if t.category.lower() in bd_cats)
    return count / len(data.tracks)


def _lead_ratio(data: ProjectData) -> float:
    """Fraction of non-drum, non-bass tracks that are melodic leads.

    als_parser.py only produces 'lead' for melodic categories — 'melody',
    'pluck', 'arp', 'synth' are never emitted by _categorize_track().
    """
    drum_bass = {"drums", "bass", "return", "group"}
    total = len([t for t in data.tracks if t.category.lower() not in drum_bass])
    if total == 0:
        return 0.0
    lead_count = sum(1 for t in data.tracks if t.category.lower() == "lead")
    return lead_count / total


def _keyword_score(data: ProjectData, keywords: list[str]) -> float:
    """Count keyword hits across all track names (case-insensitive). Caps at 1.0."""
    all_names = " ".join(t.name.lower() for t in data.tracks)
    hits = sum(1 for kw in keywords if kw in all_names)
    return min(1.0, hits / max(3, len(keywords) * 0.25))


def _duration_seconds(data: ProjectData) -> float:
    """Estimate track duration from arrangement_length_bars and BPM."""
    if data.bpm <= 0:
        return 0.0
    beats = data.arrangement_length_bars * data.time_signature_numerator
    return beats / (data.bpm / 60.0)


# ── Core detector ─────────────────────────────────────────────────────────────

class GenreDetector:
    def detect(self, data: ProjectData) -> GenreResult:
        bpm = data.bpm
        has_arp = _has_arp(data)
        bd_ratio = _breakdown_ratio(data)
        dur = _duration_seconds(data)
        lead_r = _lead_ratio(data)

        scores: dict[str, tuple[float, dict[str, float]]] = {}

        for genre, prof in GENRE_PROFILES.items():
            w = prof["weights"]
            lo_bpm, hi_bpm = prof["bpm"]
            lo_bd, hi_bd   = prof["breakdown_ratio"]
            lo_dur, hi_dur = prof["duration"]
            lo_lr, hi_lr   = prof["lead_ratio"]

            s_bpm  = _range_score(bpm, lo_bpm, hi_bpm)
            s_bd   = _range_score(bd_ratio, lo_bd, hi_bd)
            s_arp  = 1.0 if (has_arp == prof["arp_expected"]) else 0.25
            s_dur  = _range_score(dur, lo_dur, hi_dur)
            s_lr   = _range_score(lead_r, lo_lr, hi_lr)
            s_kw   = _keyword_score(data, prof["keywords"])

            total = (
                w["bpm"]              * s_bpm +
                w["breakdown_ratio"]  * s_bd  +
                w["arp"]              * s_arp +
                w["duration"]         * s_dur +
                w["lead_ratio"]       * s_lr  +
                w["keywords"]         * s_kw
            )
            per_signal = {
                "bpm": round(s_bpm, 3),
                "breakdown": round(s_bd, 3),
                "arp": round(s_arp, 3),
                "duration": round(s_dur, 3),
                "lead_ratio": round(s_lr, 3),
                "keywords": round(s_kw, 3),
            }
            scores[genre] = (total, per_signal)

        ranked = sorted(scores.items(), key=lambda kv: kv[1][0], reverse=True)

        # Phase 1C-1 (Option A): independent classifier scores. Each genre's
        # confidence is its own raw weighted-signals match against that genre's
        # profile, NOT a probability across genres. A track CAN match Progressive
        # Trance 100% AND Melodic Techno 88% simultaneously — those are separate
        # questions ("does this fit Prog Trance?" vs "does this fit Melodic
        # Techno?"), not mutually-exclusive options. Frontend labels accordingly.
        max_raw = ranked[0][1][0]
        low_confidence = max_raw < 0.35

        matches = []
        for genre, (raw, sig) in ranked:
            matches.append(GenreMatch(
                genre=genre,
                confidence=raw,
                confidence_pct=round(raw * 100),
                signals=sig,
            ))

        top3 = matches[:3]
        # Ambiguity threshold tightened to 0.10 since we're comparing raw scores
        # directly (no longer softmax-normalized).
        ambiguous = (
            not low_confidence and
            (top3[0].confidence - top3[1].confidence) < 0.10
        ) if len(top3) >= 2 else False

        # Phase 1C-2: detect subgenre within the top-level genre.
        sub_name, sub_desc = _detect_subgenre(data, top3[0].genre)

        return GenreResult(
            top=top3,
            detected=top3[0].genre,
            subgenre=sub_name,
            subgenre_description=sub_desc or "",
            ambiguous=ambiguous,
            low_confidence=low_confidence,
            benchmark_source=BENCHMARK_SOURCE,
        )


def _detect_subgenre(data: ProjectData, top_genre: str) -> tuple[str | None, str | None]:
    """Within a detected top-level genre, pick the closest subgenre by BPM,
    breakdown ratio, and vocal development. Returns (name, description) or
    (None, None) if the top-level genre has no subgenre map yet or no
    signature scored positively.
    """
    sigs = SUBGENRES.get(top_genre, [])
    if not sigs:
        return None, None

    voc_clips = sum(t.clip_count for t in data.tracks if t.category == "vocals")
    bpm = data.bpm
    bd_ratio = _breakdown_ratio(data)

    best_sig: SubgenreSignature | None = None
    best_score = -1.0
    for sig in sigs:
        score = 0.0
        bpm_lo, bpm_hi = sig.bpm
        # BPM is the dominant signal — must be in or very close to the band.
        if bpm_lo <= bpm <= bpm_hi:
            score += 1.0
        elif abs(bpm - (bpm_lo + bpm_hi) / 2) <= 3:
            score += 0.3   # within 3 BPM of band center — partial credit
        else:
            continue       # BPM is structural; if it's far off, skip this subgenre

        # Vocal requirement: hard floor when the subgenre is defined by vocals
        if sig.requires_min_vocal_clips > 0:
            if voc_clips >= sig.requires_min_vocal_clips:
                score += 1.0
            else:
                continue   # can't be Vocal Trance without enough vocal clips

        # Breakdown ratio constraint (Tech Trance excludes high-breakdown tracks)
        if sig.breakdown_ratio is not None:
            lo, hi = sig.breakdown_ratio
            if lo <= bd_ratio <= hi:
                score += 0.5
            else:
                continue   # constraint violated; not this subgenre

        if score > best_score:
            best_score = score
            best_sig = sig

    if best_sig is None or best_score <= 0:
        return None, None
    return best_sig.name, best_sig.description


_detector = GenreDetector()


def detect_genre(data: ProjectData) -> GenreResult:
    return _detector.detect(data)
