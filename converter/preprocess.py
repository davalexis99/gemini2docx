"""Preprocess Gemini/AI Studio markdown to normalize quirks."""

from __future__ import annotations

import re


def preprocess_markdown(text: str) -> str:
    """Clean and normalize AI-generated markdown for parsing.

    Handles:
    - Google AI Studio g3mark_* HTML wrapper classes
    - Nested code fence issues common with Gemini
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
    # Normalize to standard triple backticks
    text = re.sub(r'^````+', '```', text, flags=re.MULTILINE)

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
