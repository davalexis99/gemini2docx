"""Pipeline: Markdown text → token stream → DOCX file."""

from __future__ import annotations

import re
from markdown_it import MarkdownIt
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin

from .preprocess import preprocess_markdown
from .docx_builder import build_docx


def convert_markdown_to_docx(markdown_text: str) -> bytes:
    """Convert Gemini/AI Studio markdown to a DOCX file.

    Args:
        markdown_text: Raw markdown from AI chatbot

    Returns:
        DOCX file as bytes
    """
    cleaned = preprocess_markdown(markdown_text)
    tokens = _parse_markdown(cleaned)
    return build_docx(tokens)


def _parse_markdown(text: str) -> list[dict]:
    """Parse markdown text into a flat token list.

    Returns:
        List of dicts with 'type' key and relevant data
    """
    md = MarkdownIt("commonmark", {"breaks": True})
    md.enable("table")
    md.enable("strikethrough")
    md.use(front_matter_plugin)
    md.use(dollarmath_plugin)

    tokens = md.parse(text)
    env = {}
    result = _walk_tokens(md, tokens, env)
    return result


def _walk_tokens(md: MarkdownIt, tokens: list, env: dict) -> list[dict]:
    """Walk parsed tokens and convert to our format."""
    result = []
    i = 0

    while i < len(tokens):
        tok = tokens[i]

        if tok.type == "heading_open":
            level = int(tok.tag[1])
            # Next token is inline content
            inline_tok = tokens[i + 1] if i + 1 < len(tokens) else None
            text = _extract_inline_text(inline_tok) if inline_tok else ""
            result.append({"type": "heading", "level": level, "text": text})
            i += 3  # skip heading_open, inline, heading_close
            continue

        if tok.type == "paragraph_open":
            inline_tok = tokens[i + 1] if i + 1 < len(tokens) else None
            text = _extract_inline_text(inline_tok) if inline_tok else ""
            result.append({"type": "paragraph", "text": text})
            i += 2  # skip paragraph_open, inline
            # skip paragraph_close if present
            if i < len(tokens) and tokens[i].type == "paragraph_close":
                i += 1
            continue

        if tok.type == "math_block":
            latex = tok.content.strip()
            result.append({"type": "display_math", "latex": latex})
            i += 1
            continue

        if tok.type == "fence":
            code = tok.content.rstrip("\n")
            language = tok.info.strip() if tok.info else ""
            result.append({"type": "code_block", "code": code, "language": language})
            i += 1
            continue

        if tok.type == "code_block":
            code = tok.content.rstrip("\n")
            result.append({"type": "code_block", "code": code, "language": ""})
            i += 1
            continue

        if tok.type == "table_open":
            table_tok = _parse_table(tokens, i)
            result.append(table_tok)
            # Skip past the table tokens
            while i < len(tokens) and tokens[i].type != "table_close":
                i += 1
            i += 1  # skip table_close
            continue

        if tok.type == "bullet_list_open":
            list_tok = _parse_list(tokens, i, ordered=False)
            result.append(list_tok)
            while i < len(tokens) and tokens[i].type != "bullet_list_close":
                i += 1
            i += 1
            continue

        if tok.type == "ordered_list_open":
            list_tok = _parse_list(tokens, i, ordered=True)
            result.append(list_tok)
            while i < len(tokens) and tokens[i].type != "ordered_list_close":
                i += 1
            i += 1
            continue

        if tok.type == "blockquote_open":
            bq_tok = _parse_blockquote(tokens, i)
            result.append(bq_tok)
            while i < len(tokens) and tokens[i].type != "blockquote_close":
                i += 1
            i += 1
            continue

        if tok.type == "hr":
            result.append({"type": "hr"})
            i += 1
            continue

        if tok.type == "inline":
            # Standalone inline (shouldn't usually happen, but handle it)
            text = _extract_inline_text(tok)
            if text.strip():
                result.append({"type": "paragraph", "text": text})
            i += 1
            continue

        i += 1

    return result


def _extract_inline_text(tok) -> str:
    """Extract text from an inline token, including dollarmath."""
    if tok is None:
        return ""

    # If it has children, process them
    children = tok.children if hasattr(tok, 'children') and tok.children else []
    if not children and tok.content:
        return tok.content

    parts = []
    for child in children:
        ttype = child.type if hasattr(child, 'type') else ""
        content = child.content if hasattr(child, 'content') else ""
        markup = child.markup if hasattr(child, 'markup') else ""

        if ttype == "softbreak":
            parts.append("\n")
        elif ttype == "hardbreak":
            parts.append("\n")
        elif ttype == "code_inline":
            parts.append(f"`{content}`")
        elif ttype in ("dollarmath", "math_inline"):
            # Preserve the original delimiter count
            delim = "$$" if len(markup) >= 2 else "$"
            parts.append(f"{delim}{content}{delim}")
        elif ttype == "text":
            parts.append(content)
        elif ttype == "strong_open":
            parts.append("**")
        elif ttype == "strong_close":
            parts.append("**")
        elif ttype == "em_open":
            parts.append("*")
        elif ttype == "em_close":
            parts.append("*")
        elif ttype == "s_open":
            parts.append("~~")
        elif ttype == "s_close":
            parts.append("~~")
        elif ttype == "link_open":
            href = child.attrs.get("href", "")
            parts.append("[")
        elif ttype == "link_close":
            parts.append("](url)")
        elif ttype == "image":
            src = child.attrs.get("src", "")
            alt = content
            parts.append(f"![{alt}]({src})")
        elif ttype == "softbreak":
            parts.append("\n")
        else:
            if content:
                parts.append(content)

    return "".join(parts)


def _parse_table(tokens: list, start: int) -> dict:
    """Parse table tokens starting at 'start'."""
    rows = []
    current_row = []
    is_header = True
    has_alignment = False

    i = start + 1  # skip table_open
    while i < len(tokens):
        tok = tokens[i]

        if tok.type == "table_close":
            break

        if tok.type == "thead_open":
            is_header = True
            i += 1
            continue

        if tok.type == "thead_close":
            is_header = False
            i += 1
            continue

        if tok.type == "tbody_open":
            i += 1
            continue

        if tok.type == "tbody_close":
            i += 1
            continue

        if tok.type == "tr_open":
            current_row = []
            i += 1
            continue

        if tok.type == "tr_close":
            if current_row:
                rows.append(current_row)
            i += 1
            continue

        if tok.type in ("th_open", "td_open"):
            # Next token is inline
            inline_tok = tokens[i + 1] if i + 1 < len(tokens) else None
            text = _extract_inline_text(inline_tok) if inline_tok else ""
            current_row.append(text)
            # Skip past th_close/td_close
            i += 2
            if i < len(tokens) and tokens[i].type in ("th_close", "td_close"):
                i += 1
            continue

        i += 1

    return {"type": "table", "rows": rows}


def _parse_list(tokens: list, start: int, ordered: bool) -> dict:
    """Parse list tokens."""
    items = []
    i = start + 1
    depth = 1

    while i < len(tokens):
        tok = tokens[i]

        if tok.type in ("bullet_list_open", "ordered_list_open"):
            depth += 1
            i += 1
            continue

        if tok.type in ("bullet_list_close", "ordered_list_close"):
            depth -= 1
            if depth <= 0:
                break
            i += 1
            continue

        if tok.type == "list_item_open":
            # Collect inline content from children
            item_parts = []
            j = i + 1
            while j < len(tokens) and tokens[j].type != "list_item_close":
                if tokens[j].type == "inline":
                    item_parts.append(_extract_inline_text(tokens[j]))
                j += 1
            items.append(" ".join(item_parts))
            i = j + 1
            continue

        i += 1

    return {"type": "list", "items": items, "ordered": ordered}


def _parse_blockquote(tokens: list, start: int) -> dict:
    """Parse blockquote tokens."""
    parts = []
    i = start + 1
    depth = 1

    while i < len(tokens):
        tok = tokens[i]

        if tok.type == "blockquote_open":
            depth += 1
            i += 1
            continue

        if tok.type == "blockquote_close":
            depth -= 1
            if depth <= 0:
                break
            i += 1
            continue

        if tok.type == "paragraph_open":
            inline_tok = tokens[i + 1] if i + 1 < len(tokens) else None
            if inline_tok and inline_tok.type == "inline":
                parts.append(_extract_inline_text(inline_tok))

        i += 1

    return {"type": "blockquote", "text": " ".join(parts)}
