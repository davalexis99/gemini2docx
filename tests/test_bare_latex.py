from converter.preprocess import preprocess_markdown
from converter import convert_markdown_to_docx
from io import BytesIO
from zipfile import ZipFile
from lxml import etree

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _count_omath(docx_bytes: bytes) -> int:
    with ZipFile(BytesIO(docx_bytes)) as z:
        with z.open("word/document.xml") as f:
            tree = etree.parse(f)
    return len(tree.findall(f".//{{{OMML_NS}}}oMath"))


def _get_texts(docx_bytes: bytes) -> list[str]:
    with ZipFile(BytesIO(docx_bytes)) as z:
        with z.open("word/document.xml") as f:
            tree = etree.parse(f)
    return [t.text or "" for t in tree.findall(f".//{{{W_NS}}}t")]


def test_preprocess_wraps_bare_text_command():
    result = preprocess_markdown(r"85.0\text{ mm}")
    assert "$\\text{ mm}$" in result


def test_preprocess_wraps_bare_eta():
    result = preprocess_markdown(r"\eta_e = 33.1\%")
    assert result.count("$") >= 2
    assert "\\eta" in result


def test_preprocess_wraps_bare_cdot():
    result = preprocess_markdown(r"250.0\text{ N}\cdot\text{m}")
    assert result.count("$") >= 2


def test_preprocess_wraps_bare_varepsilon():
    result = preprocess_markdown(r"(\varepsilon = 14)")
    assert "$\\varepsilon" in result


def test_preprocess_preserves_existing_dollar_math():
    result = preprocess_markdown(r"Keep $x = 1$ as is.")
    assert "$x = 1$" in result


def test_conversion_bare_text_wraps_to_omml():
    docx = convert_markdown_to_docx(r"85.0\text{ mm}")
    assert _count_omath(docx) >= 1


def test_conversion_bare_eta():
    docx = convert_markdown_to_docx(r"\eta_e = 33.1\%")
    assert _count_omath(docx) >= 1


def test_conversion_bare_latex_in_paragraph():
    md = (
        "The engine operates with an efficiency of \\eta_e = 33.1\\%, "
        "a bore of 85.0\\text{ mm}, and torque of 250.0\\text{ N}\\cdot\\text{m}."
    )
    docx = convert_markdown_to_docx(md)
    assert _count_omath(docx) >= 1
    texts = _get_texts(docx)
    leaks = [t for t in texts if "\\text" in t or "\\eta" in t]
    assert len(leaks) == 0, f"Raw LaTeX leaked: {leaks}"


def test_conversion_bare_latex_full_document():
    md = """6.1 Conclusion

A complete thermodynamic design has been carried out.

The engine operates with a highly favorable effective
thermal efficiency of \\eta_e = 33.1\\%, indicating efficient utilization of
the fuel energy, which is largely attributed to the high compression ratio
of 14.

Utilizing a bore of 85.0\\text{ mm} and a stroke of
81.0\\text{ mm} resulted in a total displacement of 2.76\\text{ Liters}. At
the rated speed of 3800\\text{ rpm}, this geometry delivers 99.4\\text{ kW} of
power and 250.0\\text{ N}\\cdot\\text{m} of torque.

Due to the high compression ratio
(\\varepsilon = 14), the engine will operate at high risk of pre-ignition and
engine knock.

The peak combustion pressure of
12.17\\text{ MPa} exceeds standard naturally aspirated engine limits."""
    docx = convert_markdown_to_docx(md)
    assert _count_omath(docx) >= 1
    texts = _get_texts(docx)
    leaks = [t for t in texts if "\\text" in t or "\\eta" in t or "\\cdot" in t or "\\varepsilon" in t]
    assert len(leaks) == 0, f"Raw LaTeX leaked in full doc: {leaks}"
