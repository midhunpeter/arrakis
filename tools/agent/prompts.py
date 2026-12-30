"""Parse prompt files (docs/CODEX_PROMPTS*.md) into prompt specs.

A prompt section starts with a heading like `## P3. Title`, `### R1. Title` or `## A1 · Title`
(a letter, digits, optional lowercase suffix, then `.`, `·`, `:` or a dash). Its paste-able prompt is the LAST
column-0 fenced code block whose language tag is empty or `text`. Text before that block is the
"before this prompt" instructions (checklists the human must complete).

`parse_standing` extracts the "Standing instructions" section that every prompt refers back to.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEAD = re.compile(r"^#{2,3} ([A-Z]\d+[a-z]?)\s*(?:[.·:]|[-–—])\s*(.*?)\s*$")
_ANY_HEAD = re.compile(r"^#{1,3} ")
PROMPT_FENCE_LANGS = {"", "text", "txt", "prompt"}


@dataclass
class PromptSpec:
    id: str
    title: str
    needs_you: bool
    before: str
    text: str
    source: str = ""


def _last_prompt_block(lines: list[str]) -> tuple[int, int] | None:
    """Return (open_idx, close_idx) of the last column-0 fenced block that looks like a prompt."""
    blocks, open_idx, lang = [], None, ""
    for i, line in enumerate(lines):
        if line.startswith("```"):
            if open_idx is None:
                open_idx, lang = i, line[3:].strip().lower()
            else:
                if lang in PROMPT_FENCE_LANGS:
                    blocks.append((open_idx, i))
                open_idx = None
    return blocks[-1] if blocks else None


def parse_prompts(md: str, source: str = "") -> dict[str, PromptSpec]:
    lines = md.splitlines()
    heads = [(i, m) for i, ln in enumerate(lines) if (m := _HEAD.match(ln))]
    out: dict[str, PromptSpec] = {}
    for i, m in heads:
        end = next(
            (j for j in range(i + 1, len(lines)) if _ANY_HEAD.match(lines[j])),
            len(lines),
        )
        body = lines[i + 1 : end]
        blk = _last_prompt_block(body)
        if blk is None:
            continue
        o, c = blk
        title = m.group(2)
        out[m.group(1)] = PromptSpec(
            id=m.group(1),
            title=re.sub(r"\s*\*\*\[needs you\]\*\*", "", title, flags=re.I).strip(),
            needs_you="[needs you]" in title.lower(),
            before="\n".join(body[:o]).strip(),
            text="\n".join(body[o + 1 : c]).strip(),
            source=source,
        )
    return out


def parse_standing(md: str, heading: str = "Standing instructions") -> str:
    """Text of the first `## <heading>...` section (up to the next heading), or ''."""
    lines = md.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("## ") and ln[3:].strip().lower().startswith(heading.lower()):
            end = next(
                (j for j in range(i + 1, len(lines)) if _ANY_HEAD.match(lines[j])),
                len(lines),
            )
            return "\n".join(lines[i + 1 : end]).strip()
    return ""
