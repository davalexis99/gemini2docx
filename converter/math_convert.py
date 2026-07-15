"""LaTeX → MathML → OMML conversion for native Word equations."""

from __future__ import annotations

import re
from lxml import etree
import latex2mathml.converter

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATHML_NS = "http://www.w3.org/1998/Math/MathML"


def latex_to_omml(latex: str, display: bool = False) -> etree._Element | None:
    """Convert a LaTeX string to an OMML XML element.

    Args:
        latex: LaTeX math string (without delimiters)
        display: If True, wraps in oMathPara for block math

    Returns:
        OMML element or None if conversion fails
    """
    try:
        mathml = latex2mathml.converter.convert(latex)
        return mathml_to_omml(mathml, display=display)
    except Exception:
        return None


def mathml_to_omml(mathml: str, display: bool = False) -> etree._Element | None:
    """Convert MathML string to OMML XML element."""
    try:
        parser = etree.XMLParser(recover=True, remove_blank_text=True)
        root = etree.fromstring(mathml.encode("utf-8"), parser)
        omath = _el("m:oMath")
        _convert_node(omath, root)
        if display:
            para = _el("m:oMathPara")
            para.append(omath)
            return para
        return omath
    except Exception:
        return None


def _el(name: str) -> etree._Element:
    """Create a namespaced element."""
    prefix, local = name.split(":", 1)
    ns = {"m": OMML_NS, "w": W_NS}[prefix]
    return etree.Element(f"{{{ns}}}{local}")


def _qn(name: str) -> str:
    """Create a qualified name string."""
    prefix, local = name.split(":", 1)
    ns = {"m": OMML_NS, "w": W_NS}[prefix]
    return f"{{{ns}}}{local}"


def _ctrl_pr() -> etree._Element:
    """Create a control properties element with math fonts."""
    ctrl = _el("m:ctrlPr")
    rpr = _el("w:rPr")
    fonts = _el("w:rFonts")
    fonts.set(_qn("w:ascii"), "Cambria Math")
    fonts.set(_qn("w:hAnsi"), "Cambria Math")
    fonts.set(_qn("w:cs"), "Cambria Math")
    rpr.append(fonts)
    ctrl.append(rpr)
    return ctrl


def _ctrl_pr_container(tag: str) -> etree._Element:
    """Create a container with control properties."""
    node = _el(tag)
    node.append(_ctrl_pr())
    return node


def _math_run(text: str, style: str = "p") -> etree._Element:
    """Create an OMML text run with proper font properties."""
    node = _el("m:r")
    # Math run properties (style: italic/plain)
    rpr = _el("m:rPr")
    sty = _el("m:sty")
    sty.set(_qn("m:val"), style)
    rpr.append(sty)
    node.append(rpr)
    # Word run properties (font specification - critical for rendering)
    wrpr = _el("w:rPr")
    rfonts = _el("w:rFonts")
    rfonts.set(_qn("w:ascii"), "Times New Roman")
    rfonts.set(_qn("w:hAnsi"), "Times New Roman")
    rfonts.set(_qn("w:cs"), "Times New Roman")
    rfonts.set(_qn("w:eastAsia"), "Times New Roman")
    wrpr.append(rfonts)
    node.append(wrpr)
    # Text content
    text_el = _el("m:t")
    if text.startswith(" ") or text.endswith(" "):
        text_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    text_el.text = text
    node.append(text_el)
    return node


def _container(tag: str, source: etree._Element | None) -> etree._Element:
    """Create a container element with converted children."""
    node = _el(tag)
    if source is not None:
        _convert_node(node, source)
    return node


def _local(element: etree._Element) -> str:
    """Get the local name of an element."""
    return etree.QName(element).localname


def _text(element: etree._Element) -> str:
    """Get all text content of an element."""
    return "".join(element.itertext()).replace("\u00a0", " ")


def _convert_node(parent: etree._Element, element: etree._Element) -> None:
    """Recursively convert a MathML node to OMML and append to parent."""
    tag = _local(element)

    # Passthrough containers
    if tag in ("math", "mrow", "mstyle", "mpadded", "semantics"):
        for child in element:
            if _local(child) != "annotation":
                _convert_node(parent, child)
        return

    # Simple text tokens
    if tag in ("mi", "mn", "mo", "mtext"):
        style = "i" if tag == "mi" else "p"
        parent.append(_math_run(_text(element), style))
        return

    if tag == "mspace":
        parent.append(_math_run(" ", "p"))
        return

    # Fractions
    if tag == "mfrac" and len(element) >= 2:
        frac = _el("m:f")
        frac.append(_ctrl_pr_container("m:fPr"))
        frac.append(_container("m:num", element[0]))
        frac.append(_container("m:den", element[1]))
        parent.append(frac)
        return

    # Subscript
    if tag == "msub" and len(element) >= 2:
        node = _el("m:sSub")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sub", element[1]))
        parent.append(node)
        return

    # Superscript
    if tag == "msup" and len(element) >= 2:
        node = _el("m:sSup")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sup", element[1]))
        parent.append(node)
        return

    # Sub-superscript
    if tag == "msubsup" and len(element) >= 3:
        node = _el("m:sSubSup")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sub", element[1]))
        node.append(_container("m:sup", element[2]))
        parent.append(node)
        return

    # Square root (pass children, not the element itself, to avoid recursion)
    if tag == "msqrt":
        rad = _el("m:rad")
        rad_pr = _el("m:radPr")
        deg_hide = _el("m:degHide")
        deg_hide.set(_qn("m:val"), "1")
        rad_pr.append(deg_hide)
        rad_pr.append(_ctrl_pr())
        rad.append(rad_pr)
        rad.append(_el("m:deg"))
        rad.append(_container("m:e", element[0] if len(element) > 0 else None))
        parent.append(rad)
        return

    # N-th root
    if tag == "mroot" and len(element) >= 2:
        rad = _el("m:rad")
        rad.append(_ctrl_pr_container("m:radPr"))
        rad.append(_container("m:deg", element[1]))
        rad.append(_container("m:e", element[0]))
        parent.append(rad)
        return

    # Delimiters (fenced)
    if tag == "mfenced":
        open_ch = element.get("open", "(")
        close_ch = element.get("close", ")")
        d = _el("m:d")
        d_pr = _el("m:dPr")
        beg = _el("m:begChr")
        beg.set(_qn("m:val"), open_ch)
        end_el = _el("m:endChr")
        end_el.set(_qn("m:val"), close_ch)
        grow = _el("m:grow")
        grow.set(_qn("m:val"), "1")
        d_pr.append(beg)
        d_pr.append(end_el)
        d_pr.append(grow)
        d_pr.append(_ctrl_pr())
        d.append(d_pr)
        body = _el("m:e")
        for child in element:
            _convert_node(body, child)
        d.append(body)
        parent.append(d)
        return

    # Over/under (accent, bar, limits)
    if tag in ("munder", "mover", "munderover"):
        _convert_over_under(parent, element)
        return

    # Matrices
    if tag == "mtable":
        matrix = _el("m:m")
        matrix.append(_ctrl_pr_container("m:mPr"))
        for row in element:
            if _local(row) in ("mtr", "mlabeledtr"):
                mr = _el("m:mr")
                for cell in row:
                    if _local(cell) == "mtd":
                        mr.append(_container("m:e", cell))
                matrix.append(mr)
        parent.append(matrix)
        return

    # Enclose
    if tag == "menclose":
        body = _container("m:e", element)
        notation = element.get("notation", "")
        if "box" in notation or "roundedbox" in notation:
            box = _el("m:borderBox")
            box.append(_ctrl_pr_container("m:borderBoxPr"))
            box.append(body)
            parent.append(box)
        else:
            parent.append(body)
        return

    # Default: wrap in m:e
    container = _el("m:e")
    for child in element:
        _convert_node(container, child)
    if len(container) > 0:
        parent.append(container)
    else:
        text = _text(element)
        if text:
            parent.append(_math_run(text, "p"))


def _convert_over_under(parent: etree._Element, element: etree._Element) -> None:
    """Convert munder/mover/munderover to OMML."""
    tag = _local(element)
    base = element[0] if len(element) > 0 else None
    accent_text = ""
    if len(element) > 1:
        accent_text = _operator_text(element[1])

    # Big operators (sum, prod, int)
    if base is not None and _operator_text(base) in ("\u2211", "\u220f", "\u222b", "\u222c", "\u222d"):
        _convert_nary(parent, element)
        return

    # Bar (overline/underline)
    if tag == "mover" and accent_text in ("\u00af", "\u203e", "\u0305"):
        bar = _el("m:bar")
        bar_pr = _el("m:barPr")
        pos = _el("m:pos")
        pos.set(_qn("m:val"), "top")
        bar_pr.append(pos)
        bar_pr.append(_ctrl_pr())
        bar.append(bar_pr)
        bar.append(_container("m:e", base))
        parent.append(bar)
        return

    if tag == "munder" and accent_text in ("_", "\u203e", "\u0332"):
        bar = _el("m:bar")
        bar_pr = _el("m:barPr")
        pos = _el("m:pos")
        pos.set(_qn("m:val"), "bot")
        bar_pr.append(pos)
        bar_pr.append(_ctrl_pr())
        bar.append(bar_pr)
        bar.append(_container("m:e", base))
        parent.append(bar)
        return

    # Fallback: use sub/sup
    if tag == "munderover" and len(element) >= 3:
        node = _el("m:sSubSup")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sub", element[1]))
        node.append(_container("m:sup", element[2]))
        parent.append(node)
    elif tag == "munder" and len(element) >= 2:
        node = _el("m:sSub")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sub", element[1]))
        parent.append(node)
    elif tag == "mover" and len(element) >= 2:
        node = _el("m:sSup")
        node.append(_container("m:e", element[0]))
        node.append(_container("m:sup", element[1]))
        parent.append(node)
    elif base is not None:
        _convert_node(parent, base)


def _convert_nary(parent: etree._Element, element: etree._Element) -> None:
    """Convert big operator (sum/prod/int) with limits to OMML n-ary."""
    tag = _local(element)
    operator = _operator_text(element[0]) if len(element) > 0 else ""

    sub_source = None
    sup_source = None
    body_source = None

    if tag == "munderover" and len(element) >= 3:
        sub_source = element[1]
        sup_source = element[2]
        body_source = element[3] if len(element) > 3 else None
    elif tag == "munder" and len(element) >= 2:
        sub_source = element[1]
        body_source = element[2] if len(element) > 2 else None
    elif tag == "mover" and len(element) >= 2:
        sup_source = element[1]
        body_source = element[2] if len(element) > 2 else None

    node = _el("m:nary")
    nary_pr = _el("m:naryPr")
    chr_el = _el("m:chr")
    chr_el.set(_qn("m:val"), operator)
    lim = _el("m:limLoc")
    lim.set(_qn("m:val"), "undOvr")
    sub_hide = _el("m:subHide")
    sub_hide.set(_qn("m:val"), "0" if sub_source is not None else "1")
    sup_hide = _el("m:supHide")
    sup_hide.set(_qn("m:val"), "0" if sup_source is not None else "1")
    nary_pr.append(chr_el)
    nary_pr.append(lim)
    nary_pr.append(sub_hide)
    nary_pr.append(sup_hide)
    nary_pr.append(_ctrl_pr())
    node.append(nary_pr)

    sub_el = _el("m:sub")
    if sub_source is not None:
        _convert_node(sub_el, sub_source)
    node.append(sub_el)

    sup_el = _el("m:sup")
    if sup_source is not None:
        _convert_node(sup_el, sup_source)
    node.append(sup_el)

    e_el = _el("m:e")
    if body_source is not None:
        _convert_node(e_el, body_source)
    node.append(e_el)

    parent.append(node)


def _operator_text(element: etree._Element | None) -> str:
    """Get text content of an operator element."""
    if element is None:
        return ""
    tag = _local(element)
    if tag in ("mo", "mi", "mn", "mtext"):
        return _text(element).strip()
    if len(element) == 1:
        return _operator_text(element[0])
    return ""


def omml_to_xml_bytes(omml_element: etree._Element) -> bytes:
    """Serialize an OMML element to XML bytes."""
    return etree.tostring(omml_element, xml_declaration=True, encoding="UTF-8", standalone=True)
