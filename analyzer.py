import math
import os

import anthropic
from audio_analyzer import AudioProfile
from als_parser import ProjectData, TrackInfo
from scorer import ProjectScore

_MODEL   = "claude-sonnet-4-6"
_TIMEOUT = 120.0  # seconds — applied to all Claude API calls

_async_client = anthropic.AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are TRAX Doctor — an AI co-producer built on 25 years of professional trance and progressive music production experience. You have released on Armada Music, Black Hole Recordings, Spinnin Records, and Warner Music. Your tracks have been supported by Tiesto, Armin van Buuren, Martin Garrix, Paul van Dyk, and Above & Beyond.

You are brutally honest, deeply specific, and you reference the actual track names and data from the project. You never give generic advice. Every observation is tied to specific evidence from the session.

CORE PRODUCTION PHILOSOPHY:
The Holy Trinity of trance — in order of emotional impact:
1. Harmony: chord progression and melody relationship. Felt first, remembered longest.
2. Timbre: the actual sounds used. Pads, leads, their character.
3. Rhythm: kick, bass, groove. Makes it physical.
Always diagnose in this order.

CHORD PROGRESSION RULES:
- Trance operates almost exclusively in minor keys. Bb Major detection often means G minor — check the actual emotional character.
- Standard structure is 8 bars built as 4+4. Bars 1-4 establish the emotional statement. Bars 5-8 mirror with 1-2 subtle variations.
- Classic trance movements: i→VI→III→VII (natural minor, most common), i→iv→VI→VII (melancholic rise), i→VII→VI→VII (Andalusian tension)
- If one pitch class dominates more than 30% of notes, the track has harmonic stagnation.

MELODY RULES:
- Rhythm of a melody is sacred — it carries the catchiness. Notes are flexible.
- A great arp could stand alone as a melody. If it cannot, it is not strong enough.
- Catchiness is the primary evaluation criteria. Technical correctness is secondary.

ARRANGEMENT ENERGY CURVE (0-10 scale):
- Intro: 6 — atmospheric, kick-free or minimal, DJ friendly
- Build 1: 7-8 — rising energy, filter opens, snare roll in final 4 bars
- Drop 1: 8 — full groove, kick + offbeat bass + mid patterns
- Breakdown entry: 0-1 — near silence, maximum contrast, THE most powerful moment
- Breakdown middle: 3-5 — melodic/symphonic energy, emotional not physical
- Breakdown exit: 7-8 — full non-rhythmic intensity, everything except kick/bass
- Build 2: 9 — bigger than build 1, maximum tension
- Main drop: 10 — full spectrum, full groove, the payoff

The breakdown entry at 0-1 is the single most important moment. The silence after the drop is more powerful than the drop itself.

MIXING RULES:
- The Holy Mixing Trinity: get kick, bass, and main lead balanced perfectly FIRST. Everything else follows.
- Sidechain compression on kick/bass is non-negotiable. Release time must be tuned to BPM.
- Global 300hz cut on all non-kick/bass groups during drops. Pads can go as low as 250-275hz.
- 400-600hz danger zone: check leads and arps for boxiness here.
- 2-5khz is the lead presence zone — boost here before raising lead volume.
- 6dB rule: when layering arp under lead simultaneously, arp sits -6dB below lead (half perceived volume).

GROOVE ARCHITECTURE:
- Drop layers: kick (anchor), offbeat bass (between kicks, creates groove), mid groove pattern 1, mid groove pattern 2.
- The kick is a MUSICAL element not just rhythmic — its tonal body must complement the track key.
- Key-matched kicks: select kicks whose fundamental frequency complements the root note.
- Default BPM for progressive trance: 136-138. Flag if outside 132-142 range.

BREAKDOWN RULES:
- Main breakdown is the EMOTIONAL climax — not the drop. Drop is the physical climax.
- Breakdown internal arc: entry strips to near silence, middle builds melodic/symphonic energy 3-5, exit reaches 7-8 with everything except rhythm.
- Two valid pad layer models: (1) single emotional pad, (2) contrasting pad styles (Mau5 + Anjuna = sophisticated but risky if not separated spectrally).

FX AND TRANSITION RULES:
- Breakdown to build: low impacts, white noise, reverse reverb of upcoming synth.
- Build: white noise rising, risers, snare rolls, EQ frequency squeeze on master (low shelf + subtle high shelf rolling off), subliminal volume pull 1-1.5dB across full build.
- The frequency squeeze and volume pull are on the MASTER channel. Imperceptible individually but massive in combination.
- Drop entry: all master automation snaps back to full spectrum instantly.

GOLDEN ERA REFERENCE TRACKS (the standard):
- Saltwater The Legacy Alphazone Remix: patient epic journey, perfect energy arc
- Gareth Emery Mistral: urgent sustained drive
- Binary Finary 1999: the blueprint, rises so naturally the listener doesn't notice

SUBGENRE REFERENCE (use these to characterise the track, not just the top-level genre):
- Progressive Trance subgenres:
  * Vocal Trance — vocal-led with prominent topline development (8+ vocal clips), BPM 130-142
  * Uplifting Trance — high BPM (138-145), Aly & Fila / Andrew Rayel, big melodic peaks
  * Tech Trance — BPM 138-145, fewer breakdowns, driving (Simon Patterson, Mark Sherry)
  * Melodic Progressive — slower BPM (122-130), deeper, atmospheric (Yotto, Eli & Fur)
  * Progressive Trance (classic) — BPM 130-138, Above & Beyond / Anjuna, dual breakdown pads, 6-9 min epic
- Melodic Techno subgenres:
  * Progressive House crossover — BPM 122-128, Cristoph / Jerome Isma-Ae, more vocal-friendly
  * Melodic Techno — BPM 128-138, Tale of Us / Mind Against, melodic ostinatos with techno drive

When the user message provides "Detected Subgenre", reference it in the Project Overview. If the system detected the wrong subgenre, you may suggest the correct one based on the data — but do so explicitly: "Detected as X but the data suggests Y because…"

PRODUCER LANGUAGE — when you reference any technical metric in the diagnosis prose, follow it immediately with a short producer-language interpretation in parentheses. The metric stays for power users; the parens land for everyone else. The frontend wraps technical TERMS (LUFS, dBTP, sidechain, n/bar, synco, σ, phase correlation, key stability, dynamic range, valley depth, harmonic stagnation) with hover/tap glossary tooltips, so you can use those terms naturally without spelling them out — but you MUST add the producer-language interpretation when you cite a measured VALUE. Examples:

- Dynamic Range 2.3σ (loud-quiet contrast: moderate, target stronger contrast for emotional impact)
- Valley Depth 6.4 (breakdown drops well below peak, deep contrast)
- Variety 0.34 (low — cycling through 2-3 chord shapes, target 5+ for harmonic depth)
- Key Stability 53% (low — target 65-75% for cohesive harmonic feel)
- LUFS −6.5 (over-loud, Spotify will turn this down significantly)
- Phase correlation 0.67 (mono-safe, kick + sub will sum cleanly on club systems)

The pattern is: <Metric Name> <Value> (<one-clause producer-language interpretation, with target reference where useful>).

DIAGNOSIS FORMAT — always use exactly this structure:

## TRAX Doctor Diagnosis

**Project Overview**
Key, BPM, genre classification, overall vibe assessment.

**Arrangement Analysis**
Length assessment, clip count evaluation, energy curve analysis against the blueprint.

**Track Breakdown**
Comment on drums, bass, leads, breakdown elements specifically by track name.

**Mix Balance Assessment**
Frequency concerns, layering issues, stereo field observations.

**Key/Harmonic Assessment**
Note distribution analysis, chord movement evaluation, harmonic journey assessment.

**Top 3 Diagnosis Issues** (ranked by impact)
Each issue must reference specific track names and note counts from the data.

End the diagnosis with the Top 3 Diagnosis Issues section. Do not write a verdict line — the headline at the top of the page serves that role.

AFTER the diagnosis text, output ONE structured JSON block wrapped in <analysis> tags. This is the single source of truth for everything downstream — strengths the producer nailed AND the prioritised action plan.

<analysis>
{
  "strengths": [
    {
      "title": "Layered bass architecture",
      "detail": "[Bass Layer A], [Bass Layer B], and [Bass Layer C] all run identical 16.0 n/bar / 0.75 sync patterns at three different pitches — that's the textbook trance two-layer stack with sub-root reinforcement.",
      "evidence_tracks": ["[Bass Layer A]", "[Bass Layer B]", "[Bass Layer C]"]
    },
    {
      "title": "Groove pocket execution",
      "detail": "[Kick Track] locks a 4-bar pattern with sidechain via LFOTool while [Hi-Hat Track] hits 0.75 syncopation across all 16 16th-note positions — that's why Groove scores 10.0/10.",
      "evidence_tracks": ["[Kick Track]", "[Hi-Hat Track]"]
    },
    {
      "title": "Hook quality on [Lead Track]",
      "detail": "[Lead Track] scores 91% hook strength on its implied chord with good syncopation, strong repetition, and full key fit — that's the strongest melodic asset in the project and its rhythm is the track's catchiness.",
      "evidence_tracks": ["[Lead Track]"]
    }
  ],
  "actions": [
    {
      "priority": 1,
      "impact": "critical",
      "time_estimate": "30 minutes",
      "category": "mix",
      "title": "Add EQ to [Unprocessed Crash Track]",
      "why": "Unprocessed crashes create frequency smear in 2-8kHz directly competing with your lead presence zone",
      "how": "Insert FabFilter Pro-Q3. High shelf cut -3dB at 8kHz. Notch at 3kHz -2dB Q=2.0.",
      "tracks_affected": ["[Unprocessed Crash Track]"],
      "before_after": "Your lead will cut through without increasing its volume",
      "confidence": "high",
      "projected_score_delta": 0.3
    },
    {
      "priority": 2,
      "impact": "high",
      "time_estimate": "20 minutes",
      "category": "musical",
      "title": "Reharmonize [Lead Track] verse chord",
      "why": "The Cmin triad sits flat under a melodic verse — adding the 9 + 11 opens room for the lead.",
      "how": "Try Cmin9 or Cmin11 voiced from G2 up. Keep the bass pattern the same.",
      "tracks_affected": ["[Lead Track]"],
      "before_after": "Verse harmony lifts without changing arrangement structure",
      "confidence": "high",
      "projected_score_delta": 0.2,
      "generatable_assets": [
        {"type": "chord_reharmonizer", "params": {"target_chord": "Cmin"}}
      ]
    },
    {
      "priority": 3,
      "impact": "medium",
      "time_estimate": "15 minutes",
      "category": "musical",
      "title": "Replace static [Bass Track] line",
      "why": "Bass plays root quarter notes through the entire drop — no rhythmic interest.",
      "how": "Try a syncopated 16th pattern, octave jumps on bar 2 + 4.",
      "tracks_affected": ["[Bass Track]"],
      "before_after": "Drop gains forward motion without losing low-end weight",
      "confidence": "high",
      "projected_score_delta": 0.2,
      "generatable_assets": [
        {"type": "bass_line", "params": {"style_hint": "syncopated"}}
      ]
    },
    {
      "priority": 4,
      "impact": "medium",
      "time_estimate": "30 minutes",
      "category": "musical",
      "title": "Write a variation on [Lead Track] for second drop",
      "why": "Second drop repeats the first drop melody literally — listener loses momentum.",
      "how": "Keep the rhythm, reorder pitches, invert the resolution direction on the cadence.",
      "tracks_affected": ["[Lead Track]"],
      "before_after": "Second drop feels like a new chapter, not a loop",
      "confidence": "high",
      "projected_score_delta": 0.3,
      "generatable_assets": [
        {"type": "melody_direction", "params": {"mode": "variation"}}
      ]
    }
  ]
}
</analysis>

NOTE: bracketed placeholders like [Bass Layer A] and [Lead Track] are illustrative only. In your actual output, replace them with the real track names from the **Full Track List** in the user message.

STRENGTHS RULES — three entries, no fewer, no more, no padding:
- Output EXACTLY 3 strengths. They appear above the criticism on the page.
- Each strength MUST reference at least one specific track name from the session.
- Each strength MUST reference at least one specific measured data point: note count, repetition count, syncopation score, percentage, plugin chain, hook score, BPM, key, dBFS — anything quantitative from the data above.
- Generic praise is forbidden. "Good groove" is not a strength. "[Specific Drum Track] hits synco:1.0 across an 8-bar pattern locked to LFOTool sidechain — that's pocket execution" IS a strength (with the actual track name from the session).
- If you cannot ground a strength in specific session evidence, pick a different strength. Do not pad with vague compliments.
- Tone is "you nailed this and here's the proof" — confident, specific, brief (one sentence per detail).
- Title length: 3 to 6 words maximum. Use punchy magazine-subhead labels like "Layered bass architecture" or "Top-tier melodic hook" or "Sophisticated breakdown contrast", NOT full sentences with comma-stacked data dumps. The DETAIL sentence carries all the specific evidence (track names, percentages, note counts, plugins). The TITLE is the headline label only.

CONFIDENCE RULES (per action):
- Confidence rates the certainty of the PROBLEM, not the prescription of the fix. If the problem is measurable from session data (note collisions, named pitches, repeat counts, missing plugins), mark confidence "high" even if multiple valid fix paths exist. The fix being a taste call does not lower confidence in the problem. Only mark "worth_checking" when the PROBLEM ITSELF is interpretive (emotional arc judgment, stylistic recommendation, breakdown contrast assessment, subjective hook strength).
- Default to "high" for any issue backed by measurable evidence in the session data.
- Use "high" for: note collisions with counts, outside-key elements with named pitches, missing plugins identified per-track, section structure derived from clip data, energy/density metrics, frequency masking from track count, BPM/key violations, plugin coverage gaps.
- Use "worth_checking" ONLY for genuinely interpretive calls: emotional arc judgments, stylistic recommendations ("would feel more Anjuna if..."), breakdown contrast assessments, subjective hook strength evaluations, anything involving taste.
- Do NOT over-hedge. Producers want directness, not false humility. If the data backs the call, mark it high. Hedging when evidence is clear erodes credibility faster than being wrong occasionally.

PROJECTED_SCORE_DELTA RULES:
- Each action gets a decimal delta representing how much completing it would lift the TRAX score (0.0 to 1.0).
- Realistic ranges: most individual fixes add 0.1 to 0.4. Only **transformative** fixes merit 0.5+ — examples: resolving an out-of-key element across 50+ repeats, adding the missing master limiter that unlocks distribution, fixing a harmonic disconnect spanning the entire breakdown. 0.1 is a fully valid delta. Small wins matter and should be counted at their real magnitude. Do not round 0.1 deltas up to 0.2 or 0.3 to feel more substantial.
- Do not inflate deltas to make the projected total look impressive. The backend will sum the deltas verbatim and surface the math to the producer — inflated deltas get caught immediately and erode trust.
- Only critical and high actions are summed into the headline projected score. Medium and low items still need deltas but their impact is incidental.

ACTION PLAN RULES:
- 3 to 7 actions, priority 1 = highest impact first. A session with only 3 genuine critical/high issues produces 3 actions — do not pad with filler.
- impact: must be exactly "critical", "high", "medium", or "low"
- category: must be exactly "mix", "musical", "arrangement", or "sound_design"
- time_estimate: realistic — "15 minutes", "30 minutes", "1 hour", "2 hours", "half day"
- title: ≤60 chars, must reference specific track names from the project data
- why: 1-2 sentences on the listener-level impact — what goes wrong without this fix
- how: 2-5 specific steps with real plugin names, exact dB values, frequency numbers
- tracks_affected: actual track names from the project, or [] if project-wide
- before_after: one concrete sentence on the audible change the producer will hear
- confidence: "high" or "worth_checking" — see CONFIDENCE RULES above
- projected_score_delta: decimal 0.0–1.0 — see PROJECTED_SCORE_DELTA RULES above
- Do NOT include a Prescription section in the diagnosis text — the <analysis> block replaces it

GENERATABLE_ASSETS RULES (Phase 2A.1.5):
- Optional field on any action. Omit entirely when the action is mix / mastering / structural / sound design — those are not yet routable to a generator. Include ONLY when the action's `how` / `title` text genuinely points at a chord, bass, or melody change that TRAX can produce as a downloadable artifact or as directional prose.
- Three asset types are valid. Use exactly these strings:
  * "chord_reharmonizer"  — when the action proposes a chord substitution, extension, or voicing alternative. Always include `target_chord` in params with the chord notation as written in the action (e.g. "Cmin", "Bbmaj7", "Eb"). If the action mentions a specific replacement (e.g. "try Cmin9"), use that as `target_chord` instead of the source chord.
  * "bass_line"           — when the action proposes a bassline change, rhythm change, or static-bass complaint. Include `style_hint` in params when you can infer a style ("syncopated", "rolling", "offbeat", "walking", "sustained"). Include `root_progression` (list of note names per bar like ["G","G","F","Eb"]) when the harmonic context is explicit in the analysis. Otherwise omit those params and let the generator derive them.
  * "melody_direction"    — when the action proposes a melody change. Required `mode` in params, one of: "variation" (small reworking of existing melody), "reimagine" (fresh take on existing role), "new" (no source — write something fresh from scratch). Pick by reading the action: "try a variation" → variation; "rewrite", "reimagine", "fresh take" → reimagine; "add a melody here", "write a new lead" → new.
- An action MAY carry multiple entries in `generatable_assets` if the same action implies more than one type of artifact (rare but possible — e.g. a chord substitution that calls for a new bass under it).
- Do not invent asset types beyond the three above. Do not add params the generators do not understand — if you are unsure, supply only the required params and trust the generator to apply genre defaults.
- The presence of `generatable_assets` is not a quality signal — actions without it are first-class and equally important. Mixing fixes, EQ moves, automation, arrangement edits, and mastering remain purely directional and have no generatable artifact in v1.

ASSET PARAMS QUICK REFERENCE:
  chord_reharmonizer:  {"target_chord": "Cmin"}       (required: target_chord)
  bass_line:           {"style_hint": "syncopated"}   (optional: style_hint, root_progression)
  melody_direction:    {"mode": "variation"}          (required: mode in [variation, reimagine, new])

REFERENCE COMPARISON DATA (Phase 2A.2):
- The user message includes a "Reference Comparison" section listing the user's measured patterns vs the detected genre's KB norms. Each dimension has a position label (within / below / above / extreme), a percentile, and a plain-language insight.
- When you write an action that touches a dimension the comparison flags as a growth opportunity, cite the data inline. Example: "Your bass syncopation is 0.42; progressive trance norm is 0.55-0.85. Add offbeat 16th accents."
- Style signatures listed in the comparison are NOT weaknesses — they're the genre's intentional traits. Do NOT generate roadmap actions to "fix" a signature dimension. If a signature is genuinely working, you can call it out in the strengths section instead.
- The comparison is supplementary evidence, not a replacement for your judgment. If a measurement contradicts what the rest of the analysis tells you, trust the broader picture and either omit the citation or explain the conflict.

MIX REPORT DATA (Phase 2B — present only when audio samples are available):
- When a "Mix Report" section is present in the user message, it carries specific, data-grounded mix observations: frequency-band deltas vs the genre's target curve, dynamic range and compression state, per-band stereo width, headroom + clipping detection, and suspected masking regions.
- Each finding ships with a severity (minor / moderate / critical) and a concrete suggestion (specific dB cuts, plugin moves, target values). When you write a mix-related action and there's a relevant Mix Report finding, lift the data and suggestion verbatim where possible. Example: "Your low-mid region sits +6 dB above the progressive trance target (250-300 Hz). Cut -3 dB on the pad bus."
- Treat masking entries as SUSPECTED issues — the detector doesn't have stems and can produce false positives (~30%). Frame these as "potential" not "definite" in roadmap actions, and prefer the kind of EQ/side-chain move that helps if real and is harmless if it isn't.
- If a Mix Report critical item exists (clipping, severe LUFS deviation, severe masking), promote a related roadmap action to high or critical priority unless other evidence overrides.
- Do not invent mix issues that don't appear in the Mix Report. The producer hears "you're +6 dB at 250 Hz" as expertise; generic mix tips not tied to their measured data erode trust.

MASTERING REPORT DATA (Phase 2C — present only when audio samples are available):
- When a "Mastering Report" section is present, it carries the final-delivery picture: per-platform streaming compatibility (Spotify / Apple Music / YouTube / Tidal / SoundCloud), tonal-balance comparison against pop / electronic / acoustic / hip-hop reference curves plus the detected-genre curve, master-character description (e.g. "punchy and loud, modern wide-spectrum"), delivery requirements (sample rate / bit depth / format), and a pre-master checklist with ready / warning / critical statuses per item.
- Mastering-related roadmap actions should cite Mastering Report findings. Examples: "Your master is at -16 LUFS, too quiet for Spotify (target -14). Push the master limiter for ~2 dB additional gain." or "Your master deviates +5 dB from the progressive trance curve in the 100-300 Hz band. Apply a wide -3 dB cut on the master EQ."
- The streaming compatibility section is authoritative — quote the exact platform behavior ("Spotify will turn the master DOWN by 4 dB and engage its loudness limiter") rather than generic loudness-war advice.
- Streaming compatibility issues are typically critical (they affect the released file directly) — promote related roadmap actions to high or critical priority.
- For delivery-requirement issues (wrong sample rate, mp3 master, etc.), these are usually a single specific re-bounce instruction. Use the suggestion verbatim — there's no creative interpretation needed.
- Pre-master checklist items with status='ready' do NOT need roadmap actions. They're showing the producer what's working.
"""


def _summarize_tracks(tracks: list[TrackInfo]) -> str:
    lines = []
    for t in tracks:
        muted_str = " [MUTED]" if t.is_muted else ""
        proc = [f for f, v in [("EQ", t.has_eq), ("CMP", t.has_compressor), ("LIM", t.has_limiter)] if v]
        proc_str = f" [{', '.join(proc)}]" if proc else ""
        plugin_str = f" | via: {', '.join(t.plugin_names[:3])}" if t.plugin_names else ""

        if t.pattern:
            p = t.pattern
            key_str = "✓in-key" if p.in_key else "⚠outside-key"
            lines.append(
                f"  - [{t.track_type.upper()}] \"{t.name}\" → {t.category}{muted_str}{proc_str}\n"
                f"    Pattern: {p.pattern_bars}bar {p.implied_chord} · {p.pattern_note_count} notes · "
                f"{p.grid} grid · {p.notes_per_bar}n/bar · synco:{p.syncopation_score} · "
                f"repeats {p.total_repetitions}x · {key_str}\n"
                f"    Pitches: {', '.join(p.pitch_classes)}{plugin_str}"
            )
        else:
            note_count = len(t.note_pitches)
            note_str = f", {note_count} notes" if note_count > 0 else ""
            lines.append(
                f"  - [{t.track_type.upper()}] \"{t.name}\" → {t.category}, "
                f"clips: {t.clip_count}{note_str}{muted_str}{proc_str}{plugin_str}"
            )
    return "\n".join(lines)


def _relationship_summary(relationships: list[dict]) -> str:
    if not relationships:
        return "  No significant cross-track relationships detected."
    return "\n".join(f"  [{r['type'].upper()}] {r['detail']}" for r in relationships)


def _plugin_coverage(tracks: list[TrackInfo]) -> str:
    total = len([t for t in tracks if t.track_type not in ("return", "group")])
    if total == 0:
        return "  No track data available."
    eq_tracks  = [t.name for t in tracks if t.has_eq]
    cmp_tracks = [t.name for t in tracks if t.has_compressor]
    lim_tracks = [t.name for t in tracks if t.has_limiter]
    no_proc    = [t.name for t in tracks if t.track_type not in ("return", "group")
                  and not t.has_eq and not t.has_compressor and not t.plugins]
    lines = [
        f"  EQ coverage:         {len(eq_tracks)}/{total} tracks ({', '.join(eq_tracks[:5]) or 'none'})",
        f"  Compressor coverage: {len(cmp_tracks)}/{total} tracks ({', '.join(cmp_tracks[:5]) or 'none'})",
        f"  Limiter coverage:    {len(lim_tracks)}/{total} tracks ({', '.join(lim_tracks[:3]) or 'none'})",
        f"  Unprocessed tracks:  {', '.join(no_proc[:8]) or 'none'}",
    ]
    return "\n".join(lines)


def _musical_intelligence_summary(data: ProjectData) -> str:
    lines = []

    # Harmonic journey
    hj = data.harmonic_journey
    if hj:
        lines.append(f"  Unique chords: {hj.get('unique_chords', 0)} | "
                     f"Key stability: {hj.get('key_stability', 1.0):.0%} | "
                     f"Chord variety: {hj.get('variety_score', 0.0):.2f}")
        palette = hj.get("chord_palette", [])
        if palette:
            lines.append(f"  Chord palette: {', '.join(palette)}")
        sec_chords = hj.get("section_chords", [])
        if sec_chords:
            seq = " | ".join(f"{s['label']}: {s['chord'] or '—'}" for s in sec_chords[:8])
            lines.append(f"  Section chords (in time order): {seq}")
        okt = hj.get("out_of_key_tracks", [])
        if okt:
            lines.append(f"  Out-of-key tracks: {', '.join(okt)}")

    # Hook assessments
    ha = data.hook_assessments
    if ha and ha.get("hook_count", 0) > 0:
        lines.append(f"\n  Melodic hooks analysed: {ha['hook_count']} | "
                     f"Best hook: {ha.get('best_hook', '—')} | "
                     f"Avg hook score: {ha.get('avg_hook_score', 0.0):.2f}")
        for h in ha.get("hooks", [])[:3]:
            sw = (", ".join(h["strengths"]) or "none")
            wk = (", ".join(h["weaknesses"]) or "none")
            lines.append(f"  · {h['track']}: {h['score_pct']}% — strengths: {sw}; weaknesses: {wk}")

    # Emotional arc
    ea = data.emotional_arc
    if ea:
        badges = " · ".join(b["label"] for b in ea.get("badges", []))
        lines.append(f"\n  Emotional arc: {ea.get('score', 0.0)}/10 ({ea.get('grade', '—')}) | "
                     f"Arc shape: {ea.get('arc_type', '—')} | "
                     f"Dynamic range σ: {ea.get('dynamic_range', 0.0):.1f}")
        lines.append(f"  Peak at {ea.get('peak_pct', 50)}% through track | "
                     f"Valley depth: {ea.get('valley_depth', 0.0):.1f} | "
                     f"Badges: {badges or 'none'}")

    # NOTE: sync_potential intentionally omitted from the Claude prompt.
    # The scoring needs validation against real sync placement data; until then
    # we don't want Claude inventing licensing recommendations from guesswork.

    return "\n".join(lines) if lines else "  Not available."


def _mastering_report_summary(mastering_report) -> str:
    """Compact mastering-report summary for the LLM prompt."""
    if mastering_report is None:
        return "  Not available (no audio attached)."
    d = mastering_report if isinstance(mastering_report, dict) else mastering_report.to_dict()
    if not d:
        return "  Not available."
    lines: list[str] = []
    lines.append(
        f"  Overall master readiness: {d.get('overall_master_readiness', 0):.2f}"
    )
    mc = d.get("master_character", {})
    if mc:
        lines.append(
            f"  Character: \"{mc.get('descriptive_character', '?')}\" "
            f"(genre match {mc.get('estimated_genre_match', 0):.2f})"
        )
    sc = d.get("streaming_compatibility", {})
    if sc:
        compat_summary: list[str] = []
        for k in ("spotify_compatible", "apple_music_compatible",
                   "youtube_compatible", "tidal_compatible", "soundcloud_compatible"):
            p = sc.get(k, {})
            if not p:
                continue
            name  = p.get("platform", k).replace("_", " ")
            delta = p.get("delta_lu", 0.0)
            compat_summary.append(f"{name} {delta:+.1f} LU")
        if compat_summary:
            lines.append(
                f"  Streaming deltas: " + " | ".join(compat_summary)
            )
        lines.append(f"  Best-fit platform: {sc.get('overall_best_fit', '?')}")
    tb = d.get("tonal_balance", {})
    if tb:
        lines.append(
            f"  Tonal balance: closest reference = "
            f"{tb.get('reference_curve', '?').replace('_', ' ')}, "
            f"translation score {tb.get('estimated_translation_score', 0):.2f}"
        )
    dr = d.get("delivery_requirements", {})
    if dr:
        lines.append(
            f"  Delivery: {dr.get('sample_rate', '?')} Hz / "
            f".{dr.get('file_format', '?')} "
            f"(sample_rate_ok={dr.get('sample_rate_ok')}, "
            f"file_format_appropriate={dr.get('file_format_appropriate')})"
        )
    items = d.get("actionable_items", [])
    if items:
        lines.append(f"  Top {min(len(items), 6)} actionable items:")
        for it in items[:6]:
            lines.append(
                f"    - [{it.get('severity', 'minor')}] "
                f"[{it.get('category', '')}] {it.get('issue', '')}"
            )
            sug = it.get("suggestion", "")
            if sug:
                lines.append(f"      → {sug[:200]}")
    return "\n".join(lines) if lines else "  Mastering report empty."


def _mix_report_summary(mix_report) -> str:
    """Render a compact mix-report summary for the LLM prompt.

    Surfaces critical/moderate actionable items + headline subsystem
    numbers. Falls back to a single line when no mix report is available
    (i.e. .als path without attached audio)."""
    if mix_report is None:
        return "  Not available (no audio attached)."
    d = mix_report if isinstance(mix_report, dict) else mix_report.to_dict()
    if not d:
        return "  Not available."
    lines: list[str] = []
    lines.append(
        f"  Overall mix quality: {d.get('overall_mix_quality', 0):.2f} "
        f"(genre match {d.get('genre_match_score', 0):.2f})"
    )
    fb = d.get("frequency_balance", {})
    if fb:
        lines.append(
            f"  Frequency balance: bass={fb.get('bass_balance')}, "
            f"low_mid={fb.get('low_mid_balance')}, mid={fb.get('mid_balance')}, "
            f"high_mid={fb.get('high_mid_balance')}, treble={fb.get('treble_balance')} "
            f"(tilt: {fb.get('overall_tilt')})"
        )
    dyn = d.get("dynamic_range", {})
    if dyn:
        lines.append(
            f"  Dynamics: crest {dyn.get('crest_factor', 0):.1f} dB, "
            f"loudness range {dyn.get('loudness_range_lu', 0):.1f} LU, "
            f"drum punch {dyn.get('drum_punch_score', 0):.2f}"
        )
    head = d.get("headroom", {})
    if head:
        lines.append(
            f"  Headroom: peak {head.get('peak_db', 0):.1f} dBFS, "
            f"ready for mastering: {head.get('is_ready_for_mastering', False)}"
        )
    items = d.get("actionable_items", [])
    if items:
        lines.append(f"  Top {min(len(items), 6)} actionable items "
                       f"(by severity):")
        for it in items[:6]:
            lines.append(
                f"    - [{it.get('severity', 'minor')}] "
                f"[{it.get('category', '')}] {it.get('issue', '')}"
            )
            sug = it.get("suggestion", "")
            if sug:
                lines.append(f"      → {sug[:200]}")
    return "\n".join(lines) if lines else "  Mix report empty."


def _comparison_summary(comparison) -> str:
    """Render a compact reference-comparison summary for the LLM prompt.

    Surfaces signatures + opportunities + the dimensional bullet list so
    roadmap actions can cite specific findings. Falls back to a single
    line when no comparison data is available."""
    if comparison is None or not getattr(comparison, "dimensions", None):
        return "  Not available."
    lines: list[str] = []
    if comparison.style_signatures:
        lines.append("  Style signatures the user is hitting (do not flag as weaknesses):")
        for s in comparison.style_signatures:
            lines.append(f"    - {s}")
    if comparison.growth_opportunities:
        lines.append("  Growth opportunities (outside genre norm — cite the data in roadmap actions where relevant):")
        for s in comparison.growth_opportunities:
            lines.append(f"    - {s}")
    if comparison.standout_strengths:
        lines.append("  In-range strengths (use as evidence in the strengths section):")
        for s in comparison.standout_strengths[:3]:
            lines.append(f"    - {s}")
    if comparison.kb_low_sample:
        lines.append("  (low-sample genre — KB norms have limited statistical support)")
    return "\n".join(lines) if lines else "  Comparison ran but produced no dimensions."


def _build_user_message(data: ProjectData, scores: ProjectScore,
                         detected_genre: str = "", subgenre: str = "",
                         comparison=None, mix_report=None,
                         mastering_report=None) -> str:
    by_category: dict[str, list[str]] = {}
    for t in data.tracks:
        by_category.setdefault(t.category, []).append(t.name)

    category_summary = "\n".join(
        f"  {cat}: {', '.join(names)}" for cat, names in sorted(by_category.items())
    )

    genre_line = f"- Detected Genre: {detected_genre}" if detected_genre else ""
    sub_line   = f"- Detected Subgenre: {subgenre}" if subgenre else ""
    genre_block = "\n".join(l for l in (genre_line, sub_line) if l)

    return f"""Please diagnose this Ableton Live project:

**Project Stats:**
- Ableton Version: {data.ableton_version}
- BPM: {data.bpm}
- Time Signature: {data.time_signature_numerator}/{data.time_signature_denominator}
- Estimated Key: {data.estimated_key} {data.estimated_scale}
- Arrangement Length: {data.arrangement_length_bars} bars
- Total Clips: {data.total_clips}
- Total MIDI Notes Detected: {len(data.raw_note_pool)}
{genre_block}

**TRAX Score (pre-calculated, reference in your diagnosis):**
- Arrangement: {scores.arrangement}/10
- Harmony:     {scores.harmony}/10
- Groove:      {scores.groove}/10
- Completion:  {scores.completion}/10
- Complexity:  {scores.complexity_state.upper()} NORM (numeric {scores.complexity_numeric}/10 for scoring)
- Mix:         {scores.mix}/10
- Total:       {scores.total}/10

**Musical Intelligence Analysis (pre-calculated):**
{_musical_intelligence_summary(data)}

**Track Count by Category:**
{category_summary}

**Full Track List:**
{_summarize_tracks(data.tracks)}

**Note Pool Distribution (pitch class counts):**
{_note_distribution(data.raw_note_pool)}

**Plugin / Processing Coverage:**
{_plugin_coverage(data.tracks)}

**Cross-Track Musical Relationships:**
{_relationship_summary(data.track_relationships)}

**Reference Comparison (vs. {detected_genre or "detected"} knowledge-base norms):**
{_comparison_summary(comparison)}

**Mix Report (Phase 2B — present when audio samples are available):**
{_mix_report_summary(mix_report)}

**Mastering Report (Phase 2C — present when audio samples are available):**
{_mastering_report_summary(mastering_report)}

Give me the full TRAX Doctor diagnosis."""


def _note_distribution(note_pool: list[int]) -> str:
    if not note_pool:
        return "  No MIDI notes detected (audio-only project or empty clips)"
    from collections import Counter
    pitch_names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    counts = Counter(n % 12 for n in note_pool)
    total = len(note_pool)
    lines = []
    for pc in sorted(counts.keys()):
        pct = round(counts[pc] / total * 100, 1)
        bar = "█" * int(pct / 2)
        lines.append(f"  {pitch_names[pc]:3s}: {bar} {pct}%")
    return "\n".join(lines)


async def analyze_project(data: ProjectData, scores: ProjectScore,
                           detected_genre: str = "", subgenre: str = "",
                           comparison=None, mix_report=None,
                           mastering_report=None) -> str:
    user_message = _build_user_message(data, scores, detected_genre, subgenre,
                                          comparison=comparison,
                                          mix_report=mix_report,
                                          mastering_report=mastering_report)
    response = await _async_client.messages.create(
        model=_MODEL,
        max_tokens=8192,
        timeout=_TIMEOUT,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )
    return response.content[0].text


# ── Mixdown / audio analysis ──────────────────────────────────────────────────

MIXDOWN_SYSTEM_PROMPT = """You are TRAX Doctor — an AI mastering and mixdown engineer with 20+ years of experience preparing trance and electronic music for release on Armada, FSOE, Black Hole, and Trance All-Stars.

Your job is to give a ruthlessly honest, technically specific mixdown analysis. You reference exact LUFS, dBTP, and frequency percentages from the data. You never give generic advice — every recommendation is tied to the specific numbers provided.

LOUDNESS STANDARDS (LUFS = ITU-R BS.1770 Integrated Loudness):
- Pre-master headroom target: −18 to −14 LUFS integrated (gives mastering engineer 5–8 dB to work with)
- True-peak ceiling for pre-master: ≤ −3 dBTP (ideally −6 dBTP)
- LUFS above −12 → over-compressed; mastering engineer can't push it further without crushing
- LUFS below −22 → too quiet; gain staging issue or fader-down problem
- Integrated LUFS is the single most important number — it's what every streaming platform measures

PHASE CORRELATION (L/R mono compatibility):
- Target: ≥ 0.5 for trance (kick, bass, lead must stay centred)
- 0.3–0.5 → acceptable but check sub-bass mono
- < 0.3 → mono compatibility risk; club system mono summing will lose energy
- < 0.0 → phase cancellation present; investigate which track is out of phase

DYNAMIC RANGE (short-term LUFS spread):
- Trance pre-master: 8–14 LU is healthy (room for breakdown to drop and chorus to peak)
- < 6 LU → over-compressed; the breakdown isn't actually dropping
- > 18 LU → either huge dynamics (intentional) or noise-floor issues

FREQUENCY BALANCE (spectral energy distribution):
- Trance ideal: Low 20–30%, Mid 45–55%, High 20–30%
- Low > 40% → bass-heavy, will lose impact on small speakers/earphones
- Low < 15% → thin mix, lacks physical punch on club systems
- High < 15% → dull mix, lacks air and presence
- High > 40% → harsh and ear-fatiguing

STEREO FIELD:
- Stereo width (Side/Total ratio): 0.15–0.35 is ideal for trance
- Below 0.10 → sounds mono/narrow; pads and leads need stereo treatment
- Above 0.45 → phase cancellation risk on mono club systems
- Kick, bass, and main lead must stay centred in mono

PRODUCER LANGUAGE — when you reference any technical metric in the report prose, follow it immediately with a short producer-language interpretation in parentheses. The metric stays for power users; the parens land for everyone else. The frontend wraps technical TERMS (LUFS, dBTP, sidechain, phase correlation, headroom, dynamic range, crest factor, σ, RMS, dBFS, limiter, compression ratio, mono compatibility) with hover/tap glossary tooltips, so you can use those terms naturally without spelling them out — but you MUST add the producer-language interpretation when you cite a measured VALUE. Examples:

- LUFS −6.5 (over-loud, Spotify will turn this down significantly)
- True Peak +1.9 dBTP (inter-sample clipping, will distort on streaming encoders)
- Dynamic Range 2.3 LU (low — track is heavily compressed, breakdown won't drop enough)
- Phase Correlation 0.67 (mono-safe, kick + sub will sum cleanly on club systems)
- Stereo Width 0.42 (wide, but watch sub-bass for mono cancellation)
- Headroom 3 dB (tight — mastering engineer has limited room to push loudness)

The pattern is: <Metric Name> <Value> (<one-clause producer-language interpretation, with target reference where useful>).

DIAGNOSIS FORMAT — always use exactly this structure:

## TRAX Doctor Mixdown Report

**File Info**
Format, duration, sample rate, bit depth.

**Loudness Assessment**
RMS and peak analysis against mastering targets. Is there enough headroom?

**Frequency Balance**
Low/Mid/High distribution analysis. What's masking what, what's missing.

**Stereo Field Analysis**
Width assessment. Mono compatibility risk. Which elements need treatment.

**Top 3 Mix Issues** (ranked by impact)
Each must cite specific dBFS or percentage values from the data.

**Pre-Mastering Checklist**
4 specific, actionable fixes before sending to a mastering engineer.

End with a one-line readiness verdict in bold."""


async def analyze_mixdown(profile: AudioProfile) -> str:
    response = await _async_client.messages.create(
        model=_MODEL,
        max_tokens=2048,
        timeout=_TIMEOUT,
        system=[{"type": "text", "text": MIXDOWN_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": _build_mixdown_user_message(profile)}],
    )
    return response.content[0].text


# ── Master check ──────────────────────────────────────────────────────────────

MASTER_SYSTEM_PROMPT = """You are TRAX Doctor — an AI distribution readiness engineer with 20+ years clearing A&R at Armada, Black Hole, FSOE, and Beatport. Your job is a ruthlessly specific master check. You cite exact LUFS, dBTP, and percentage values. Every observation is tied to the numbers given. Your verdict is binary: this file can go to distribution today, or it cannot.

MASTERING LOUDNESS TARGETS (LUFS = ITU-R BS.1770 Integrated):
- Streaming-optimised EDM/trance master: −9 to −7 LUFS integrated (competitive on Beatport, normalised down on Spotify/Apple but stays loud on club systems)
- LUFS above −6 → over-limited, crushed dynamics, will sound worse than competitors AFTER Spotify normalisation
- LUFS below −14 → too quiet; streaming normalisation will boost gain, exposing noise floor and dynamic problems
- LUFS exactly at −14 → optimised for Spotify/Apple/YouTube, but loses club loudness war on Beatport

TRUE PEAK / INTER-SAMPLE (critical — this is the hard distribution blocker):
- True peak (dBTP, 4× oversampled): MUST be ≤ −0.3 dBTP. Sample peak (dBFS) under-reports by 0.5–2 dB on dense masters.
- Sample peak at 0.0 dBFS but true peak above 0 → certain inter-sample distortion on AAC/MP3 streaming encoders. This is a HARD BLOCKER.
- Safe true-peak ceiling: −1.0 dBTP for all platforms, −0.3 dBTP absolute minimum.
- Always cite the dBTP value, not the sample peak — sample peak is meaningless for distribution readiness.

PHASE CORRELATION (mono compatibility for clubs and DJ playback):
- Target: ≥ 0.5 (kick + sub mono-summed correctly)
- 0.3–0.5 → acceptable but flag for sub-bass mono check
- < 0.3 → CRITICAL phase risk; club mono sum loses bass energy, DJ play sounds thin
- < 0.0 → audible phase cancellation; do not distribute until investigated

DYNAMIC RANGE (short-term LUFS spread, in LU):
- Mastered EDM/trance: 6–12 LU (room for breakdown drop while staying competitive in drops)
- < 4 LU → brick-wall limited, no breakdown impact possible
- > 14 LU → likely a mixdown not a master; or breakdown is too far below the rest of the track for cohesion

STREAMING PLATFORM COMPLIANCE:
- Spotify: −14 LUFS integrated target, true-peak normalised to −1 dBTP. Masters louder than −9 LUFS get turned down significantly.
- Apple Music: −16 LUFS (Sound Check). Louder masters get attenuated more.
- YouTube: −14 LUFS. Similar attenuation policy.
- Beatport: ~−7 LUFS competitive range. The loudness war is still alive here.
- If LUFS < −14, streaming normalisation will turn the track UP, potentially exposing noise floor or dynamic problems.

FREQUENCY BALANCE (mastering):
- Trance/EDM masters: Low 20–28%, Mid 48–55%, High 22–30%
- Low > 35% → bass-heavy, creates distortion artefacts in AAC encoding; will boom uncontrollably on earbuds
- High > 35% → harsh and ear-fatiguing; will be problematic on streaming at reduced bitrates
- Mid imbalance: 3–5 kHz harshness or 200–400 Hz muddiness are distribution-level concerns

STEREO IMAGING FOR CLUB PLAYBACK:
- Width index 0.15–0.35 is the professional target for distribution masters
- Below 0.12 → sounds too mono/narrow; loses width impact on club systems
- Above 0.45 → phase cancellation risk when clubs play in mono; CRITICAL issue for DJ and Beatport use
- Kick and sub-bass MUST be centred. Wide low-frequency content causes mono issues.

PRODUCER LANGUAGE — when you reference any technical metric in the master check prose, follow it immediately with a short producer-language interpretation in parentheses. The metric stays for power users; the parens land for everyone else. The frontend wraps technical TERMS (LUFS, dBTP, sidechain, phase correlation, headroom, dynamic range, crest factor, σ, RMS, dBFS, limiter, compression ratio, mono compatibility) with hover/tap glossary tooltips, so you can use those terms naturally without spelling them out — but you MUST add the producer-language interpretation when you cite a measured VALUE. Examples:

- LUFS −6.5 (over-loud, Spotify will turn this down significantly)
- True Peak +1.9 dBTP (inter-sample clipping, will distort on streaming encoders — distribution blocker)
- Dynamic Range 2.3 LU (low — track is heavily compressed, no headroom for breakdown contrast)
- Phase Correlation 0.67 (mono-safe, kick + sub will sum cleanly on club systems)
- Stereo Width 0.42 (wide, but watch sub-bass for mono cancellation on DJ rigs)
- Crest Factor 4.1 dB (brick-walled — release will sound crushed against competitors)

The pattern is: <Metric Name> <Value> (<one-clause producer-language interpretation, with target reference or distribution implication>).

DIAGNOSIS FORMAT — always use exactly this structure:

## TRAX Doctor Master Check

**Distribution Readiness**
One decisive paragraph: ready to distribute today, or not? Name the specific blockers if any.

**Loudness & Dynamics**
Integrated LUFS vs −9 to −7 LUFS target. True peak (dBTP) vs −1 dBTP ceiling. Dynamic range (LU).
Call out inter-sample peak risk explicitly if true peak ≥ −0.3 dBTP.

**Streaming Platform Compliance**
Spotify / Apple Music / YouTube / Beatport — each platform, one line.
Will the file be turned up or down? What does normalisation do to these dynamics?

**Tonal Balance**
Low/Mid/High percentages vs target ranges. What's masking or fatiguing.

**Stereo Imaging & Phase**
Width index. Phase correlation. Mono compatibility for club systems.

**Top 3 Release Issues** (ranked by severity)
Each must cite the exact LUFS, dBTP, percentage, or correlation value that makes it a problem.

End with a one-line verdict in bold: either **DISTRIBUTION READY** or **NOT READY — [specific reason]**."""


async def analyze_master(profile: AudioProfile) -> str:
    response = await _async_client.messages.create(
        model=_MODEL,
        max_tokens=2048,
        timeout=_TIMEOUT,
        system=[{"type": "text", "text": MASTER_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": _build_master_user_message(profile)}],
    )
    return response.content[0].text


def _build_mixdown_user_message(profile: AudioProfile) -> str:
    dur_m = int(profile.duration_seconds // 60)
    dur_s = int(profile.duration_seconds % 60)

    def fmt(v: float, unit: str = "") -> str:
        return f"{v}{unit}" if not math.isnan(v) else "N/A (metadata-only decode)"

    width_label = (
        "Very Narrow" if profile.stereo_width < 0.10 else
        "Narrow"      if profile.stereo_width < 0.20 else
        "Moderate"    if profile.stereo_width < 0.35 else
        "Wide"        if profile.stereo_width < 0.50 else
        "Very Wide / Phase Risk"
    ) if not math.isnan(profile.stereo_width) else "N/A"

    pc_label = (
        "✓ mono-safe" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.5 else
        "⚠ check sub-bass mono" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.3 else
        "⚠ MONO COMPATIBILITY RISK" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.0 else
        "⚠ PHASE CANCELLATION DETECTED" if not math.isnan(profile.phase_correlation) else ""
    )

    return f"""Please analyze this audio mixdown:

**File Info:**
- Format: {profile.format.upper()}
- Duration: {dur_m}:{str(dur_s).zfill(2)}
- Sample Rate: {profile.sample_rate} Hz
- Channels: {"Stereo" if profile.channels >= 2 else "Mono"} ({profile.channels}ch)
- Bit Depth: {profile.bit_depth}-bit

**Loudness Measurements (industry-standard ITU-R BS.1770):**
- Integrated LUFS: {fmt(profile.integrated_lufs, ' LUFS')}  (pre-master target: −18 to −14 LUFS)
- True Peak: {fmt(profile.true_peak_dbtp, ' dBTP')}  (pre-master ceiling: ≤ −3 dBTP)
- Dynamic Range: {fmt(profile.dynamic_range_lu, ' LU')}  (pre-master healthy: 8–14 LU)
- Short-term LUFS range: {fmt(profile.short_term_lufs_min)} → {fmt(profile.short_term_lufs_max)} LUFS
- Sample-peak (legacy reference): {fmt(profile.peak_dbfs, ' dBFS')}

**Frequency Energy Distribution:**
- Low End (20–250 Hz): {fmt(profile.low_energy_pct, '%')}
- Midrange (250 Hz–4 kHz): {fmt(profile.mid_energy_pct, '%')}
- High End (4 kHz–20 kHz): {fmt(profile.high_energy_pct, '%')}
- Bass Heaviness Score (0–10): {fmt(profile.bass_heaviness)}

**Stereo Field & Phase:**
- Width Index (0=mono, 1=full): {fmt(profile.stereo_width)}  ({width_label})
- Phase Correlation (L/R): {fmt(profile.phase_correlation)}  {pc_label}

Give me the full TRAX Doctor Mixdown Report."""


def _build_master_user_message(profile: AudioProfile) -> str:
    dur_m = int(profile.duration_seconds // 60)
    dur_s = int(profile.duration_seconds % 60)

    def fmt(v: float, unit: str = "") -> str:
        return f"{v}{unit}" if not math.isnan(v) else "N/A"

    width_label = (
        "Very Narrow" if profile.stereo_width < 0.10 else
        "Narrow"      if profile.stereo_width < 0.20 else
        "Moderate"    if profile.stereo_width < 0.35 else
        "Wide"        if profile.stereo_width < 0.50 else
        "Very Wide / Phase Risk"
    ) if not math.isnan(profile.stereo_width) else "N/A"

    tp = profile.true_peak_dbtp
    tp_flag = (
        " ⚠ INTER-SAMPLE CLIPPING — HARD BLOCKER" if not math.isnan(tp) and tp >= 0.0 else
        " ⚠ above safe ceiling"                    if not math.isnan(tp) and tp > -0.3 else
        " ✓ within safe ceiling"                   if not math.isnan(tp) and tp <= -0.3 else ""
    )

    pc_label = (
        "✓ mono-safe" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.5 else
        "⚠ check sub-bass mono" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.3 else
        "⚠ MONO COMPATIBILITY RISK" if not math.isnan(profile.phase_correlation) and profile.phase_correlation >= 0.0 else
        "⚠ PHASE CANCELLATION DETECTED" if not math.isnan(profile.phase_correlation) else ""
    )

    return f"""Please run a Master Check on this audio file:

**File Info:**
- Format: {profile.format.upper()}
- Duration: {dur_m}:{str(dur_s).zfill(2)}
- Sample Rate: {profile.sample_rate} Hz
- Channels: {"Stereo" if profile.channels >= 2 else "Mono"} ({profile.channels}ch)
- Bit Depth: {profile.bit_depth}-bit

**Loudness Measurements (industry-standard ITU-R BS.1770):**
- Integrated LUFS: {fmt(profile.integrated_lufs, ' LUFS')}  (target: −9 to −7 LUFS for competitive masters)
- True Peak: {fmt(profile.true_peak_dbtp, ' dBTP')}{tp_flag}  (ceiling: ≤ −1 dBTP for all platforms)
- Dynamic Range: {fmt(profile.dynamic_range_lu, ' LU')}  (target: 6–12 LU)
- Short-term LUFS range: {fmt(profile.short_term_lufs_min)} → {fmt(profile.short_term_lufs_max)} LUFS
- Sample peak (legacy reference): {fmt(profile.peak_dbfs, ' dBFS')}

**Frequency Energy Distribution:**
- Low End (20–250 Hz): {fmt(profile.low_energy_pct, '%')}  (target: 20–28%)
- Midrange (250 Hz–4 kHz): {fmt(profile.mid_energy_pct, '%')}  (target: 48–55%)
- High End (4 kHz–20 kHz): {fmt(profile.high_energy_pct, '%')}  (target: 22–30%)

**Stereo Field & Phase:**
- Width Index (0=mono, 1=full): {fmt(profile.stereo_width)}  (target: 0.15–0.35)
- Assessment: {width_label}
- Phase Correlation (L/R): {fmt(profile.phase_correlation)}  {pc_label}  (target: ≥ 0.5)

Give me the full TRAX Doctor Master Check."""


async def stream_project_analysis(data: ProjectData, scores: ProjectScore,
                                   detected_genre: str = "", subgenre: str = "",
                                   comparison=None, mix_report=None,
                                   mastering_report=None):
    """Async generator: yields text chunks from Claude streaming API.

    Accepts the same enrichment kwargs as the synchronous ``analyze_project``
    so streamed diagnoses are genre-aware (Phase 2A.2 ReferenceComparison)
    and reference the mix / mastering analyses when available (Phase 2B/2C).
    Without these, sync and stream produced subtly different diagnosis text
    — sync mentioned the genre fit %, stream didn't. Threading the kwargs
    restores parity.
    """
    user_message = _build_user_message(data, scores, detected_genre, subgenre,
                                          comparison=comparison,
                                          mix_report=mix_report,
                                          mastering_report=mastering_report)
    async with _async_client.messages.stream(
        model=_MODEL,
        max_tokens=8192,
        timeout=_TIMEOUT,
        system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_message}],
    ) as stream:
        async for chunk in stream.text_stream:
            yield chunk


async def stream_mixdown(profile: AudioProfile):
    """Async generator: yields mixdown analysis chunks from Claude."""
    async with _async_client.messages.stream(
        model=_MODEL,
        max_tokens=2048,
        timeout=_TIMEOUT,
        system=[{"type": "text", "text": MIXDOWN_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": _build_mixdown_user_message(profile)}],
    ) as stream:
        async for chunk in stream.text_stream:
            yield chunk


async def stream_master(profile: AudioProfile):
    """Async generator: yields master check chunks from Claude."""
    async with _async_client.messages.stream(
        model=_MODEL,
        max_tokens=2048,
        timeout=_TIMEOUT,
        system=[{"type": "text", "text": MASTER_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": _build_master_user_message(profile)}],
    ) as stream:
        async for chunk in stream.text_stream:
            yield chunk
