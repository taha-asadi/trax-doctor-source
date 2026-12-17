import gzip
import math
import defusedxml.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field

_GZIP_DECOMPRESS_LIMIT = 500 * 1024 * 1024  # 500 MB

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

MAJOR_TEMPLATE      = [1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0, 1]
MINOR_TEMPLATE      = [1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0]
DORIAN_TEMPLATE     = [1, 0, 1, 1, 0, 1, 0, 1, 0, 1, 1, 0]
PHRYGIAN_TEMPLATE   = [1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0]
MIXOLYDIAN_TEMPLATE = [1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0]

KEY_TEMPLATES = {
    "Major": MAJOR_TEMPLATE,
    "Minor": MINOR_TEMPLATE,
    "Dorian": DORIAN_TEMPLATE,
    "Phrygian": PHRYGIAN_TEMPLATE,
    "Mixolydian": MIXOLYDIAN_TEMPLATE,
}

# Minor modes get a small scoring bias so the detector prefers them when scores are
# close — trance operates almost exclusively in minor tonality, and the pitch-class
# template test alone can't distinguish C Major from A Minor.
_MINOR_BIAS = 0.03
_MINOR_MODE_NAMES = {"Minor", "Dorian", "Phrygian"}

DRUM_KEYWORDS      = {"kick", "snare", "hat", "drum", "perc", "bd", "sd", "hh", "cymbal",
                      "clap", "crash", "ride", "tom", "hihat", "hi-hat", "rimshot", "shaker",
                      "boom", "thump", "punch", "beat"}
BASS_KEYWORDS      = {"bass", "sub", "low", "bottom", "bassline", "subbass", "808"}
LEAD_KEYWORDS      = {"lead", "synth", "arp", "arpeggio", "melody", "pluck", "stab",
                      "hook", "riff", "sequence", "seq", "melodic", "piano", "keys",
                      "main", "theme", "motif"}
PAD_KEYWORDS       = {"pad", "string", "chord", "atm", "atmosphere", "ambient", "wash",
                      "layer", "texture", "choir", "warm", "lush", "evolving", "swell"}
BREAKDOWN_KEYWORDS = {"break", "drop", "intro", "outro", "bridge", "fill", "riser",
                      "sweep", "buildup", "breakdown", "build", "lift", "fall", "tension", "release"}
FX_KEYWORDS        = {"fx", "effect", "sfx", "foley", "impact", "reverse", "white", "pink", "noise"}
VOX_KEYWORDS       = {"vox", "vocal", "voice", "speech", "spoken", "chant"}

# Chord shape templates: interval offsets from root (semitones)
CHORD_TEMPLATES: dict[str, list[int]] = {
    "maj":   [0, 4, 7],
    "min":   [0, 3, 7],
    "dim":   [0, 3, 6],
    "aug":   [0, 4, 8],
    "sus2":  [0, 2, 7],
    "sus4":  [0, 5, 7],
    "maj7":  [0, 4, 7, 11],
    "min7":  [0, 3, 7, 10],
    "dom7":  [0, 4, 7, 10],
    "dim7":  [0, 3, 6, 9],
    "min9":  [0, 3, 7, 10, 2],
    "maj9":  [0, 4, 7, 11, 2],
    "dom9":  [0, 4, 7, 10, 2],
    "min11": [0, 3, 7, 10, 2, 5],
}
_CHORD_SUFFIX: dict[str, str] = {
    "maj": "", "min": "m", "dim": "dim", "aug": "aug",
    "sus2": "sus2", "sus4": "sus4",
    "maj7": "maj7", "min7": "m7", "dom7": "7", "dim7": "dim7",
    "min9": "m9", "maj9": "maj9", "dom9": "9", "min11": "m11",
}

# Native Ableton effect device XML tags → display name
NATIVE_EFFECT_TAGS: dict[str, str] = {
    "Eq8":              "EQ Eight",
    "AutoFilter":       "Auto Filter",
    "FilterDelay":      "Filter Delay",
    "Compressor2":      "Compressor",
    "GlueCompressor":   "Glue Compressor",
    "MultibandDynamics":"Multiband Dynamics",
    "Limiter":          "Limiter",
    "Gate":             "Gate",
    "Reverb":           "Reverb",
    "Chorus2":          "Chorus",
    "Flanger":          "Flanger",
    "Phaser2":          "Phaser",
    "Redux2":           "Redux",
    "Saturator":        "Saturator",
    "Overdrive":        "Overdrive",
    "Erosion":          "Erosion",
    "Resonator":        "Resonator",
    "FrequencyShifter": "Frequency Shifter",
    "PitchHack":        "Pitch Hack",
    "Delay":            "Delay",
    "Echo":             "Echo",
    "Spectral":         "Spectral Resonator",
    "SpectralBlur":     "Spectral Blur",
    "SpectrumAnalyzer": "Spectrum",
    "Tuner":            "Tuner",
    "Utility":          "Utility",
    "VolumeModulation": "Volume Mod",
}

# Native Ableton instrument device XML tags → display name
NATIVE_INSTRUMENT_TAGS: dict[str, str] = {
    "OriginalSimpler":  "Simpler",
    "MultiSampler":     "Sampler",
    "InstrumentVector": "Wavetable",
    "OperatorInstrument": "Operator",
    "AnalogInstrument": "Analog",
    "CollideLive":      "Meld",
    "DrumGroupDevice":  "Drum Rack",
    "InstrumentGroupDevice": "Instrument Rack",
    "MidiEffectGroupDevice": "MIDI Rack",
    "AudioEffectGroupDevice": "Audio Effect Rack",
}

# Device type classification keywords (matched against lowercase device name)
_EQ_KEYWORDS   = {"eq", "equaliz", "filterpro", "pro-q", "nova", "tlseq", "pteq", "kirchhoff",
                   "slick", "paragraphic", "bandpass", "highpass", "lowpass", "auto filter"}
_CMP_KEYWORDS  = {"compressor", "compress", "pro-c", "glue", "ssl", "api", "opto", "vca",
                   "1176", "la-2", "fairchild", "dbx", "multiband", "dynamics", "punch",
                   "dc1a", "kotelnikov", "tdr", "fetpro", "presswerk"}
_LIM_KEYWORDS  = {"limiter", "limit", "l1", "l2", "l3", "maximiz", "true peak", "pro-l",
                   "elephant", "youlean", "loud max", "loudmax"}
_REV_KEYWORDS  = {"reverb", "verb", "convolution", "ir ", "altiverb", "lexicon", "valhalla",
                   "fabfilter pro-r", "pro-r", "tverb", "neoverb", "shimmer"}
_DLY_KEYWORDS  = {"delay", "echo", "filter delay", "pingpong", "ping pong", "h-delay",
                   "d16", "tal-dub", "eventide"}
_DST_KEYWORDS  = {"distort", "saturator", "overdrive", "waveshaper", "clipper", "crush",
                   "decimator", "bitcrush", "erosion", "redux", "decapitator", "radiator"}
_ANL_KEYWORDS  = {"spectrum", "analyzer", "analyser", "voxengo span", "span", "tuner",
                   "mloudness", "youlean", "dprofiler"}
_UTL_KEYWORDS  = {"utility", "gain", "trim", "balance", "mono", "width", "mid/side",
                   "mid-side", "stereo tool"}


@dataclass
class PatternAnalysis:
    pattern_bars: float          # length of the repeating unit in bars
    pattern_note_count: int      # notes in one repetition
    total_repetitions: float     # actual count of clips matching the base pattern
    pitch_classes: list[str]     # e.g. ['G', 'Bb', 'D', 'F']
    implied_chord: str           # e.g. 'Gm7'
    root_note: str               # e.g. 'G'
    in_key: bool                 # do all pitch classes fit the project key?
    notes_per_bar: float         # for monophonic: notes/bar; for polyphonic: chord events/bar
    avg_duration_beats: float    # average note length
    grid: str                    # '16th' | '8th' | 'quarter' | 'half' | 'irregular'
    syncopation_score: float     # 0.0 (on-beat) → 1.0 (fully syncopated)
    is_polyphonic: bool = False  # true when avg simultaneous notes per onset > 1.5
    voicing_size: float = 1.0    # avg notes per onset (e.g. 3.0 = triads)
    chord_events_per_bar: float = 0.0  # distinct onsets per bar — the meaningful density


@dataclass
class PluginInfo:
    name: str
    device_type: str   # eq | compressor | limiter | reverb | delay | distortion | analyzer | utility | instrument | other
    is_active: bool


@dataclass
class NoteEvent:
    """A single MIDI note in arrangement-absolute time.

    Added in Phase 2A.0 Step 3 to support pattern extractors that need per-note
    timing (melodic_contour, voice_leading, drum_roll density). The Phase 1
    pattern analyzer reads pooled pitches only; this preserves the rest.
    """
    pitch:           int     # 0–127
    start_beats:     float   # absolute arrangement position (clip_start + note_time)
    duration_beats:  float
    velocity:        int     # 0–127
    channel:         int     # 0-based MIDI channel (Ableton MIDI clips are typically 0)


@dataclass
class AutomationPoint:
    """One breakpoint on a parameter automation envelope.

    Negative `time_beats` values (Ableton uses -63072000 as a sentinel for the
    pre-arrangement default) are filtered out by the extractor before storage.
    """
    time_beats:  float
    param_name:  str    # best-effort resolved name (e.g. "Volume", "AutoFilter.Frequency"); "param_<id>" if unresolvable
    value:       float


@dataclass
class TrackInfo:
    name: str
    track_type: str   # midi | audio | return | group
    category: str     # drums | bass | lead | pad | fx | vocals | breakdown | other | return | group
    color_index: int
    clip_count: int
    is_muted: bool
    is_solo: bool
    note_pitches: list[int] = field(default_factory=list)
    plugins: list[PluginInfo] = field(default_factory=list)
    has_eq: bool = False
    has_compressor: bool = False
    has_limiter: bool = False
    plugin_names: list[str] = field(default_factory=list)
    pattern: PatternAnalysis | None = None
    clip_intervals: list[tuple[float, float]] = field(default_factory=list)
    # ── Phase 2A.0 Step 3 extensions ──────────────────────────────────────
    midi_notes:        list[NoteEvent]       = field(default_factory=list)
    automation:        list[AutomationPoint] = field(default_factory=list)
    chord_progression: list[tuple[float, str]] = field(default_factory=list)  # (clip_start_beats, implied_chord)


@dataclass
class ProjectData:
    bpm: float
    time_signature_numerator: int
    time_signature_denominator: int
    estimated_key: str
    estimated_scale: str
    tracks: list[TrackInfo]
    total_clips: int
    arrangement_length_bars: float
    ableton_version: str
    raw_note_pool: list[int] = field(default_factory=list)
    track_relationships: list[dict] = field(default_factory=list)
    harmonic_journey: dict = field(default_factory=dict)
    hook_assessments: dict = field(default_factory=dict)
    chord_map: dict = field(default_factory=dict)
    memorability_scores: dict = field(default_factory=dict)
    tension_map: dict = field(default_factory=dict)
    emotional_arc: dict = field(default_factory=dict)
    sync_potential: dict = field(default_factory=dict)


def _get_val(el, attr: str, default: str = "") -> str:
    return el.get(attr, default) if el is not None else default


def _device_active(device_el) -> bool:
    on_el = device_el.find(".//IsOn/Manual")
    if on_el is None:
        on_el = device_el.find("On/Manual")
    if on_el is not None:
        return _get_val(on_el, "Value", "true").lower() == "true"
    return True


def _classify_device(name_lower: str) -> str:
    if any(k in name_lower for k in _EQ_KEYWORDS):
        return "eq"
    if any(k in name_lower for k in _LIM_KEYWORDS):
        return "limiter"
    if any(k in name_lower for k in _CMP_KEYWORDS):
        return "compressor"
    if any(k in name_lower for k in _REV_KEYWORDS):
        return "reverb"
    if any(k in name_lower for k in _DLY_KEYWORDS):
        return "delay"
    if any(k in name_lower for k in _DST_KEYWORDS):
        return "distortion"
    if any(k in name_lower for k in _ANL_KEYWORDS):
        return "analyzer"
    if any(k in name_lower for k in _UTL_KEYWORDS):
        return "utility"
    return "other"


def extract_plugin_info(track_el) -> list[PluginInfo]:
    plugins: list[PluginInfo] = []

    # VST2 plugins
    for dev in track_el.findall(".//PluginDevice"):
        name_el = dev.find(".//PluginDesc/VstPluginInfo/PlugName")
        name = _get_val(name_el, "Value", "Unknown VST") if name_el is not None else "Unknown VST"
        active = _device_active(dev)
        plugins.append(PluginInfo(name=name, device_type=_classify_device(name.lower()), is_active=active))

    # VST3 plugins
    for dev in track_el.findall(".//Vst3PluginDevice"):
        name_el = dev.find(".//PluginDesc/Vst3PluginInfo/Name")
        name = _get_val(name_el, "Value", "Unknown VST3") if name_el is not None else "Unknown VST3"
        active = _device_active(dev)
        plugins.append(PluginInfo(name=name, device_type=_classify_device(name.lower()), is_active=active))

    # AU plugins
    for dev in track_el.findall(".//AuPluginDevice"):
        name_el = dev.find(".//PluginDesc/AuPluginInfo/Name")
        name = _get_val(name_el, "Value", "Unknown AU") if name_el is not None else "Unknown AU"
        active = _device_active(dev)
        plugins.append(PluginInfo(name=name, device_type=_classify_device(name.lower()), is_active=active))

    # Native effect devices
    for tag, display_name in NATIVE_EFFECT_TAGS.items():
        for dev in track_el.findall(f".//{tag}"):
            active = _device_active(dev)
            plugins.append(PluginInfo(name=display_name, device_type=_classify_device(display_name.lower()), is_active=active))

    # Native instrument devices
    for tag, display_name in NATIVE_INSTRUMENT_TAGS.items():
        for dev in track_el.findall(f".//{tag}"):
            active = _device_active(dev)
            plugins.append(PluginInfo(name=display_name, device_type="instrument", is_active=active))

    return plugins


def _get_clip_loop_length(clip_el) -> float:
    """Return the clip's internal loop length in beats (LoopEnd - LoopStart)."""
    loop_el = clip_el.find("Loop")
    if loop_el is not None:
        ls_el = loop_el.find("LoopStart")
        le_el = loop_el.find("LoopEnd")
        try:
            ls = float(ls_el.get("Value", 0)) if ls_el is not None else 0.0
            le = float(le_el.get("Value", 0)) if le_el is not None else 0.0
            if le > ls:
                return le - ls
        except (ValueError, TypeError):
            pass
    # Fallback: clip's CurrentEnd − CurrentStart (arrangement span)
    s_el = clip_el.find("CurrentStart")
    e_el = clip_el.find("CurrentEnd")
    try:
        s = float(s_el.get("Value", 0)) if s_el is not None else 0.0
        e = float(e_el.get("Value", 0)) if e_el is not None else 0.0
        return max(0.0, e - s)
    except (ValueError, TypeError):
        return 0.0


def _match_chord(pcs: set[int]) -> tuple[str, str]:
    """Return (root_name, chord_suffix) for the best-matching chord shape."""
    if not pcs:
        return "?", ""
    best_score = -1.0
    best_root, best_tmpl = 0, "min"
    for root_pc in range(12):
        shifted = {(pc - root_pc) % 12 for pc in pcs}
        for tmpl_name, tmpl in CHORD_TEMPLATES.items():
            tmpl_set = set(tmpl)
            inter = len(shifted & tmpl_set)
            union = len(shifted | tmpl_set)
            score = inter / union if union else 0.0
            if inter == len(tmpl_set):   # all template notes present → bonus
                score += 0.30
            if score > best_score:
                best_score, best_root, best_tmpl = score, root_pc, tmpl_name
    return PITCH_CLASSES[best_root], _CHORD_SUFFIX.get(best_tmpl, best_tmpl)


def _detect_grid(times: list[float]) -> str:
    """Classify rhythmic grid from note onset times (beats)."""
    if not times:
        return "unknown"
    n = len(times)

    def on_grid(step: float) -> int:
        return sum(1 for t in times
                   if min((t % step) / step, 1 - (t % step) / step) < 0.06)

    if on_grid(0.25) / n > 0.80:
        return "16th"
    if on_grid(0.5) / n > 0.80:
        return "8th"
    if on_grid(1.0) / n > 0.80:
        return "quarter"
    if on_grid(2.0) / n > 0.80:
        return "half"
    return "irregular"


def _syncopation_score(times: list[float]) -> float:
    """Fraction of notes NOT landing on a beat (quarter-note) position."""
    if not times:
        return 0.0
    on_beat = sum(1 for t in times if (t % 1.0) < 0.06 or (t % 1.0) > 0.94)
    return round(1.0 - on_beat / len(times), 2)


def _analyze_clip_pattern(
    pitches: list[int],
    durations: list[float],
    times: list[float],
    clip_beats: float,
    ts_num: int,
    actual_repetitions: int,
) -> PatternAnalysis | None:
    if not pitches:
        return None

    beats_per_bar = max(ts_num, 1)

    if clip_beats > 0:
        pattern_beats = clip_beats
    elif times:
        last_i = times.index(max(times))
        pattern_beats = max(times) + (durations[last_i] if last_i < len(durations) else 0.25)
    else:
        pattern_beats = beats_per_bar
    pattern_bars = max(0.25, round(pattern_beats / beats_per_bar, 2))

    # Polyphony detection: a chord stab clip has many notes sharing the same onset.
    # We bucket onsets to 1/96th of a beat to absorb micro-timing/humanisation jitter.
    n_total = len(pitches)
    if times:
        onset_buckets = {round(t * 96) for t in times}
        n_onsets = max(1, len(onset_buckets))
    else:
        n_onsets = max(1, n_total)
    voicing = n_total / n_onsets
    is_polyphonic = voicing > 1.5

    # Density: report chord events per bar for polyphonic patterns; raw notes per
    # bar for monophonic. The polyphonic n_total/bar (e.g. "384 n/bar") is the
    # number that confused producers in the v1 release.
    chord_events_per_bar = round(n_onsets / max(pattern_bars, 0.25), 1)
    if is_polyphonic:
        notes_per_bar_display = chord_events_per_bar
    else:
        notes_per_bar_display = round(n_total / max(pattern_bars, 0.25), 1)

    # Pitch class analysis — take top-6 most-used pitch classes to filter grace/error notes
    pc_counts = Counter(p % 12 for p in pitches)
    top_pcs = sorted(pc_counts.keys(), key=lambda pc: -pc_counts[pc])[:6]
    pc_names = [PITCH_CLASSES[pc] for pc in sorted(top_pcs)]

    root_name, chord_suffix = _match_chord(set(top_pcs))

    return PatternAnalysis(
        pattern_bars=pattern_bars,
        pattern_note_count=n_total,
        total_repetitions=float(actual_repetitions),
        pitch_classes=pc_names,
        implied_chord=f"{root_name}{chord_suffix}",
        root_note=root_name,
        in_key=False,  # resolved after project key detection
        notes_per_bar=notes_per_bar_display,
        avg_duration_beats=round(sum(durations) / len(durations), 3) if durations else 0.25,
        grid=_detect_grid(times) if times else "unknown",
        syncopation_score=_syncopation_score(times) if times else 0.0,
        is_polyphonic=is_polyphonic,
        voicing_size=round(voicing, 1),
        chord_events_per_bar=chord_events_per_bar,
    )


def _analyze_track_relationships(
    tracks: list["TrackInfo"],
    key_pc: int,
    project_key: str,
    project_scale: str,
) -> list[dict]:
    template = KEY_TEMPLATES.get(project_scale, MINOR_TEMPLATE)
    key_scale_pcs = {PITCH_CLASSES[(key_pc + i) % 12] for i, v in enumerate(template) if v}

    melodic = [
        t for t in tracks
        if t.pattern and len(t.pattern.pitch_classes) >= 2
        and t.category not in ("drums", "fx", "return", "group")
        and not t.is_muted
    ]

    results: list[dict] = []
    seen: set[frozenset] = set()

    for i, ta in enumerate(melodic):
        for tb in melodic[i + 1:]:
            pair = frozenset([ta.name, tb.name])
            if pair in seen:
                continue
            seen.add(pair)

            pca = set(ta.pattern.pitch_classes)
            pcb = set(tb.pattern.pitch_classes)
            union = pca | pcb
            if not union:
                continue
            shared = len(pca & pcb) / len(union)

            if shared >= 0.70:
                results.append({
                    "type": "harmonic_doubling",
                    "tracks": [ta.name, tb.name],
                    "shared_pct": int(shared * 100),
                    "detail": (
                        f"{ta.name} + {tb.name}: {int(shared*100)}% shared pitch classes "
                        f"({', '.join(sorted(pca & pcb))}) — harmonic doubling"
                    ),
                })
            else:
                # Lead vs supporting layer tension check
                lead, base = None, None
                if ta.category == "lead" and tb.category in ("bass", "pad"):
                    lead, base = ta, tb
                elif tb.category == "lead" and ta.category in ("bass", "pad"):
                    lead, base = tb, ta

                if lead and base:
                    extra = set(lead.pattern.pitch_classes) - set(base.pattern.pitch_classes)
                    if extra:
                        results.append({
                            "type": "tension",
                            "tracks": [lead.name, base.name],
                            "extra_notes": sorted(extra),
                            "detail": (
                                f"{lead.name} uses {', '.join(sorted(extra))} "
                                f"not in {base.name} ({base.pattern.implied_chord}) — harmonic tension"
                            ),
                        })
                    else:
                        results.append({
                            "type": "safe",
                            "tracks": [lead.name, base.name],
                            "detail": (
                                f"{lead.name} stays entirely within {base.name} "
                                f"({base.pattern.implied_chord}) — safe but no tension"
                            ),
                        })

    # Per-lead: notes outside the project key scale
    for t in melodic:
        if t.category == "lead" and key_pc >= 0:
            outside = set(t.pattern.pitch_classes) - key_scale_pcs
            if outside:
                results.append({
                    "type": "key_tension",
                    "tracks": [t.name],
                    "outside_notes": sorted(outside),
                    "detail": (
                        f"{t.name}: {', '.join(sorted(outside))} outside "
                        f"{project_key} {project_scale} — chromatic colour"
                    ),
                })

    return results[:16]


def _categorize_track(name: str, track_type: str,
                       note_pitches: list[int] | None = None,
                       note_durations: list[float] | None = None,
                       clip_count: int = 0) -> str:
    if track_type == "return":
        return "return"
    if track_type == "group":
        return "group"

    lower = name.lower()
    for kw in DRUM_KEYWORDS:
        if kw in lower:
            return "drums"
    for kw in VOX_KEYWORDS:
        if kw in lower:
            return "vocals"
    for kw in BASS_KEYWORDS:
        if kw in lower:
            return "bass"
    for kw in BREAKDOWN_KEYWORDS:
        if kw in lower:
            return "breakdown"
    for kw in FX_KEYWORDS:
        if kw in lower:
            return "fx"
    for kw in LEAD_KEYWORDS:
        if kw in lower:
            return "lead"
    for kw in PAD_KEYWORDS:
        if kw in lower:
            return "pad"

    # Layer 2: MIDI note analysis for creatively-named tracks
    if note_pitches:
        return _categorize_by_midi(note_pitches, note_durations or [], clip_count)
    return "other"


def _categorize_by_midi(pitches: list[int], durations: list[float], clip_count: int) -> str:
    if not pitches:
        return "other"

    sorted_p = sorted(pitches)
    n = len(sorted_p)
    median_note = sorted_p[n // 2]
    note_range = sorted_p[-1] - sorted_p[0]
    notes_per_clip = n / max(clip_count, 1)
    avg_dur = sum(durations) / len(durations) if durations else 1.0

    # Very low register → bass or drums
    if median_note < 36:  # below C2
        return "bass" if note_range < 12 else "drums"

    # Low-mid register
    if median_note < 48:  # below C3
        if avg_dur < 0.25:
            return "drums"
        return "bass"

    # Short notes regardless of pitch → drums/arp
    if avg_dur < 0.25:
        return "lead" if median_note >= 60 else "drums"

    # High register with wide interval spread → lead
    if median_note > 60 and note_range > 24:
        return "lead"

    # Mid register, sparse notes → pad or lead
    if 48 <= median_note <= 72 and notes_per_clip < 50:
        return "pad" if note_range < 24 else "lead"

    return "other"


def _detect_key(note_pool: list[int]) -> tuple[str, str]:
    if not note_pool:
        return "Unknown", "Unknown"

    counts = Counter(n % 12 for n in note_pool)
    total = sum(counts.values())
    best_score = -1.0
    best_root = 0
    best_scale = "Major"

    for scale_name, template in KEY_TEMPLATES.items():
        bias = _MINOR_BIAS if scale_name in _MINOR_MODE_NAMES else 0.0
        for root_pc in range(12):
            score = sum(counts.get((root_pc + i) % 12, 0) * template[i] for i in range(12))
            if (score / total + bias) > best_score:
                best_score = score / total + bias
                best_root = root_pc
                best_scale = scale_name

    # Post-hoc check: if we landed on Major, test the relative minor.
    # If the relative minor's root pitch class appears more often than the major
    # root, the track's tonal centre is almost certainly minor.
    if best_scale == "Major":
        rel_minor_root = (best_root - 3) % 12
        if counts.get(rel_minor_root, 0) > counts.get(best_root, 0):
            best_root = rel_minor_root
            best_scale = "Minor"

    return PITCH_CLASSES[best_root], best_scale


def _find_end_locator(liveset) -> float | None:
    """Return the beat position of an explicit 'End' locator if the producer set one."""
    for locator in liveset.findall(".//Locator"):
        name_el = locator.find("Name")
        if name_el is not None:
            name = name_el.get("Value", "").strip().lower()
            if name in ("end", "song end", "track end", "finish", "outro end"):
                time_el = locator.find("Time")
                if time_el is not None:
                    try:
                        return float(time_el.get("Value", 0))
                    except (ValueError, TypeError):
                        pass
    return None


def _extract_midi_notes(clip_el) -> tuple[list[int], list[float], list[float]]:
    """Return (pitches, durations_in_beats, onset_times_in_beats) from a MidiClip element."""
    pitches: list[int] = []
    durations: list[float] = []
    times: list[float] = []
    for key_track in clip_el.findall(".//KeyTrack"):
        mk_el = key_track.find("MidiKey")
        if mk_el is None:
            continue
        midi_key = int(mk_el.get("Value", 60))
        notes_el = key_track.find("Notes")
        if notes_el is None:
            continue
        for note_el in notes_el.findall("MidiNoteEvent"):
            pitches.append(midi_key)
            try:
                dur = float(note_el.get("Duration", 0.25))
            except (ValueError, TypeError):
                dur = 0.25
            try:
                t = float(note_el.get("Time", 0.0))
            except (ValueError, TypeError):
                t = 0.0
            durations.append(dur)
            times.append(t)
    return pitches, durations, times


def _extract_note_events(clip_el, clip_start_beats: float) -> list[NoteEvent]:
    """Like _extract_midi_notes, but returns fully-populated NoteEvent records
    in arrangement-absolute time. Used by Phase 2 pattern extractors.

    Reads velocity and (when present) channel attributes which the Phase 1
    pooled-pitch path discards. Defaults: velocity=100, channel=0 — both match
    Ableton's stored values when a clip never overrode them.
    """
    events: list[NoteEvent] = []
    for key_track in clip_el.findall(".//KeyTrack"):
        mk_el = key_track.find("MidiKey")
        if mk_el is None:
            continue
        try:
            midi_key = int(mk_el.get("Value", 60))
        except (ValueError, TypeError):
            continue
        notes_el = key_track.find("Notes")
        if notes_el is None:
            continue
        for note_el in notes_el.findall("MidiNoteEvent"):
            try:
                t = float(note_el.get("Time", 0.0))
            except (ValueError, TypeError):
                t = 0.0
            try:
                dur = float(note_el.get("Duration", 0.25))
            except (ValueError, TypeError):
                dur = 0.25
            try:
                vel = int(round(float(note_el.get("Velocity", 100))))
            except (ValueError, TypeError):
                vel = 100
            try:
                chan = int(note_el.get("Channel", 0))
            except (ValueError, TypeError):
                chan = 0
            events.append(NoteEvent(
                pitch=midi_key,
                start_beats=clip_start_beats + t,
                duration_beats=dur,
                velocity=max(0, min(127, vel)),
                channel=chan,
            ))
    return events


# ─────────────────────────────────────────────────────────────────────────────
# Automation extraction (Phase 2A.0 Step 3)
#
# Ableton .als files store automation in two places:
#   1. AutomationEnvelope under DeviceChain/AutomationEnvelopes/Envelopes —
#      track-level automation, time is arrangement-absolute (in beats).
#   2. ClipEnvelope under each MidiClip/AudioClip's Envelopes — clip-level
#      automation, time is clip-relative. We translate to arrangement-absolute
#      by adding the clip's CurrentStart.
#
# Both reference a parameter via EnvelopeTarget/PointeeId. The parameter side
# is anchored elsewhere in the device tree by an AutomationTarget element
# whose Id matches the PointeeId. By walking up from that anchor we recover
# the parameter's role (Volume, Pan, Send, Manual under <Frequency>, etc.).
#
# Resolution is best-effort. If we can't resolve, the param_name falls back
# to "param_<pointee_id>" — still useful for downstream pattern analysis that
# only needs to know *something* automated, not what specifically.
# ─────────────────────────────────────────────────────────────────────────────

# Filter out the Ableton sentinel for "default value before time 0".
_AUTOMATION_SENTINEL_TIME = -63072000.0

# Tag names that, when found as the direct parent of an AutomationTarget,
# uniquely identify the parameter. Ordered for readability — the lookup is by
# tag name so order doesn't matter functionally.
_KNOWN_PARAM_TAGS = {
    "Volume", "Pan", "Speaker", "SplitStereoPanL", "SplitStereoPanR",
    "Send", "On", "Frequency", "Resonance", "Gain", "Q", "Cutoff",
    "Drive", "Feedback", "Mix", "DryWet", "Time", "Rate", "Depth",
    "Attack", "Release", "Threshold", "Ratio", "Knee", "Tempo",
}


def _build_automation_target_index(liveset_el) -> dict[str, str]:
    """Map AutomationTarget Id → resolved parameter name string.

    The resolved name is best-effort: ideally `<DeviceTag>.<ParamTag>` so the
    extractor can tell `AutoFilter.Frequency` from `Eq8.Frequency`. Falls back
    to just `<ParamTag>` when the device context isn't unambiguous.
    """
    parent_map: dict = {c: p for p in liveset_el.iter() for c in p}

    out: dict[str, str] = {}
    for at_el in liveset_el.iter("AutomationTarget"):
        tid = at_el.get("Id")
        if not tid:
            continue

        # The parameter is identified by the AutomationTarget's parent tag.
        param_parent = parent_map.get(at_el)
        if param_parent is None:
            continue
        param_tag = param_parent.tag

        # Walk up looking for a device-tag ancestor (one of NATIVE_EFFECT_TAGS
        # or NATIVE_INSTRUMENT_TAGS) — gives us "AutoFilter.Frequency" instead
        # of just "Frequency".
        device_tag: str | None = None
        anc = parent_map.get(param_parent)
        while anc is not None:
            if anc.tag in NATIVE_EFFECT_TAGS or anc.tag in NATIVE_INSTRUMENT_TAGS:
                device_tag = anc.tag
                break
            if anc.tag == "DeviceChain":
                # We've walked past devices; if the parent was Mixer, that's the
                # canonical context for mixer-level parameters (Volume, Pan, Send).
                break
            anc = parent_map.get(anc)

        if device_tag:
            out[tid] = f"{device_tag}.{param_tag}"
        elif param_tag in _KNOWN_PARAM_TAGS:
            out[tid] = param_tag
        else:
            # Unknown context — still log the tag, helpful for debugging
            out[tid] = param_tag
    return out


def _extract_envelope_points(envelope_el, param_index: dict[str, str], time_offset: float) -> list[AutomationPoint]:
    """Extract (time, value) breakpoints from one ClipEnvelope/AutomationEnvelope.

    `time_offset` is added to each FloatEvent time so clip-level envelopes get
    converted to arrangement-absolute beats.
    """
    target_el = envelope_el.find("EnvelopeTarget/PointeeId")
    pid = target_el.get("Value") if target_el is not None else None
    param_name = param_index.get(pid, f"param_{pid}") if pid else "param_unknown"

    points: list[AutomationPoint] = []
    for ev in envelope_el.findall("Automation/Events/FloatEvent"):
        try:
            t = float(ev.get("Time", 0.0))
            v = float(ev.get("Value", 0.0))
        except (ValueError, TypeError):
            continue
        if t <= _AUTOMATION_SENTINEL_TIME:
            continue   # Ableton's "default value before arrangement starts" sentinel
        points.append(AutomationPoint(
            time_beats=time_offset + t,
            param_name=param_name,
            value=v,
        ))
    return points


def _extract_track_automation(track_el, param_index: dict[str, str]) -> list[AutomationPoint]:
    """All automation for one track — track-level + clip-level envelopes.

    Returns points in arrangement-absolute beats, sorted by time.
    """
    points: list[AutomationPoint] = []

    # Track-level envelopes (DeviceChain/AutomationEnvelopes/Envelopes)
    for env in track_el.findall(".//AutomationEnvelopes/Envelopes/AutomationEnvelope"):
        points.extend(_extract_envelope_points(env, param_index, time_offset=0.0))

    # Clip-level envelopes — clip-relative time, offset by clip's CurrentStart
    for clip_el in track_el.findall(".//MidiClip") + track_el.findall(".//AudioClip"):
        cs_el = clip_el.find("CurrentStart")
        try:
            clip_start = float(cs_el.get("Value", 0)) if cs_el is not None else 0.0
        except (ValueError, TypeError):
            clip_start = 0.0
        for env in clip_el.findall(".//Envelopes/Envelopes/ClipEnvelope"):
            points.extend(_extract_envelope_points(env, param_index, time_offset=clip_start))

    points.sort(key=lambda p: p.time_beats)
    return points


def _extract_chord_progression(track_el, ts_num: int) -> list[tuple[float, str]]:
    """Return time-ordered (clip_start_beats, implied_chord) for each MidiClip.

    Reuses the existing PatternAnalysis chord template matching from
    `_analyze_clip_pattern` but applied per-clip rather than only on the
    first clip. Skips clips with no notes.
    """
    progression: list[tuple[float, str]] = []
    for clip_el in track_el.findall(".//MidiClip"):
        cs_el = clip_el.find("CurrentStart")
        try:
            clip_start = float(cs_el.get("Value", 0)) if cs_el is not None else 0.0
        except (ValueError, TypeError):
            clip_start = 0.0
        pitches, durations, times = _extract_midi_notes(clip_el)
        if not pitches:
            continue
        clip_beats = _get_clip_loop_length(clip_el)
        pat = _analyze_clip_pattern(pitches, durations, times, clip_beats, ts_num, actual_repetitions=1)
        if pat is None:
            continue
        progression.append((clip_start, pat.implied_chord))
    progression.sort(key=lambda x: x[0])
    return progression


def _parse_clips(track_el) -> tuple[int, list[tuple[float, float]]]:
    """Return (clip_count, [(start_beats, end_beats), ...]) for a track."""
    intervals: list[tuple[float, float]] = []
    for clip_el in track_el.findall(".//MidiClip") + track_el.findall(".//AudioClip"):
        cs_el = clip_el.find("CurrentStart")
        ce_el = clip_el.find("CurrentEnd")
        try:
            start = float(cs_el.get("Value", 0)) if cs_el is not None else 0.0
            end   = float(ce_el.get("Value", 0)) if ce_el is not None else 0.0
            if end > start:
                intervals.append((start, end))
        except (ValueError, TypeError):
            pass
    return len(intervals), intervals


def _robust_arrangement_end(all_intervals: list[tuple[float, float]]) -> float:
    """Use the 90th-percentile clip end as the arrangement end.

    The previous IQR + 1.5×IQR cap was too generous — for sessions with
    many trailing stragglers (forgotten ambient pads, reverb tails, accidental
    clips past the bounce point), it kept the inflated maximum and inflated
    arrangement length by 30-50%. That bug then cascaded into wrong DJ-readiness
    duration checks, wrong outro detection, and a tension map padded with
    silent trailing segments.

    90th percentile keeps the real musical body and ignores the long tail.
    """
    if not all_intervals:
        return 0.0
    ends = sorted(e for _, e in all_intervals)
    n = len(ends)
    if n < 3:
        return ends[-1]
    # 90th percentile — last 10% of clip ends are treated as trailing stragglers.
    idx = max(0, min(n - 1, int(0.90 * n)))
    return ends[idx]


def _detect_sections(
    tracks: list["TrackInfo"], arrangement_bars: float, ts_num: int
) -> list[dict]:
    """Estimate structural sections (intro/build/drop/breakdown/outro) from clip density."""
    if arrangement_bars <= 0:
        return []

    seg_bars  = 4
    seg_beats = seg_bars * max(ts_num, 1)
    n_segs    = max(1, math.ceil(arrangement_bars / seg_bars))

    active_tracks = [t for t in tracks if not t.is_muted and t.track_type not in ("return", "group")]
    n_total = max(len(active_tracks), 1)

    density: list[dict] = []
    for s in range(n_segs):
        seg_start = s * seg_beats
        seg_end   = (s + 1) * seg_beats
        cats: Counter = Counter()
        count = 0
        for t in active_tracks:
            for cs, ce in t.clip_intervals:
                if cs < seg_end and ce > seg_start:
                    cats[t.category] += 1
                    count += 1
                    break
        density.append({
            "bar":      round(s * seg_bars, 1),
            "count":    count,
            "ratio":    count / n_total,
            "drums":    cats.get("drums", 0) > 0,
            "bass":     cats.get("bass",  0) > 0,
            "lead":     cats.get("lead",  0) > 0,
            "pad_bd":   cats.get("breakdown", 0) + cats.get("pad", 0) > 0,
        })

    def _label(d: dict) -> str:
        if d["ratio"] < 0.18:
            return "sparse"
        if d["drums"] and d["bass"] and d["lead"]:
            return "drop"
        if d["pad_bd"] and not d["drums"]:
            return "breakdown"
        if not d["drums"] and d["ratio"] >= 0.35:
            return "build"
        if d["ratio"] >= 0.55:
            return "drop"
        return "build"

    sections: list[dict] = []
    if not density:
        return sections

    cur_label = _label(density[0])
    cur_start = 0.0
    cur_peak  = density[0]["count"]

    for d in density[1:]:
        lbl = _label(d)
        if lbl != cur_label:
            sections.append({"label": cur_label, "start_bar": cur_start,
                             "end_bar": d["bar"], "length_bars": d["bar"] - cur_start,
                             "peak_active": cur_peak})
            cur_label, cur_start, cur_peak = lbl, d["bar"], d["count"]
        else:
            cur_peak = max(cur_peak, d["count"])

    sections.append({"label": cur_label, "start_bar": cur_start,
                     "end_bar": arrangement_bars,
                     "length_bars": arrangement_bars - cur_start,
                     "peak_active": cur_peak})

    if sections and sections[0]["label"] == "sparse":
        sections[0]["label"] = "intro"
    if sections and sections[-1]["label"] in ("sparse", "build"):
        sections[-1]["label"] = "outro"

    return sections


def _dominant_section_chords(
    tracks: list["TrackInfo"], sections: list[dict], ts_num: int
) -> list[dict]:
    """Per detected section (intro/build/drop/breakdown/outro), find the most-played
    implied chord across active melodic tracks. This is the closest thing we can
    surface to a real time-ordered chord progression without analysing each clip's
    note timeline against bar positions.
    """
    if not sections:
        return []

    beats_per_bar = max(ts_num, 1)
    melodic = [t for t in tracks
               if t.pattern and t.category in ("bass", "lead", "pad", "breakdown")
               and not t.is_muted]

    out: list[dict] = []
    for sec in sections:
        sec_start_beats = sec["start_bar"] * beats_per_bar
        sec_end_beats   = sec["end_bar"]   * beats_per_bar
        chord_votes: Counter = Counter()
        for t in melodic:
            for cs, ce in t.clip_intervals:
                if cs < sec_end_beats and ce > sec_start_beats:
                    chord_votes[t.pattern.implied_chord] += 1
                    break
        if chord_votes:
            top_chord, _ = chord_votes.most_common(1)[0]
        else:
            top_chord = None
        out.append({
            "label":     sec["label"],
            "start_bar": sec["start_bar"],
            "end_bar":   sec["end_bar"],
            "chord":     top_chord,
        })
    return out


def analyze_harmonic_journey(
    tracks: list["TrackInfo"], total_bars: float, sections: list[dict],
    ts_num: int = 4,
) -> dict:
    """Characterise harmonic variety across the arrangement."""
    melodic = [
        t for t in tracks
        if t.pattern and t.category not in ("drums", "fx", "return", "group")
        and not t.is_muted
    ]

    if not melodic:
        return {
            "unique_chords": 0, "chord_palette": [], "variety_score": 0.0,
            "key_stability": 1.0, "harmonic_tension_count": 0,
            "out_of_key_tracks": [], "chord_by_track": [],
            "section_chords": _dominant_section_chords(tracks, sections, ts_num),
        }

    chord_by_track = []
    seen_chords: list[str] = []
    in_key_count = 0
    out_of_key: list[str] = []

    priority = {"bass": 0, "pad": 1, "lead": 2, "breakdown": 3}
    for t in sorted(melodic, key=lambda x: priority.get(x.category, 4)):
        chord = t.pattern.implied_chord
        chord_by_track.append({"track": t.name, "chord": chord, "in_key": t.pattern.in_key})
        if chord not in seen_chords:
            seen_chords.append(chord)
        if t.pattern.in_key:
            in_key_count += 1
        else:
            out_of_key.append(t.name)

    unique_chords  = len(seen_chords)
    key_stability  = round(in_key_count / len(melodic), 2)
    variety_score  = round(min(1.0, unique_chords / max(len(melodic), 1)), 2)

    return {
        "unique_chords":           unique_chords,
        "chord_palette":           seen_chords[:8],
        "section_chords":          _dominant_section_chords(tracks, sections, ts_num),
        "variety_score":           variety_score,
        "key_stability":           key_stability,
        "harmonic_tension_count":  len(out_of_key),
        "out_of_key_tracks":       out_of_key[:5],
        "chord_by_track":          chord_by_track[:8],
    }


def _hook_dedup_key(p: "PatternAnalysis") -> tuple:
    """Group together obvious layer-duplicates of the same melody.

    Two leads with the same chord, similar density bucket, similar syncopation
    bucket, and the same pattern length are almost always the same hook on
    different timbral layers (Spire 1, Spire 2, sub layer, doubled saw, etc.).
    """
    npb_bucket = round(p.notes_per_bar / 2) * 2          # 2 n/bar bucket
    sync_bucket = round(p.syncopation_score * 5) / 5     # 0.2 sync bucket
    return (p.implied_chord, npb_bucket, sync_bucket, p.pattern_bars)


def assess_melodic_hooks(tracks: list["TrackInfo"], project_root_pc: int) -> dict:
    """Score hook strength for each lead/melody track, then deduplicate
    obvious layer-clones (same chord + density + sync + pattern length).
    A 6-layer chord stack is ONE hook on 6 layers, not 6 hooks.
    """
    lead_cats = {"lead", "breakdown"}
    # Skip polyphonic tracks for hook detection — chord stabs and pads are not
    # melodic hooks. The previous version awarded 84% scores to chord stacks.
    leads = [t for t in tracks
             if t.pattern and t.category in lead_cats and not t.is_muted
             and not t.pattern.is_polyphonic]

    if not leads:
        return {"hooks": [], "best_hook": None, "avg_hook_score": 0.0,
                "hook_count": 0, "layer_count": 0}

    scored = []
    for t in leads:
        p = t.pattern
        npb = p.notes_per_bar
        npb_s = 1.0 if 4 <= npb <= 8 else (max(0.2, npb / 4) if npb < 4 else max(0.3, 1.0 - (npb - 8) / 16))

        syn = p.syncopation_score
        syn_s = 1.0 if 0.3 <= syn <= 0.6 else (max(0.2, syn / 0.3) if syn < 0.3 else max(0.3, 1.0 - (syn - 0.6) / 0.4))

        rep_s  = min(1.0, p.total_repetitions / 10.0) if p.total_repetitions > 0 else 0.1
        plen   = p.pattern_bars
        plen_s = 1.0 if 2 <= plen <= 4 else (max(0.3, plen / 2) if plen < 2 else max(0.3, 1.0 - (plen - 4) / 8))
        key_b  = 0.15 if p.in_key else 0.0

        score = round(min(1.0, npb_s * 0.30 + syn_s * 0.25 + rep_s * 0.25 + plen_s * 0.20 + key_b), 3)

        strengths, weaknesses = [], []
        if npb_s >= 0.8: strengths.append("good density")
        elif npb_s < 0.5: weaknesses.append("too few notes" if npb < 4 else "too dense")
        if syn_s >= 0.8: strengths.append("good syncopation")
        elif syn_s < 0.5: weaknesses.append("too mechanical" if syn < 0.3 else "too chaotic")
        if rep_s >= 0.7: strengths.append("strong repetition")
        elif rep_s < 0.4: weaknesses.append("not repeated enough")
        if p.in_key: strengths.append("in key")

        scored.append({
            "track": t.name, "score": score, "score_pct": round(score * 100),
            "implied_chord": p.implied_chord, "notes_per_bar": p.notes_per_bar,
            "syncopation": p.syncopation_score, "repetitions": p.total_repetitions,
            "strengths": strengths, "weaknesses": weaknesses,
            "_dedup_key": _hook_dedup_key(p),
        })

    # Deduplicate: keep highest-scoring track per dedup-bucket, count layers.
    by_bucket: dict[tuple, list[dict]] = {}
    for h in scored:
        by_bucket.setdefault(h["_dedup_key"], []).append(h)

    hooks: list[dict] = []
    for bucket_hooks in by_bucket.values():
        bucket_hooks.sort(key=lambda h: -h["score"])
        primary = bucket_hooks[0]
        primary["layer_count"] = len(bucket_hooks)
        primary["layer_tracks"] = [h["track"] for h in bucket_hooks]
        primary.pop("_dedup_key", None)
        hooks.append(primary)

    hooks.sort(key=lambda h: -h["score"])
    avg  = round(sum(h["score"] for h in hooks) / len(hooks), 3)
    best = hooks[0]["track"] if hooks else None
    layer_total = sum(h["layer_count"] for h in hooks)

    return {
        "hooks": hooks,
        "best_hook": best,
        "avg_hook_score": avg,
        "hook_count": len(hooks),       # distinct hooks after dedup
        "layer_count": layer_total,     # total melodic layers across all hooks
    }


def build_chord_map(tracks: list["TrackInfo"], total_bars: float) -> dict:
    """Map unique implied chords to the tracks that play them."""
    melodic = [
        t for t in tracks
        if t.pattern and t.category not in ("drums", "fx", "return", "group")
        and not t.is_muted
    ]

    chord_to_tracks: dict[str, list[str]] = {}
    for t in melodic:
        c = t.pattern.implied_chord
        chord_to_tracks.setdefault(c, []).append(t.name)

    chords = sorted(
        [{"name": c, "tracks": trs} for c, trs in chord_to_tracks.items()],
        key=lambda x: -len(x["tracks"])
    )
    dominant = chords[0]["name"] if chords else "?"
    n = len(chords)
    complexity = "complex" if n >= 4 else "moderate" if n >= 2 else "simple"

    return {"chords": chords[:8], "unique_count": n, "dominant_chord": dominant, "complexity": complexity}


def score_memorability(tracks: list["TrackInfo"], hook_assessments: dict) -> dict:
    """Score overall track memorability 0–10."""
    hooks     = hook_assessments.get("hooks", [])
    best_hook = max((h["score"] for h in hooks), default=0.0)

    hook_pts  = round(best_hook * 4.0, 2)

    mel_cats  = {t.category for t in tracks if t.pattern and t.category in {"lead", "pad", "breakdown"}}
    var_pts   = min(3.0, float(len(mel_cats)))

    reps = [t.pattern.total_repetitions for t in tracks if t.pattern and not t.is_muted]
    avg_reps = sum(reps) / len(reps) if reps else 0
    rep_pts  = min(2.0, avg_reps / 8.0 * 2.0)

    chords   = {t.pattern.implied_chord for t in tracks if t.pattern and t.category not in ("drums", "fx")}
    chrd_pts = min(1.0, len(chords) * 0.25)

    total = round(hook_pts + var_pts + rep_pts + chrd_pts, 1)
    if total >= 8.0:   grade, color = "Memorable",   "#00e68a"
    elif total >= 6.0: grade, color = "Decent",      "#ffd04d"
    elif total >= 4.0: grade, color = "Needs Work",  "#ff9a3c"
    else:              grade, color = "Weak",         "#ff4d6d"

    return {
        "total": total, "max": 10.0, "grade": grade, "color": color,
        "components": {
            "hook_quality": hook_pts, "melodic_variety": var_pts,
            "repetition": rep_pts,   "chord_distinctiveness": chrd_pts,
        },
    }


def build_tension_map(
    tracks: list["TrackInfo"], total_bars: float, ts_num: int, project_root_pc: int
) -> dict:
    """Per-4-bar tension scores, smoothed with a 3-segment moving average."""
    seg_bars  = 4
    seg_beats = seg_bars * max(ts_num, 1)
    n_segs    = max(1, math.ceil(total_bars / seg_bars))

    active = [t for t in tracks if not t.is_muted and t.track_type not in ("return", "group")]
    n_total = max(len(active), 1)

    raw: list[dict] = []
    for s in range(n_segs):
        seg_start = s * seg_beats
        seg_end   = (s + 1) * seg_beats
        bar       = round(s * seg_bars, 1)

        here: list["TrackInfo"] = []
        for t in active:
            for cs, ce in t.clip_intervals:
                if cs < seg_end and ce > seg_start:
                    here.append(t)
                    break

        if not here:
            raw.append({"bar": bar, "tension": 0.0})
            continue

        cats   = {t.category for t in here}
        groove = "drums" in cats and "bass" in cats
        lead   = "lead" in cats or "melody" in cats

        tension = (len(here) / n_total) * 5.0
        if groove and lead:  tension += 2.5
        elif groove:         tension += 1.5
        if not groove and ("breakdown" in cats or "pad" in cats):
            tension *= 0.4

        for t in here:
            if t.pattern and t.category in ("lead", "melody") and not t.pattern.in_key:
                tension += 0.8
                break
        for t in here:
            if t.pattern and t.category == "lead" and t.pattern.notes_per_bar > 10:
                tension += 0.5
                break

        raw.append({"bar": bar, "tension": min(10.0, round(tension, 1))})

    # 3-segment moving-average smoothing
    n = len(raw)
    smoothed = []
    for i, seg in enumerate(raw):
        vals = [raw[j]["tension"] for j in range(max(0, i - 1), min(n, i + 2))]
        smoothed.append({"bar": seg["bar"], "tension": round(sum(vals) / len(vals), 1)})

    tensions = [s["tension"] for s in smoothed]
    avg = round(sum(tensions) / len(tensions), 1) if tensions else 0.0
    std = round(math.sqrt(sum((t - avg) ** 2 for t in tensions) / max(len(tensions) - 1, 1)), 2) if len(tensions) > 1 else 0.0
    peak_bar   = smoothed[tensions.index(max(tensions))]["bar"] if tensions else 0
    valley_bar = smoothed[tensions.index(min(tensions))]["bar"] if tensions else 0

    return {
        "segments":          smoothed,
        "avg_tension":       avg,
        "peak_tension_bar":  peak_bar,
        "valley_tension_bar": valley_bar,
        "dynamic_range":     std,
        "n_segments":        len(smoothed),
    }


def score_emotional_arc(
    tension_map: dict, harmonic_journey: dict, total_bars: float
) -> dict:
    """Score the emotional arc quality 0–10 based on tension shape and harmony."""
    segs = tension_map.get("segments", [])
    if not segs or total_bars <= 0:
        return {
            "score": 0.0, "grade": "Unknown", "color": "#888",
            "arc_type": "flat", "dynamic_range": 0.0,
            "peak_pct": 50, "valley_depth": 0.0, "badges": [],
        }

    tensions = [s["tension"] for s in segs]
    n        = len(tensions)
    avg      = sum(tensions) / n
    std      = tension_map.get("dynamic_range", 0.0)

    t1, t2 = n // 3, 2 * n // 3
    avg1 = sum(tensions[:t1])  / max(t1, 1)
    avg2 = sum(tensions[t1:t2]) / max(t2 - t1, 1)
    avg3 = sum(tensions[t2:])   / max(n - t2, 1)

    score  = 0.0
    badges: list[dict] = []

    # Dynamic range (0–3 pts)
    if std >= 3.0:
        score += 3.0; badges.append({"label": "High Drama",  "color": "#ff4d6d"})
    elif std >= 2.0:
        score += 2.2; badges.append({"label": "Good Range",  "color": "#ffd04d"})
    elif std >= 1.0:
        score += 1.2
    else:
        badges.append({"label": "Too Flat", "color": "#888888"})

    # Peak placement (0–2.5 pts)
    peak_idx = tensions.index(max(tensions))
    peak_rel = peak_idx / max(n - 1, 1)
    if 0.40 <= peak_rel <= 0.85:
        score += 2.5; badges.append({"label": "Peak Well-Placed", "color": "#00e68a"})
    elif 0.25 <= peak_rel <= 0.92:
        score += 1.5
    else:
        badges.append({"label": "Off-Peak", "color": "#ff9a3c"})

    # Valley depth (0–2.5 pts)
    valley_depth = max(tensions) - min(tensions)
    if valley_depth >= 5.0:
        score += 2.5; badges.append({"label": "Deep Valley", "color": "#00d4ff"})
    elif valley_depth >= 3.0:
        score += 1.5
    elif valley_depth >= 1.5:
        score += 0.8

    # Harmonic variety (0–2 pts)
    variety  = harmonic_journey.get("variety_score", 0.0)
    key_stab = harmonic_journey.get("key_stability", 1.0)
    score   += min(2.0, variety * 1.5 + key_stab * 0.5)
    if variety >= 0.6:
        badges.append({"label": "Rich Harmony", "color": "#7c6bff"})

    score = round(min(10.0, score), 1)

    if   std < 1.0:                       arc_type = "flat"
    elif avg1 < avg3 and avg2 > avg1:     arc_type = "building"
    elif avg2 < avg1 and avg2 < avg3:     arc_type = "valley"
    elif avg1 < avg2 and avg3 < avg2:     arc_type = "mountain"
    else:                                  arc_type = "complex"

    if   score >= 8.0: grade, color = "Excellent", "#00e68a"
    elif score >= 6.5: grade, color = "Strong",    "#00d4ff"
    elif score >= 5.0: grade, color = "Decent",    "#ffd04d"
    elif score >= 3.0: grade, color = "Weak",      "#ff9a3c"
    else:              grade, color = "Flat",       "#ff4d6d"

    return {
        "score":         score,
        "grade":         grade,
        "color":         color,
        "arc_type":      arc_type,
        "dynamic_range": std,
        "peak_pct":      round(peak_rel * 100),
        "valley_depth":  round(valley_depth, 1),
        "badges":        badges[:4],
    }


# Per-genre sync-use-case multipliers, derived from how supervisors actually
# license music: trailers prefer epic trance/orchestral hybrid; TV drama prefers
# emotional/cinematic; gaming prefers driving electronic; commercial prefers
# short catchy and lo-fi/mellow.
_GENRE_SYNC_WEIGHTS = {
    "Progressive Trance": {"trailer": 1.20, "tv_drama": 0.95, "gaming": 1.15, "commercial": 0.85},
    "Tech House":         {"trailer": 0.85, "tv_drama": 0.85, "gaming": 1.10, "commercial": 1.10},
    "Melodic Techno":     {"trailer": 1.05, "tv_drama": 1.10, "gaming": 1.10, "commercial": 0.85},
    "Deep House":         {"trailer": 0.85, "tv_drama": 1.10, "gaming": 0.95, "commercial": 1.20},
    "Big Room EDM":       {"trailer": 1.30, "tv_drama": 0.75, "gaming": 1.20, "commercial": 0.95},
    "Drum and Bass":      {"trailer": 1.15, "tv_drama": 0.80, "gaming": 1.30, "commercial": 0.85},
    "Techno":             {"trailer": 0.90, "tv_drama": 0.85, "gaming": 1.20, "commercial": 0.75},
    "Lo-Fi Hip Hop":      {"trailer": 0.65, "tv_drama": 1.20, "gaming": 0.85, "commercial": 1.30},
    "Future Bass":        {"trailer": 1.10, "tv_drama": 0.95, "gaming": 1.15, "commercial": 1.20},
    "Ambient":            {"trailer": 1.20, "tv_drama": 1.30, "gaming": 0.85, "commercial": 0.85},
}


def assess_sync_potential(
    bpm: float, arrangement_bars: float, genre_name: str,
    emotional_arc: dict, harmonic_journey: dict, hook_assessments: dict,
) -> dict:
    """Score sync-licensing potential 0–10 across four use cases."""
    arc_score    = emotional_arc.get("score", 0.0)
    dynamic_range = emotional_arc.get("dynamic_range", 0.0)
    valley_depth  = emotional_arc.get("valley_depth", 0.0)
    best_hook     = max((h["score"] for h in hook_assessments.get("hooks", [])), default=0.0)
    avg_hook      = hook_assessments.get("avg_hook_score", 0.0)
    key_stab      = harmonic_journey.get("key_stability", 1.0)
    variety       = harmonic_journey.get("variety_score", 0.0)

    beats_per_bar = 4
    dur_sec = (arrangement_bars * beats_per_bar) / (bpm / 60.0) if bpm > 0 and arrangement_bars > 0 else 0

    # Trailer: high drama, 45–150 s, big peaks
    t_score = 0.0
    if 45  <= dur_sec <= 150: t_score += 2.5
    elif dur_sec <= 220:      t_score += 1.0
    if dynamic_range >= 3.0:  t_score += 2.5
    elif dynamic_range >= 2.0: t_score += 1.5
    if valley_depth >= 5.0:   t_score += 2.0
    elif valley_depth >= 3.0: t_score += 1.0
    if bpm >= 130:            t_score += 1.0
    t_score += min(1.5, arc_score * 0.2)
    trailer = round(min(10.0, t_score), 1)

    # TV Drama: emotional hooks, moderate BPM, 2–6 min
    d_score = 0.0
    if 120 <= dur_sec <= 360: d_score += 2.0
    if best_hook >= 0.7:      d_score += 2.5
    elif best_hook >= 0.5:    d_score += 1.5
    if key_stab >= 0.8:       d_score += 1.5
    elif key_stab >= 0.6:     d_score += 0.8
    d_score += min(2.0, arc_score * 0.25)
    if 108 <= bpm <= 132:     d_score += 1.0
    tv_drama = round(min(10.0, d_score), 1)

    # Gaming: driving BPM, sustained energy, 3–8 min
    g_score = 0.0
    if 180 <= dur_sec <= 600:  g_score += 2.0
    elif 120 <= dur_sec <= 660: g_score += 1.0
    if 125 <= bpm <= 165:      g_score += 2.5
    elif 120 <= bpm <= 175:    g_score += 1.5
    if dynamic_range >= 1.5:   g_score += 1.5
    g_score += min(2.0, arc_score * 0.25)
    if variety >= 0.4:         g_score += 1.5
    elif variety >= 0.2:       g_score += 0.8
    gaming = round(min(10.0, g_score), 1)

    # Commercial: catchy, short, memorable hooks
    c_score = 0.0
    if 20  <= dur_sec <= 90:   c_score += 3.0
    elif 90 <= dur_sec <= 180: c_score += 2.0
    if best_hook >= 0.75:      c_score += 3.0
    elif best_hook >= 0.55:    c_score += 2.0
    elif best_hook >= 0.35:    c_score += 1.0
    if avg_hook >= 0.6:        c_score += 1.5
    if key_stab >= 0.9:        c_score += 1.5
    elif key_stab >= 0.7:      c_score += 0.8
    commercial = round(min(10.0, c_score), 1)

    # Apply genre-specific weights — supervisors think in genre, not abstract scores.
    weights = _GENRE_SYNC_WEIGHTS.get(genre_name, {
        "trailer": 1.0, "tv_drama": 1.0, "gaming": 1.0, "commercial": 1.0,
    })
    trailer    = round(min(10.0, trailer    * weights["trailer"]),    1)
    tv_drama   = round(min(10.0, tv_drama   * weights["tv_drama"]),   1)
    gaming     = round(min(10.0, gaming     * weights["gaming"]),     1)
    commercial = round(min(10.0, commercial * weights["commercial"]), 1)

    top = max({"Trailer": trailer, "TV Drama": tv_drama, "Gaming": gaming, "Commercial": commercial}.items(),
              key=lambda kv: kv[1])

    return {
        "trailer":    trailer,
        "tv_drama":   tv_drama,
        "gaming":     gaming,
        "commercial": commercial,
        "top_use_case": top[0],
        "top_score":    top[1],
        "genre_used":   genre_name or "Unknown",
    }


def parse_als(file_bytes: bytes) -> ProjectData:
    try:
        xml_bytes = gzip.decompress(file_bytes)
    except OSError:
        xml_bytes = file_bytes  # already raw XML

    if len(xml_bytes) > _GZIP_DECOMPRESS_LIMIT:
        raise ValueError(
            f"Decompressed .als file is {len(xml_bytes) // (1024*1024)} MB — "
            f"exceeds 500 MB safety limit."
        )

    ableton_el = ET.fromstring(xml_bytes)

    # In Live 12 the root element is <Ableton>; LiveSet is its only child.
    # In older versions the root IS <LiveSet>.
    if ableton_el.tag == "Ableton":
        liveset = ableton_el.find("LiveSet")
        version = ableton_el.get("Creator", ableton_el.get("MinorVersion", "Unknown"))
    else:
        liveset = ableton_el  # older format
        version = ableton_el.get("Creator", ableton_el.get("MinorVersion", "Unknown"))

    if liveset is None:
        raise ValueError("Could not find LiveSet element in .als file.")

    # ── BPM ──
    # Live 12: LiveSet/MainTrack/DeviceChain/Mixer/Tempo/Manual
    # Live 9-11: LiveSet/MasterTrack/DeviceChain/Mixer/Tempo/Manual
    bpm = 128.0
    for path in [
        "MainTrack/DeviceChain/Mixer/Tempo/Manual",
        "MasterTrack/DeviceChain/Mixer/Tempo/Manual",
    ]:
        el = liveset.find(path)
        if el is not None:
            try:
                bpm = float(el.get("Value", 128.0))
                break
            except (ValueError, TypeError):
                pass

    # ── Time Signature ──
    # Stored inside each track's MainSequencer; grab the first one found.
    ts_num, ts_den = 4, 4
    ts_rts = liveset.find(".//TimeSignature/TimeSignatures/RemoteableTimeSignature")
    if ts_rts is not None:
        try:
            ts_num = int(ts_rts.find("Numerator").get("Value", 4))
            ts_den = int(ts_rts.find("Denominator").get("Value", 4))
        except (AttributeError, ValueError, TypeError):
            pass

    # ── Tracks ──
    tracks_el = liveset.find("Tracks")
    if tracks_el is None:
        raise ValueError("No <Tracks> element found in LiveSet.")

    # Build the AutomationTarget → param_name index once per LiveSet. This walks
    # the full tree, so doing it per-track would be O(n²). Phase 2 extractors
    # are the only consumers; Phase 1 fields are populated identically without
    # this index, so passing an empty dict at this point would not change Phase 1
    # outputs — see regression test.
    param_index = _build_automation_target_index(liveset)

    track_infos: list[TrackInfo] = []
    all_note_pitches: list[int] = []
    total_clips = 0
    all_clip_intervals: list[tuple[float, float]] = []

    for tag, track_type in [
        ("MidiTrack", "midi"),
        ("AudioTrack", "audio"),
        ("ReturnTrack", "return"),
        ("GroupTrack", "group"),
    ]:
        for track_el in tracks_el.findall(tag):
            # Name
            name_el = track_el.find("Name/EffectiveName")
            name = name_el.get("Value", "Unnamed") if name_el is not None else "Unnamed"

            # Color (Live 12 uses <Color Value="N"/>, older used <ColorIndex Value="N"/>)
            color_el = track_el.find("Color") or track_el.find("ColorIndex")
            color = int(color_el.get("Value", 0)) if color_el is not None else 0

            # Mute: Live 12 stores this as DeviceChain/Mixer/On/Manual
            # Value="true" means the track IS on (not muted); "false" means muted.
            on_el = track_el.find(".//DeviceChain/Mixer/On/Manual")
            if on_el is not None:
                is_muted = on_el.get("Value", "true").lower() != "true"
            else:
                # Older format fallback
                mute_el = track_el.find("MuteState")
                is_muted = mute_el is not None and mute_el.get("Value", "false").lower() == "true"

            # Solo (rarely set, best-effort)
            solo_el = track_el.find("SoloState")
            is_solo = solo_el is not None and solo_el.get("Value", "false").lower() == "true"

            # MIDI notes (only meaningful for MIDI tracks).
            # We don't add to the project-wide note pool here — that happens AFTER
            # categorisation so we can exclude drum-categorised tracks (Drum Rack
            # triggers at C1/D1/F#1/A#1 contaminate Krumhansl key detection).
            midi_pitches: list[int] = []
            midi_durations: list[float] = []
            first_clip_data: tuple[list[int], list[float], list[float], float] | None = None
            if track_type == "midi":
                for clip_el in track_el.findall(".//MidiClip"):
                    pitches, durations, times = _extract_midi_notes(clip_el)
                    midi_pitches.extend(pitches)
                    midi_durations.extend(durations)
                    if first_clip_data is None and pitches:
                        first_clip_data = (pitches, durations, times, _get_clip_loop_length(clip_el))

            # Clips + arrangement length
            clip_count, intervals = _parse_clips(track_el)
            total_clips += clip_count
            all_clip_intervals.extend(intervals)
            max_end = max((e for _, e in intervals), default=0.0)

            plugins = extract_plugin_info(track_el)
            active_types = {p.device_type for p in plugins if p.is_active}

            # Pattern analysis on the base (first) clip.
            # MIDI tracks: use MIDI clip count as repetitions (matches actual playback).
            # Audio tracks fall through here only when first_clip_data is set, which
            # only happens for MIDI tracks.
            pattern: PatternAnalysis | None = None
            if first_clip_data is not None:
                fp, fd, ft, clip_beats = first_clip_data
                midi_clip_count = len(track_el.findall(".//MidiClip"))
                pattern = _analyze_clip_pattern(fp, fd, ft, clip_beats, ts_num, midi_clip_count)

            # ── Phase 2A.0 Step 3 extensions ──
            # Per-note timing in arrangement-absolute beats. Re-walks clips
            # (cheap) so the Phase 1 pooled-pitch path is left untouched.
            midi_note_events: list[NoteEvent] = []
            chord_progression: list[tuple[float, str]] = []
            if track_type == "midi":
                for clip_el in track_el.findall(".//MidiClip"):
                    cs_el = clip_el.find("CurrentStart")
                    try:
                        clip_start = float(cs_el.get("Value", 0)) if cs_el is not None else 0.0
                    except (ValueError, TypeError):
                        clip_start = 0.0
                    midi_note_events.extend(_extract_note_events(clip_el, clip_start))
                chord_progression = _extract_chord_progression(track_el, ts_num)

            track_automation = _extract_track_automation(track_el, param_index)

            track_infos.append(TrackInfo(
                name=name,
                track_type=track_type,
                category=_categorize_track(name, track_type, midi_pitches, midi_durations, clip_count),
                color_index=color,
                clip_count=clip_count,
                is_muted=is_muted,
                is_solo=is_solo,
                note_pitches=midi_pitches,
                plugins=plugins,
                has_eq="eq" in active_types,
                has_compressor="compressor" in active_types,
                has_limiter="limiter" in active_types,
                plugin_names=[p.name for p in plugins],
                pattern=pattern,
                clip_intervals=intervals,
                midi_notes=midi_note_events,
                automation=track_automation,
                chord_progression=chord_progression,
            ))

    # Build the project-wide note pool from melodic tracks only.
    # Drum-categorised tracks (Drum Racks especially) emit MIDI on C1/D1/F#1/A#1
    # which would skew the Krumhansl key-detection toward those pitch classes.
    _MELODIC_KEY_CATS = {"bass", "lead", "pad", "vocals", "breakdown", "other"}
    for t in track_infos:
        if t.category in _MELODIC_KEY_CATS:
            all_note_pitches.extend(t.note_pitches)

    estimated_key, estimated_scale = _detect_key(all_note_pitches)
    key_pc = PITCH_CLASSES.index(estimated_key) if estimated_key in PITCH_CLASSES else -1

    # Resolve in_key for each pattern now that the project key is known
    if key_pc >= 0:
        key_tmpl = KEY_TEMPLATES.get(estimated_scale, MINOR_TEMPLATE)
        key_scale_pcs = {PITCH_CLASSES[(key_pc + i) % 12] for i, v in enumerate(key_tmpl) if v}
        for t in track_infos:
            if t.pattern:
                track_pcs = set(t.pattern.pitch_classes)
                t.pattern.in_key = track_pcs.issubset(key_scale_pcs)

    # Cross-track musical relationship analysis
    track_rels = _analyze_track_relationships(track_infos, key_pc, estimated_key, estimated_scale)

    # Use IQR outlier removal so one long background pad / reverb tail can't inflate
    # the bar count. Prefer an explicit "End" locator when the producer set one.
    arrangement_max_end = _robust_arrangement_end(all_clip_intervals)
    end_locator = _find_end_locator(liveset)
    if end_locator and 0 < end_locator < arrangement_max_end:
        arrangement_max_end = end_locator

    # CurrentEnd is in quarter-note beats; divide by beats-per-bar to get bars.
    arrangement_bars = round(arrangement_max_end / ts_num, 1) if ts_num > 0 else 0.0

    # ── Musical Intelligence Analysis ──
    sections        = _detect_sections(track_infos, arrangement_bars, ts_num)
    harmonic_journey = analyze_harmonic_journey(track_infos, arrangement_bars, sections, ts_num)
    hook_assessments = assess_melodic_hooks(track_infos, key_pc)
    chord_map_data   = build_chord_map(track_infos, arrangement_bars)
    memorability     = score_memorability(track_infos, hook_assessments)
    tension_map_data = build_tension_map(track_infos, arrangement_bars, ts_num, key_pc)
    emotional_arc    = score_emotional_arc(tension_map_data, harmonic_journey, arrangement_bars)

    # Genre-aware sync scoring requires the genre. Deferred import avoids the
    # genre_detector → als_parser import cycle.
    detected_genre = ""
    try:
        from genre_detector import detect_genre as _detect_genre
        # Build a partial ProjectData proxy with just the fields the detector reads.
        _proxy = ProjectData(
            bpm=round(bpm, 2),
            time_signature_numerator=ts_num,
            time_signature_denominator=ts_den,
            estimated_key=estimated_key,
            estimated_scale=estimated_scale,
            tracks=track_infos,
            total_clips=total_clips,
            arrangement_length_bars=arrangement_bars,
            ableton_version=version,
        )
        detected_genre = _detect_genre(_proxy).detected
    except Exception:
        detected_genre = ""

    sync_potential   = assess_sync_potential(
        round(bpm, 2), arrangement_bars, detected_genre,
        emotional_arc, harmonic_journey, hook_assessments,
    )

    return ProjectData(
        bpm=round(bpm, 2),
        time_signature_numerator=ts_num,
        time_signature_denominator=ts_den,
        estimated_key=estimated_key,
        estimated_scale=estimated_scale,
        tracks=track_infos,
        total_clips=total_clips,
        arrangement_length_bars=arrangement_bars,
        ableton_version=version,
        raw_note_pool=all_note_pitches,
        track_relationships=track_rels,
        harmonic_journey=harmonic_journey,
        hook_assessments=hook_assessments,
        chord_map=chord_map_data,
        memorability_scores=memorability,
        tension_map=tension_map_data,
        emotional_arc=emotional_arc,
        sync_potential=sync_potential,
    )
