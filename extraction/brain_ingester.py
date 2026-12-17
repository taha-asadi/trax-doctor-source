"""Brain doc ingester — Phase 2A.0 Step 3c.

Reads tasadi_brain_v02.docx via python-docx and produces a structured
brain.json suitable for runtime analyzer consumption.

Per the Step 3 brief: don't overthink v1. We produce a reasonable structured
representation now and iterate when wired into analyzer.py later.
"""

from __future__ import annotations

import json
import logging
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# Heading styles we recognize, in priority order. python-docx exposes style
# names as 'Heading 1' / 'Heading 2' / etc.
_HEADING_RE = re.compile(r"^Heading\s+(\d+)$", re.IGNORECASE)


@dataclass
class Subsection:
    title:      str
    level:      int
    principles: list[str] = field(default_factory=list)   # bullet items
    rules:      list[str] = field(default_factory=list)   # numbered items
    context:    str       = ""
    key_terms:  list[str] = field(default_factory=list)


@dataclass
class Section:
    title:       str
    level:       int
    subsections: list[Subsection] = field(default_factory=list)
    key_terms:   list[str]        = field(default_factory=list)


_BULLET_LEAD_CHARS = ("•", "-", "*", "·", "▪", "▫", "‣", "◦")


def _classify_paragraph(p) -> tuple[str, int]:
    """Return ('heading', N), ('bullet', 0), ('numbered', 0), ('paragraph', 0).

    Two-pass classification:
      1. Word style name (Heading 1 / List Bullet / List Number)
      2. Character lead — many docx authors type bullets manually as plain
         paragraphs that begin with •, -, *, ·, ▪, ▫. We detect those so
         we don't lose the principle/rule structure.
    """
    style_name = (p.style.name or "") if p.style else ""
    m = _HEADING_RE.match(style_name)
    if m:
        return "heading", int(m.group(1))

    # python-docx surfaces list paragraphs with style 'List Bullet' or
    # 'List Number'. Various Word templates use slight variants.
    s = style_name.lower()
    if "bullet" in s or "list bullet" in s:
        return "bullet", 0
    if "number" in s or "list number" in s:
        return "numbered", 0

    # Character-lead detection — strip leading whitespace and peek at the
    # first non-whitespace character. Must be followed by whitespace OR end
    # of string so we don't false-match e.g. "-3 semitones" mid-sentence.
    text = (p.text or "").lstrip()
    if text:
        first = text[0]
        if first in _BULLET_LEAD_CHARS and (len(text) == 1 or text[1].isspace()):
            return "bullet", 0
    return "paragraph", 0


def _extract_bold_terms(p) -> list[str]:
    """Return unique bolded runs from a paragraph (stripped)."""
    terms = []
    for run in p.runs:
        if run.bold and run.text.strip():
            t = run.text.strip()
            if t and t not in terms:
                terms.append(t)
    return terms


def ingest_brain(docx_path: Path, *, output_path: Optional[Path] = None) -> dict:
    """Parse docx and write structured brain.json.

    Returns the dict that was written (also useful for unit-testing).
    """
    docx_path = Path(docx_path)
    if not docx_path.exists():
        raise FileNotFoundError(docx_path)

    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError(
            "python-docx is required (pip install python-docx)"
        ) from exc

    doc = Document(str(docx_path))

    sections: list[Section] = []
    current_section:    Optional[Section]    = None
    current_subsection: Optional[Subsection] = None

    for p in doc.paragraphs:
        text = (p.text or "").strip()
        if not text:
            continue

        kind, level = _classify_paragraph(p)

        if kind == "heading" and level == 1:
            # Open a new top-level section
            current_section = Section(title=text, level=1)
            sections.append(current_section)
            current_subsection = None
            current_section.key_terms.extend(_extract_bold_terms(p))
            continue

        if kind == "heading" and level >= 2:
            if current_section is None:
                # Orphan heading before any H1; create a default container
                current_section = Section(title="(unscoped)", level=1)
                sections.append(current_section)
            current_subsection = Subsection(title=text, level=level)
            current_section.subsections.append(current_subsection)
            current_subsection.key_terms.extend(_extract_bold_terms(p))
            continue

        # Body paragraph — needs a subsection container. If no subsection yet,
        # synthesize one so we never lose text.
        if current_section is None:
            current_section = Section(title="(unscoped)", level=1)
            sections.append(current_section)
        if current_subsection is None:
            current_subsection = Subsection(title="(intro)", level=2)
            current_section.subsections.append(current_subsection)

        if kind == "bullet":
            current_subsection.principles.append(_strip_bullet_lead(text))
        elif kind == "numbered":
            current_subsection.rules.append(text)
        else:
            if current_subsection.context:
                current_subsection.context += "\n\n" + text
            else:
                current_subsection.context = text
            current_subsection.key_terms.extend(_extract_bold_terms(p))

    out = OrderedDict([
        ("version",        "v02"),
        ("ingested_at",    datetime.utcnow().isoformat(timespec="seconds") + "Z"),
        ("source_file",    docx_path.name),
        ("sections",       [_section_to_dict(s) for s in sections]),
    ])

    if output_path is None:
        output_path = Path(__file__).resolve().parent.parent / "knowledge_base" / "brain.json"
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    logger.info("Wrote brain.json (%d sections) to %s", len(sections), output_path)
    return out


def _section_to_dict(s: Section) -> dict:
    return {
        "title":       s.title,
        "level":       s.level,
        "key_terms":   _dedup(s.key_terms),
        "subsections": [_subsection_to_dict(ss) for ss in s.subsections],
    }


def _subsection_to_dict(ss: Subsection) -> dict:
    return {
        "title":       ss.title,
        "level":       ss.level,
        "principles":  ss.principles,
        "rules":       ss.rules,
        "context":     ss.context,
        "key_terms":   _dedup(ss.key_terms),
    }


def _strip_bullet_lead(text: str) -> str:
    """Remove a leading bullet character + whitespace if present. Leaves
    Word-styled bullets (which don't include the char in text) untouched."""
    t = text.lstrip()
    if t and t[0] in _BULLET_LEAD_CHARS and (len(t) == 1 or t[1].isspace()):
        return t[1:].lstrip()
    return text


def _dedup(items: list[str]) -> list[str]:
    seen = set()
    out: list[str] = []
    for x in items:
        if x not in seen:
            out.append(x)
            seen.add(x)
    return out
