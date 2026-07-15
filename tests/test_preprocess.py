from converter.preprocess import preprocess_markdown


def test_blank_line_before_dollars():
    result = preprocess_markdown("text\n$$a=b$$")
    assert "\n\n$$" in result


def test_closes_unclosed_display_math():
    result = preprocess_markdown("text\n\n$$a=b")
    assert result.count("$$") % 2 == 0
    assert result.rstrip().endswith("$$")


def test_preserves_closed_display_math():
    md = "# Hello\n\n$$E = mc^2$$\n\nA formula."
    result = preprocess_markdown(md)
    assert result.count("$$") % 2 == 0
    assert "$$E = mc^2$$" in result


def test_inline_math_untouched():
    md = "Inline $a^2 + b^2 = c^2$ math."
    result = preprocess_markdown(md)
    assert "$a^2 + b^2 = c^2$" in result


def test_mixed_inline_and_display():
    md = "Inline $x=1$ and display\n\n$$y=2$$\n\nMore."
    result = preprocess_markdown(md)
    assert result.count("$$") % 2 == 0
    assert "$$y=2$$" in result


def test_removes_g3mark_divs():
    md = '<div class="g3mark_123">text</div>'
    result = preprocess_markdown(md)
    assert "g3mark" not in result
    assert "text" in result


def test_converts_latex_bracket_delimiters():
    md = r"Display \[a=b\] and inline \(c=d\)."
    result = preprocess_markdown(md)
    assert "$$a=b$$" in result
    assert "$c=d$" in result


def test_normalizes_quad_backticks():
    md = "````python\nprint(1)\n````"
    result = preprocess_markdown(md)
    assert "```" in result
    assert "````" not in result


def test_normalizes_excessive_blank_lines():
    md = "a\n\n\n\n\nb"
    result = preprocess_markdown(md)
    assert "\n\n\n" not in result


def test_empty_string():
    assert preprocess_markdown("") == ""
    assert preprocess_markdown("   ") == ""
