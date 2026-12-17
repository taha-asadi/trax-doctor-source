"""Pre-master checklist — Phase 2C.

A short list of "ready / warning / critical" line items the producer
can scan before sending their master out. Categories:

  levels     peak / LUFS / true-peak
  tonal      band balance vs genre curve
  dynamics   loudness range, transients
  stereo     mono-compat, phase
  technical  sample rate, bit depth, format
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from mastering.delivery_requirements    import DeliveryRequirements
from mastering.genre_master_targets     import get_genre_master_targets


@dataclass
class ChecklistItem:
    category:        str       # 'levels' | 'tonal' | 'dynamics' | 'stereo' | 'technical'
    status:          str       # 'ready' | 'warning' | 'critical'
    requirement:     str       # what's expected
    current_state:   str       # what the user has
    action_needed:   Optional[str] = None    # if not ready

    def to_dict(self) -> dict:
        return {
            "category":       self.category,
            "status":         self.status,
            "requirement":    self.requirement,
            "current_state":  self.current_state,
            "action_needed":  self.action_needed,
        }


_STATUS_ORDER = {"critical": 0, "warning": 1, "ready": 2}


def _levels_items(audio_specific: dict, genre: str) -> list[ChecklistItem]:
    items: list[ChecklistItem] = []
    targets = get_genre_master_targets(genre) or {}
    target_lufs = float(targets.get("target_lufs_integrated", -10.0))
    target_dbtp = float(targets.get("target_true_peak_dbtp", -1.0))

    lufs = float(audio_specific.get("lufs_integrated", -100.0))
    tp   = float(audio_specific.get("true_peak_dbtp", 0.0))

    # LUFS target
    delta = lufs - target_lufs
    if abs(delta) <= 1.5:
        status, action = "ready", None
    elif abs(delta) <= 4.0:
        status = "warning"
        action = f"Push or pull the master limiter by {-delta:+.1f} dB to hit {target_lufs:.0f} LUFS."
    else:
        status = "critical"
        action = (
            f"Master is {abs(delta):.1f} LU {'hotter' if delta > 0 else 'quieter'} "
            f"than the {genre.replace('_', ' ')} target. Adjust gain on the master."
        )
    items.append(ChecklistItem(
        category="levels", status=status,
        requirement=f"Integrated LUFS within ±1.5 LU of {target_lufs:.0f} LUFS (genre target)",
        current_state=f"{lufs:.1f} LUFS",
        action_needed=action,
    ))

    # True-peak ceiling
    if tp <= target_dbtp + 0.1:
        items.append(ChecklistItem(
            category="levels", status="ready",
            requirement=f"True peak ≤ {target_dbtp:.0f} dBTP",
            current_state=f"{tp:.1f} dBTP",
        ))
    else:
        items.append(ChecklistItem(
            category="levels", status="critical",
            requirement=f"True peak ≤ {target_dbtp:.0f} dBTP",
            current_state=f"{tp:.1f} dBTP",
            action_needed=(
                f"Enable true-peak limiting on the master and pull the ceiling "
                f"to {target_dbtp:.0f} dBTP. Inter-sample peaks above -1 dBTP "
                f"clip during streaming-format conversion."
            ),
        ))
    return items


def _tonal_items(mix_report: dict, tonal_balance: dict, genre: str) -> list[ChecklistItem]:
    items: list[ChecklistItem] = []
    fb = (mix_report.get("frequency_balance") or {})
    match = float(fb.get("target_curve_match", 0.0))
    if match >= 0.75:
        status, action = "ready", None
    elif match >= 0.5:
        status = "warning"
        action = "Adjust master EQ toward the genre band profile (see Mix Report → Frequency tab)."
    else:
        status = "critical"
        action = "Master tonal balance deviates materially from the genre band profile."
    items.append(ChecklistItem(
        category="tonal", status=status,
        requirement=f"Tonal balance within ±3 dB of {genre.replace('_', ' ')} band profile",
        current_state=f"target curve match {int(match * 100)}%",
        action_needed=action,
    ))

    # Translation friendliness
    is_friendly = bool(tonal_balance.get("is_translation_friendly", True))
    score = float(tonal_balance.get("estimated_translation_score", 1.0))
    if is_friendly:
        items.append(ChecklistItem(
            category="tonal", status="ready",
            requirement="Translates well across playback systems (within ±4 dB of pop master curve)",
            current_state=f"translation score {int(score * 100)}%",
        ))
    else:
        items.append(ChecklistItem(
            category="tonal", status="warning",
            requirement="Translates well across playback systems",
            current_state=f"translation score {int(score * 100)}%",
            action_needed="At least one band deviates >4 dB from pop reference curve — may sound different on club / phone / car.",
        ))
    return items


def _dynamics_items(audio_specific: dict, mix_report: dict, genre: str) -> list[ChecklistItem]:
    items: list[ChecklistItem] = []
    targets = get_genre_master_targets(genre) or {}
    target_lr = float(targets.get("target_dynamic_range_lu", 6.0))
    lr = float(audio_specific.get("loudness_range_lu", 0.0))

    delta = lr - target_lr
    if abs(delta) <= 2.0:
        status, action = "ready", None
    elif lr < 4.0:
        status = "critical"
        action = "Loudness range below 4 LU is over-compressed. Back off bus comp / limiter."
    elif lr > target_lr + 4.0:
        status = "warning"
        action = "Loudness range is high — track may feel quiet vs released references."
    else:
        status = "warning"
        action = "Loudness range outside genre band — adjust bus compression."
    items.append(ChecklistItem(
        category="dynamics", status=status,
        requirement=f"Loudness range within ±2 LU of {target_lr:.1f} LU (genre target)",
        current_state=f"{lr:.1f} LU",
        action_needed=action,
    ))

    dyn = (mix_report.get("dynamic_range") or {})
    is_over = bool(dyn.get("is_over_compressed"))
    if is_over:
        items.append(ChecklistItem(
            category="dynamics", status="critical",
            requirement="Not over-compressed (LR ≥ 5 LU)",
            current_state="Over-compressed",
            action_needed="Reduce master limiter / mix-bus compressor before delivery.",
        ))
    else:
        items.append(ChecklistItem(
            category="dynamics", status="ready",
            requirement="Not over-compressed",
            current_state="OK",
        ))
    return items


def _stereo_items(mix_report: dict) -> list[ChecklistItem]:
    items: list[ChecklistItem] = []
    sf = (mix_report.get("stereo_field") or {})
    corr = float(sf.get("phase_correlation", 1.0))
    bass_too_wide = bool(sf.get("is_bass_too_wide", False))

    if corr >= 0.3:
        items.append(ChecklistItem(
            category="stereo", status="ready",
            requirement="Phase correlation ≥ 0.3 (mono-compatible)",
            current_state=f"correlation {corr:.2f}",
        ))
    else:
        items.append(ChecklistItem(
            category="stereo", status="critical",
            requirement="Phase correlation ≥ 0.3",
            current_state=f"correlation {corr:.2f}",
            action_needed="Mono-sum the master and listen for cancellation. Check stereo widener / Haas delays for phase issues.",
        ))

    if not bass_too_wide:
        items.append(ChecklistItem(
            category="stereo", status="ready",
            requirement="Bass stays narrow / mono (≤ 0.30 width)",
            current_state="OK",
        ))
    else:
        items.append(ChecklistItem(
            category="stereo", status="warning",
            requirement="Bass stays narrow / mono",
            current_state="Bass wider than recommended",
            action_needed="Apply mono-maker below the genre's bass-mono threshold (typically 100-150 Hz).",
        ))
    return items


def _technical_items(delivery: DeliveryRequirements) -> list[ChecklistItem]:
    items: list[ChecklistItem] = []

    # Sample rate
    if delivery.sample_rate_ok:
        items.append(ChecklistItem(
            category="technical", status="ready",
            requirement="Sample rate ≥ 44.1 kHz",
            current_state=f"{delivery.sample_rate} Hz",
        ))
    else:
        items.append(ChecklistItem(
            category="technical", status="critical",
            requirement="Sample rate ≥ 44.1 kHz",
            current_state=f"{delivery.sample_rate} Hz",
            action_needed="Re-bounce at 44.1 kHz or 48 kHz.",
        ))

    # Bit depth — only flag when we know
    if delivery.bit_depth_ok is True:
        items.append(ChecklistItem(
            category="technical", status="ready",
            requirement="Bit depth ≥ 16-bit",
            current_state=f"{delivery.bit_depth}-bit",
        ))
    elif delivery.bit_depth_ok is False:
        items.append(ChecklistItem(
            category="technical", status="critical",
            requirement="Bit depth ≥ 16-bit",
            current_state=f"{delivery.bit_depth}-bit",
            action_needed="Re-bounce at 24-bit for mastering input / lossless platforms.",
        ))
    else:
        items.append(ChecklistItem(
            category="technical", status="warning",
            requirement="Bit depth ≥ 16-bit",
            current_state="Unknown (not detected from upload)",
            action_needed="Verify your bounce is at least 16-bit (24-bit preferred).",
        ))

    # File format
    if delivery.file_format_appropriate:
        items.append(ChecklistItem(
            category="technical", status="ready",
            requirement="Delivery format is .wav or .flac",
            current_state=f".{delivery.file_format}",
        ))
    else:
        items.append(ChecklistItem(
            category="technical", status="critical",
            requirement="Delivery format is .wav or .flac",
            current_state=f".{delivery.file_format}",
            action_needed="Don't deliver mp3 as a master. Re-bounce as .wav.",
        ))
    return items


# ── Public entry ──────────────────────────────────────────────────────────

def build_pre_master_checklist(audio_specific: dict,
                                  mix_report: dict,
                                  tonal_balance: dict,
                                  delivery: DeliveryRequirements,
                                  genre: str,
                                  ) -> list[ChecklistItem]:
    """Assemble the full pre-master checklist."""
    items: list[ChecklistItem] = []
    items.extend(_levels_items(audio_specific, genre))
    items.extend(_tonal_items(mix_report, tonal_balance, genre))
    items.extend(_dynamics_items(audio_specific, mix_report, genre))
    items.extend(_stereo_items(mix_report))
    items.extend(_technical_items(delivery))
    items.sort(key=lambda i: (_STATUS_ORDER.get(i.status, 9),
                                 i.category))
    return items


__all__ = ["ChecklistItem", "build_pre_master_checklist"]
