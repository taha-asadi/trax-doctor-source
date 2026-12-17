"""Category taxonomy + filename matcher for the Nitonia library indexer.

The category tree below is the single source of truth for how Nitonia assets
get bucketed. Each leaf is a `category.subcategory` string used by downstream
generators (e.g. NitoniaQuery.find_samples(category="drums.kick")).

The matcher is a priority-ordered list of (regex, "category.subcategory")
tuples. First match wins. Patterns are ordered most-specific first so e.g.
"PSYCHO KICK BASS" hits `bass.kick` (combined token) before `drums.kick`
(bare KICK).

When no pattern matches, classify returns "other.unknown" and the caller
logs the filename for taxonomy expansion.
"""

from __future__ import annotations

import re
from typing import Optional


# ── Category tree (documentation) ──────────────────────────────────────────
#
# drums.{kick, snare, clap, hat_closed, hat_open, hat_break, hat, cymbal,
#        ride, crash, tom, perc, shaker, kit}
# bass.{sub, mid, main, house, acid, reese, growl, 808, kick, pluck, drone,
#       layer, wob, loop}
# lead.{simple_saw, supersaw, pluck, mono, vocal_chop, brass, lead, riff,
#       acid, rave, sweep, loop, guitar}
# pad.{pad, strings, breakdown, wash, ambient, choir}
# chord.{stab, sustain, arp}
# fx.{riser, downlifter, uplifter, sweep, impact, reverse_lead,
#     reverse_crash, tapestop, noise, ender, glitcher, atmos, vinyl_noise}
# vocal.{phrase, chop, shout, vox_pad, adlib, harmony, dub}
# groover.{pluck, chord_pluck}
# preview.{template, kit}     ← demo/preview audio of a template
# template.full_song          ← Ableton .als template (full arrangement)
# other.{unknown}

# ── Matcher patterns (priority-ordered) ────────────────────────────────────
# Patterns are matched case-insensitive against the filename (without .ext).
# Each tuple: (regex_pattern, category_subcategory_string)

_PATTERNS: list[tuple[re.Pattern, str]] = [
    # ── PREVIEW audio (Nitonia template demos) ──────────────────────────
    # Leading underscore is the distinguishing mark — "_Nitonia - X Key BPM"
    # is a whole-template demo audio, not a kit element.
    (re.compile(r"^_nitonia", re.IGNORECASE),                              "preview.template"),

    # preview.kit moved to the BOTTOM of the file as a catch-all — only fires
    # when NO element keyword has matched. See "FINAL FALLBACK" block.

    # ── FX FIRST — when a filename names a specific FX type, the FX label
    # wins over any drum/bass keyword that happens to appear nearby
    # ("FX Riser with triple kick" → fx.riser, not drums.kick).
    (re.compile(r"reverse[\s_-]*lead",                                re.I), "fx.reverse_lead"),
    (re.compile(r"reverse[\s_-]*crash|reverse[\s_-]*cymbal",          re.I), "fx.reverse_crash"),
    # downlifter / downfilter / down-lifter all interchangeable in Nitonia
    (re.compile(r"down[\s_-]*lifter|down[\s_-]*filter|\bdownfilter\b", re.I), "fx.downlifter"),
    (re.compile(r"up[\s_-]*lifter|up[\s_-]*filter|\bupfilter\b",       re.I), "fx.uplifter"),
    (re.compile(r"\briser\b",                                         re.I), "fx.riser"),
    (re.compile(r"\bimpact\b|hit[\s_-]*fx",                           re.I), "fx.impact"),
    (re.compile(r"\btapestop\b|tape[\s_-]*stop",                      re.I), "fx.tapestop"),
    (re.compile(r"vinyl[\s_-]*noise|\bvinyl\b",                       re.I), "fx.vinyl_noise"),
    (re.compile(r"\breverse\b",                                       re.I), "fx.reverse"),

    # ── BRASS — timbre wins over rhythmic identity ("BRASS STAB" → lead.brass)
    (re.compile(r"brass[\s_-]*lead|brass[\s_-]*stab|\bbrass\b",       re.I), "lead.brass"),

    # ── DRUMS — specific elements first ─────────────────────────────────
    (re.compile(r"closed[\s_-]*hat|hihat[\s_-]*closed|c[\s_-]*hat\b", re.I), "drums.hat_closed"),
    (re.compile(r"open[\s_-]*hat|hihat[\s_-]*open|o[\s_-]*hat\b",     re.I), "drums.hat_open"),
    (re.compile(r"break[\s_-]*hat",                                   re.I), "drums.hat_break"),
    (re.compile(r"\bhihats?\b|\bhh\b|\bhats?\b",                      re.I), "drums.hat"),
    (re.compile(r"\bsnares?\b|\bsd\b",                                re.I), "drums.snare"),
    (re.compile(r"\bclaps?\b|\bsnap\b",                               re.I), "drums.clap"),
    (re.compile(r"\bcrash(?:es)?\b",                                  re.I), "drums.crash"),
    (re.compile(r"\bride(?:s)?\b",                                    re.I), "drums.ride"),
    (re.compile(r"\bcymbals?\b",                                      re.I), "drums.cymbal"),
    (re.compile(r"\btoms?\b",                                         re.I), "drums.tom"),
    (re.compile(r"\bshakers?\b|\btambourine\b",                       re.I), "drums.shaker"),
    (re.compile(r"\bcongo?s?\b|\bbongos?\b",                          re.I), "drums.perc"),
    (re.compile(r"\bperc(?:s)?\b|percuss|e[\s_-]*perc",               re.I), "drums.perc"),
    # Drum loops / fills (kit-level, ONLY when no specific element matched).
    # Bare "drums" alone is moved to the FINAL FALLBACK block below.
    (re.compile(
        r"\bdrums?\s+loops?\b|\bdrum\s+fill\b|"
        r"\b(?:long|short)?\s*fills?\b|"
        r"\btop\s+loop\b|"
        r"\bdisco\s+loop\b",                                  # disco-style drum loop
        re.I,
    ),                                                                      "drums.kit"),

    # KICK before BASS where they collide. "KICK BASS" sample → bass (the
    # bass-frequency content) BUT bare "KICK" → drums.
    (re.compile(r"kick[\s_-]*bass|sub[\s_-]*kick",                    re.I), "bass.kick"),
    (re.compile(r"\bkick\b|\bbd\b",                                   re.I), "drums.kick"),

    # Groove loops & kit fillers
    (re.compile(r"groov(?:er|e).*pluck|chord[\s_-]*pluck",            re.I), "groover.chord_pluck"),
    (re.compile(r"\bgroover\b|groove[\s_-]*tik|groove[\s_-]*break",   re.I), "groover.pluck"),
    (re.compile(r"\bkit\b\s*$|drums[\s_-]*kit",                       re.I), "drums.kit"),

    # ── BASS subtypes (specific before bare bass) ───────────────────────
    (re.compile(r"sub[\s_-]*bass|sub[\s_-]*drop|\bsub\b",             re.I), "bass.sub"),
    (re.compile(r"\b808\b",                                           re.I), "bass.808"),
    (re.compile(r"\breese\b|reese[\s_-]*bass",                        re.I), "bass.reese"),
    (re.compile(r"\bgrowl\b|growl[\s_-]*bass",                        re.I), "bass.growl"),
    (re.compile(r"\bacid\b.*bass|bass.*\bacid\b",                     re.I), "bass.acid"),
    (re.compile(r"house[\s_-]*bass|bass[\s_-]*house",                 re.I), "bass.house"),
    (re.compile(r"main[\s_-]*bass|bass[\s_-]*main",                   re.I), "bass.main"),
    # bass.pluck before bass.mid so "Mid Bass Pluck" picks the pluck identity
    (re.compile(r"bass[\s_-]*pluck|pluck[\s_-]*bass|mid[\s_-]*bass[\s_-]*pluck", re.I), "bass.pluck"),
    (re.compile(r"mid[\s_-]*bass|bass[\s_-]*mid",                     re.I), "bass.mid"),
    (re.compile(r"drone[\s_-]*bass|bass[\s_-]*drone|\bdrone\b.*bass", re.I), "bass.drone"),
    (re.compile(r"bass[\s_-]*layer|layer[\s_-]*bass",                 re.I), "bass.layer"),
    (re.compile(r"\bwob\b|bass[\s_-]*wob",                            re.I), "bass.wob"),
    (re.compile(r"bass[\s_-]*loop|bass[\s_-]*shot",                   re.I), "bass.loop"),
    (re.compile(r"\bbass\b",                                          re.I), "bass.main"),

    # ── FX (remaining lower-priority types — the high-priority FX patterns
    # already fired above the drum block) ───────────────────────────────
    (re.compile(r"\bsweep\b|filter[\s_-]*sweep",                      re.I), "fx.sweep"),
    # "_Noise" — underscore counts as a word char in Python so use letter-boundary instead
    (re.compile(r"(?<![A-Za-z])noise(?![A-Za-z])",                    re.I), "fx.noise"),
    (re.compile(r"\bender\b|ending[\s_-]*fx",                         re.I), "fx.ender"),
    (re.compile(r"\bglitcher\b|\bglitch\b",                           re.I), "fx.glitcher"),
    (re.compile(r"atmos|ambient[\s_-]*fx",                            re.I), "fx.atmos"),
    (re.compile(r"\bfx\b|\bsfx\b",                                    re.I), "fx.misc"),

    # ── VOCAL ───────────────────────────────────────────────────────────
    (re.compile(r"vocal[\s_-]*chop|vox[\s_-]*chop",                   re.I), "vocal.chop"),
    (re.compile(r"vox[\s_-]*pad|vocal[\s_-]*pad",                     re.I), "vocal.vox_pad"),
    (re.compile(r"vocal[\s_-]*shot|vox[\s_-]*shot|\bshout\b",         re.I), "vocal.shout"),
    (re.compile(r"ad[\s_-]*libs?",                                    re.I), "vocal.adlib"),
    (re.compile(r"\bharmony\b",                                       re.I), "vocal.harmony"),
    (re.compile(r"^dub[\s_-]?\d|\bdubs?\b\s*\d",                      re.I), "vocal.dub"),
    (re.compile(r"^lead[\s_-]?\d.*\.|^lead\s+\d",                     re.I), "vocal.dub"),  # "lead 1_1.wav" pattern in vox folders
    (re.compile(r"\bchoir\b",                                         re.I), "vocal.vox_pad"),
    (re.compile(r"\bvox\b|\bvocal\b",                                 re.I), "vocal.phrase"),

    # ── PAD / CHORD ─────────────────────────────────────────────────────
    (re.compile(r"\bambient\b\s*pad|pad[\s_-]*ambient",               re.I), "pad.ambient"),
    (re.compile(r"\bstrings?\b",                                      re.I), "pad.strings"),
    (re.compile(r"\bbreakdown\b",                                     re.I), "pad.breakdown"),
    (re.compile(r"\bwash\b",                                          re.I), "pad.wash"),
    (re.compile(r"\bpads?\b",                                         re.I), "pad.pad"),
    (re.compile(r"chord[\s_-]*stab|\bstab\b",                         re.I), "chord.stab"),
    (re.compile(r"sustain.*chord|chord.*sustain",                     re.I), "chord.sustain"),
    (re.compile(r"\barp\b|arpegg",                                    re.I), "chord.arp"),
    (re.compile(r"\bpianos?\b",                                       re.I), "chord.sustain"),
    (re.compile(r"\bchords?\b",                                       re.I), "chord.sustain"),

    # ── LEAD subtypes ───────────────────────────────────────────────────
    (re.compile(r"supersaw|super[\s_-]*saw",                          re.I), "lead.supersaw"),
    (re.compile(r"simple[\s_-]*saw",                                  re.I), "lead.simple_saw"),
    (re.compile(r"rave[\s_-]*lead",                                   re.I), "lead.rave"),
    (re.compile(r"acid[\s_-]*lead",                                   re.I), "lead.acid"),
    (re.compile(r"sweep[\s_-]*lead",                                  re.I), "lead.sweep"),
    (re.compile(r"\bpluck\b",                                         re.I), "lead.pluck"),
    (re.compile(r"\briff\b",                                          re.I), "lead.riff"),
    (re.compile(r"mono[\s_-]*lead|\bmono\b\s*lead",                   re.I), "lead.mono"),
    (re.compile(r"\bsynth\b\s*lead|lead[\s_-]*loop",                  re.I), "lead.loop"),
    (re.compile(r"\bsynth\b",                                         re.I), "lead.simple_saw"),    # bare "Synth" → simple_saw default
    # Guitar samples — common in disco_house, lo-fi, techno templates.
    # Both "GUITAR STRUM" / "GUITAR LOOP" / "GUITAR REV" patterns
    (re.compile(r"\bguitars?\b",                                      re.I), "lead.guitar"),
    # Kalimba / plucked instruments → chord.arp default
    (re.compile(r"\bkalimba\b|\bmarimba\b",                           re.I), "chord.arp"),
    # "ADD ON LEAD" / "ADDONLEAD" typo variants
    (re.compile(r"\bon\s*lead\b|add[\s_-]*on[\s_-]*lead",             re.I), "lead.lead"),
    (re.compile(r"\blead\b",                                          re.I), "lead.lead"),

    # ── FINAL FALLBACK BLOCK — only fires when no specific category matched ──
    # Bare "DRUMS" / "DRUM" → drums.kit (a generic drum loop with no element ID)
    (re.compile(r"\bdrums?\b",                                        re.I), "drums.kit"),
    # Kit-preview audio: "Nitonia [- Suite -] <KIT> <Key> <BPM>BPM" with no
    # element keyword anywhere. This is LAST so it only catches bare kit demos.
    (re.compile(
        r"nitonia\s+(?:-\s+)?[a-z][a-z\s\-]+?\s+[A-G][#b]?(?:m|min|maj)?\s+\d{2,3}\s+bpm\s*$",
        re.IGNORECASE,
    ),                                                                      "preview.kit"),
]


def _normalize_haystack(s: str) -> str:
    """Insert spaces between letter↔digit transitions so `\\b` fires
    predictably ("Hats2" → "Hats 2"). We keep underscores as-is — preview
    patterns rely on the leading `_` to distinguish demo previews from
    regular Nitonia kit content."""
    s = re.sub(r"\.[^.]+$", "", s)
    s = re.sub(r"([A-Za-z])(\d)", r"\1 \2", s)
    s = re.sub(r"(\d)([A-Za-z])", r"\1 \2", s)
    return s


def classify(filename: str, folder_context: str | None = None) -> str:
    """Return 'category.subcategory' for a filename. Falls back to 'other.unknown'
    when no pattern matches.

    Tries filename alone first (so highly-specific filename patterns like
    "preview.kit" don't get clobbered by folder context prefixing). If no
    match, retries with folder_context prepended — that helps bare names
    like "Tom.wav" in a Drums/ folder.
    """
    # Pass 1 — filename alone
    primary = _normalize_haystack(filename)
    for pattern, label in _PATTERNS:
        if pattern.search(primary):
            return label

    # Pass 2 — folder context supplements bare names
    if folder_context:
        combined = _normalize_haystack(f"{folder_context} {filename}")
        for pattern, label in _PATTERNS:
            if pattern.search(combined):
                return label

    return "other.unknown"


def all_categories() -> list[str]:
    """The set of category.subcategory labels produced by the matcher.
    Useful for tests and for taxonomy documentation."""
    return sorted(set(label for _, label in _PATTERNS))
