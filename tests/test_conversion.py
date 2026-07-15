from io import BytesIO
from zipfile import ZipFile
from lxml import etree

from converter import convert_markdown_to_docx

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _count_omath(docx_bytes: bytes) -> int:
    with ZipFile(BytesIO(docx_bytes)) as z:
        with z.open("word/document.xml") as f:
            tree = etree.parse(f)
    return len(tree.findall(f".//{{{OMML_NS}}}oMath"))


def _count_omath_para(docx_bytes: bytes) -> int:
    with ZipFile(BytesIO(docx_bytes)) as z:
        with z.open("word/document.xml") as f:
            tree = etree.parse(f)
    return len(tree.findall(f".//{{{OMML_NS}}}oMathPara"))


def _get_texts(docx_bytes: bytes) -> list[str]:
    with ZipFile(BytesIO(docx_bytes)) as z:
        with z.open("word/document.xml") as f:
            tree = etree.parse(f)
    return [t.text or "" for t in tree.findall(f".//{{{W_NS}}}t")]


def test_basic_paragraph():
    docx = convert_markdown_to_docx("Hello, world!")
    texts = _get_texts(docx)
    assert any("Hello" in t for t in texts)


def test_heading():
    docx = convert_markdown_to_docx("# Title\n\nBody text.")
    texts = _get_texts(docx)
    assert any("Title" in t for t in texts)
    assert any("Body text" in t for t in texts)


def test_display_equation_converts_to_omml():
    docx = convert_markdown_to_docx("$$\nE = mc^2\n$$")
    assert _count_omath(docx) >= 1


def test_unclosed_display_equation():
    docx = convert_markdown_to_docx("$$\nE = mc^2")
    assert _count_omath(docx) >= 1


def test_display_equation_no_blank_line_before():
    docx = convert_markdown_to_docx("text\n$$E = mc^2$$")
    assert _count_omath(docx) >= 1


def test_inline_equation():
    docx = convert_markdown_to_docx("Inline $a^2 + b^2$ equation.")
    assert _count_omath(docx) >= 1


def test_equation_with_frac():
    docx = convert_markdown_to_docx("$$p_b = \\frac{p_z}{\\epsilon^{n_2}}$$\n\n")
    assert _count_omath(docx) >= 1


def test_unclosed_equation_with_frac():
    docx = convert_markdown_to_docx("$$\np_b = \\frac{p_z}{\\epsilon^{n_2}}")
    assert _count_omath(docx) >= 1


def test_code_block():
    docx = convert_markdown_to_docx("```python\nprint(1)\n```")
    texts = _get_texts(docx)
    assert any("print" in t for t in texts) or any("1" in t for t in texts)


def test_bullet_list():
    docx = convert_markdown_to_docx("- item A\n- item B\n- item C")
    texts = _get_texts(docx)
    assert any("item A" in t for t in texts)
    assert any("item B" in t for t in texts)


def test_ordered_list():
    docx = convert_markdown_to_docx("1. first\n2. second\n3. third")
    texts = _get_texts(docx)
    assert any("first" in t for t in texts)
    assert any("second" in t for t in texts)


def test_table():
    md = "| A | B |\n|---|---|\n| 1 | 2 |"
    docx = convert_markdown_to_docx(md)
    texts = _get_texts(docx)
    assert any("A" in t for t in texts)
    assert any("1" in t for t in texts)


def test_blockquote():
    docx = convert_markdown_to_docx("> Quoted text.")
    texts = _get_texts(docx)
    assert any("Quoted" in t for t in texts)


def test_horizontal_rule():
    docx = convert_markdown_to_docx("Before\n\n---\n\nAfter")
    texts = _get_texts(docx)
    assert any("Before" in t for t in texts)
    assert any("After" in t for t in texts)


def test_bold_and_italic():
    docx = convert_markdown_to_docx("**bold** and *italic* text.")
    texts = _get_texts(docx)
    assert any("bold" in t for t in texts)
    assert any("italic" in t for t in texts)


def test_strikethrough():
    docx = convert_markdown_to_docx("~~struck~~ text.")
    texts = _get_texts(docx)
    assert any("struck" in t for t in texts)


def test_empty_markdown_returns_valid_docx():
    docx = convert_markdown_to_docx("")
    assert len(docx) > 0
    assert docx.startswith(b"PK")


def test_output_is_zip_with_document_xml():
    docx = convert_markdown_to_docx("Hello")
    with ZipFile(BytesIO(docx)) as z:
        assert "word/document.xml" in z.namelist()
