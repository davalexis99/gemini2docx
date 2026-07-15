"""Preprocess Gemini/AI Studio markdown to normalize quirks."""

from __future__ import annotations

import re


def preprocess_markdown(text: str) -> str:
    """Clean and normalize AI-generated markdown for parsing.

    Handles:
    - Google AI Studio g3mark_* HTML wrapper classes
    - Nested code fence issues common with Gemini
    - Bare LaTeX commands without $ delimiters
    - Inconsistent whitespace
    - LaTeX delimiter normalization
    """
    # Remove g3mark_* HTML wrapper divs (from AI Studio UI copy)
    text = re.sub(r'<div[^>]*class="g3mark[^"]*"[^>]*>', '', text)
    text = re.sub(r'</div>', '', text)

    # Normalize LaTeX display delimiters
    # \[ ... \] -> $$ ... $$
    text = re.sub(r'\\\[', '$$', text)
    text = re.sub(r'\\\]', '$$', text)

    # \( ... \) -> $ ... $
    text = re.sub(r'\\\(', '$', text)
    text = re.sub(r'\\\)', '$', text)

    # Fix common Gemini issue: 4+ backticks used as code fence
    text = re.sub(r'^````+', '```', text, flags=re.MULTILINE)

    # Wrap bare LaTeX commands that are outside $...$ or $$...$$ delimiters.
    # AI often outputs inline LaTeX like \eta_e or \text{ mm} without $ signs.
    text = _wrap_bare_latex(text)

    # Normalize display math delimiters so dollarmath_plugin produces
    # proper math_block tokens (requires $$ on its own line with blank
    # lines around it, and balanced delimiters).
    #
    # Step 1: ensure a blank line before $$ that starts a line
    text = re.sub(r'(?<=\S)\n(\$\$)', r'\n\n\1', text)
    #
    # Step 2: if an odd number of $$, the last one is unclosed — close it
    if text.count('$$') % 2 == 1:
        text = text.rstrip('\n') + '\n$$'

    # Remove leading/trailing blank lines
    text = text.strip()

    # Normalize multiple blank lines to max 2
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text


# Known LaTeX command prefix — matches any \word at the start of a command
_LATEX_CMD = re.compile(r'\\(?:[a-zA-Z]+|[^\s])')
# Bare LaTeX expression — \word{args} with optional sub/superscripts,
# operators, numbers, and extra trailing \command sequences
_BARE_LATEX_EXPR = re.compile(
    r'(?<!\$)'
    r'\\[a-zA-Z]+(?:\{[^}]*\})?'
    r'(?:[_^](?:\{[^}]*\}|[a-zA-Z0-9]))*'
    r'(?:\s*[=<>±]\s*'
    r'(?:-?\d+\.?\d*%?|\\[a-zA-Z]+(?:\{[^}]*\})?'
    r'(?:[_^](?:\{[^}]*\}|[a-zA-Z0-9]))*'
    r'))*'
    r'(?:\s+\\[a-zA-Z]+(?:\{[^}]*\})?'
    r'(?:[_^](?:\{[^}]*\}|[a-zA-Z0-9]))*)*',
    re.DOTALL,
)


def _wrap_bare_latex(text: str) -> str:
    """Wrap bare LaTeX commands outside delimiters in $...$."""
    # Protect code fences
    fence_re = re.compile(r'```.*?```', re.DOTALL)
    fences: dict[str, str] = {}
    def _save_fence(m: re.Match) -> str:
        key = f"\x00FENCE{len(fences)}\x00"
        fences[key] = m.group(0)
        return key
    text = fence_re.sub(_save_fence, text)

    # Protect existing $...$ and $$...$$ math
    math_re = re.compile(
        r'(?<!\$)(?:\$\$)[^$]*?(?:\$\$)(?!\$)'
        r'|'
        r'(?<!\$)\$[^$\n]*?\$(?!\$)'
    )
    maths: dict[str, str] = {}
    def _save_math(m: re.Match) -> str:
        key = f"\x00MATH{len(maths)}\x00"
        maths[key] = m.group(0)
        return key
    text = math_re.sub(_save_math, text)

    # In remaining unprotected text, find bare LaTeX and wrap in $...$
    text = _BARE_LATEX_EXPR.sub(r'$\g<0>$', text)

    # Restore math blocks
    for key, val in maths.items():
        text = text.replace(key, val)

    # Restore code fences
    for key, val in fences.items():
        text = text.replace(key, val)

    return text
