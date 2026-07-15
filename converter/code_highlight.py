"""Syntax highlighting for code blocks using Pygments."""

from __future__ import annotations

from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.token import Token

from docx.shared import RGBColor
from docx.enum.text import WD_COLOR_INDEX

# Map Pygments token types to Word-compatible colors
TOKEN_COLOR_MAP = {
    Token.Keyword: RGBColor(0x00, 0x00, 0xFF),       # Blue
    Token.Keyword.Namespace: RGBColor(0x00, 0x00, 0xFF),
    Token.Keyword.Type: RGBColor(0x00, 0x80, 0x80),   # Teal
    Token.Name.Function: RGBColor(0x00, 0x00, 0x00),  # Black
    Token.Name.Class: RGBColor(0x00, 0x00, 0x00),
    Token.Name.Builtin: RGBColor(0x80, 0x00, 0x80),   # Purple
    Token.Name.Decorator: RGBColor(0x80, 0x00, 0x80),
    Token.Name.Builtin.Pseudo: RGBColor(0x00, 0x80, 0x80),
    Token.Literal.Number: RGBColor(0x09, 0x86, 0x58),  # Green
    Token.Literal.Number.Integer: RGBColor(0x09, 0x86, 0x58),
    Token.Literal.Number.Float: RGBColor(0x09, 0x86, 0x58),
    Token.Literal.String: RGBColor(0xA3, 0x15, 0x15),  # Red
    Token.Literal.String.Single: RGBColor(0xA3, 0x15, 0x15),
    Token.Literal.String.Double: RGBColor(0xA3, 0x15, 0x15),
    Token.Literal.String.Backtick: RGBColor(0xA3, 0x15, 0x15),
    Token.Literal.String.Escape: RGBColor(0x00, 0x00, 0xFF),
    Token.Comment: RGBColor(0x00, 0x80, 0x00),         # Green
    Token.Comment.Single: RGBColor(0x00, 0x80, 0x00),
    Token.Comment.Multiline: RGBColor(0x00, 0x80, 0x00),
    Token.Operator: RGBColor(0x00, 0x00, 0x00),
    Token.Punctuation: RGBColor(0x00, 0x00, 0x00),
    Token.Generic.Heading: RGBColor(0x00, 0x00, 0xFF),
    Token.Generic.Subheading: RGBColor(0x00, 0x00, 0x80),
    Token.Generic.Emph: RGBColor(0x00, 0x00, 0x00),
    Token.Generic.Strong: RGBColor(0x00, 0x00, 0x00),
}

# Language alias mapping
LANG_ALIASES = {
    "py": "python",
    "js": "javascript",
    "ts": "typescript",
    "rb": "ruby",
    "cs": "csharp",
    "sh": "bash",
    "shell": "bash",
    "zsh": "bash",
    "yml": "yaml",
    "rs": "rust",
    "kt": "kotlin",
    "objc": "objectivec",
    "r": "r",
    "tex": "latex",
    "html": "html",
    "css": "css",
    "json": "json",
    "xml": "xml",
    "sql": "sql",
    "dockerfile": "docker",
    "docker": "docker",
}


def get_token_color(token_type) -> RGBColor | None:
    """Map a Pygments token type to a color, walking up the token hierarchy."""
    current = token_type
    while current is not None:
        if current in TOKEN_COLOR_MAP:
            return TOKEN_COLOR_MAP[current]
        current = current.parent if hasattr(current, 'parent') else None
    return None


def get_lexer(language: str | None):
    """Get a Pygments lexer for the given language."""
    if language:
        lang_lower = language.strip().lower()
        lang_lower = LANG_ALIASES.get(lang_lower, lang_lower)
        try:
            return get_lexer_by_name(lang_lower)
        except Exception:
            pass
    return TextLexer()


def tokenize_code(code: str, language: str | None = None) -> list[tuple[str, str | None]]:
    """Tokenize code and return (text, color_hex) pairs.

    Returns:
        List of (text, color_hex_or_None) tuples
    """
    lexer = get_lexer(language)
    tokens = list(lexer.get_tokens(code))

    result = []
    for token_type, value in tokens:
        if value:
            color = get_token_color(token_type)
            color_hex = f"{color[0]:02X}{color[1]:02X}{color[2]:02X}" if color else None
            result.append((value, color_hex))

    return result
