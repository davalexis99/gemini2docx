"""Build DOCX documents from parsed markdown tokens with native OMML math."""

from __future__ import annotations

import re
from io import BytesIO
from lxml import etree

from docx import Document
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsmap

from .math_convert import latex_to_omml, OMML_NS, W_NS
from .code_highlight import tokenize_code


def build_docx(tokens: list[dict]) -> bytes:
    """Build a DOCX file from a list of parsed tokens.

    Args:
        tokens: List of token dicts from the pipeline parser

    Returns:
        DOCX file as bytes
    """
    doc = Document()

    # Set default font
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)

    # Configure heading styles
    for i in range(1, 7):
        hstyle = doc.styles[f'Heading {i}']
        hstyle.font.name = 'Calibri'
        hstyle.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)

    _process_tokens(doc, tokens)

    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


def _process_tokens(doc: Document, tokens: list[dict]) -> None:
    """Process a flat list of tokens and add them to the document."""
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        ttype = tok.get("type", "")

        if ttype == "heading":
            _add_heading(doc, tok)
        elif ttype == "paragraph":
            _add_paragraph(doc, tok)
        elif ttype == "code_block":
            _add_code_block(doc, tok)
        elif ttype == "table":
            _add_table(doc, tok)
        elif ttype == "list":
            _add_list(doc, tok)
        elif ttype == "blockquote":
            _add_blockquote(doc, tok)
        elif ttype == "hr":
            _add_horizontal_rule(doc)
        elif ttype == "display_math":
            _add_display_math(doc, tok)
        elif ttype == "blank":
            pass  # Skip blank lines
        i += 1


def _add_heading(doc: Document, tok: dict) -> None:
    """Add a heading to the document."""
    level = min(tok.get("level", 1), 9)
    text = tok.get("text", "")
    p = doc.add_heading(level=level)
    _add_inline_content(p, text)


def _add_paragraph(doc: Document, tok: dict) -> None:
    """Add a paragraph with inline content to the document."""
    text = tok.get("text", "")
    if not text.strip():
        return
    p = doc.add_paragraph()
    _add_inline_content(p, text)


def _add_inline_content(paragraph, text: str) -> None:
    """Parse inline markdown and add formatted runs to a paragraph.

    Handles: **bold**, *italic*, `code`, $math$, ~~strikethrough~~
    """
    # Pattern to match inline elements
    # Order matters: bold before italic
    pattern = re.compile(
        r'(\*\*(.+?)\*\*)'          # Bold
        r'|(\*(.+?)\*)'              # Italic
        r'|(`(.+?)`) '               # Inline code (with trailing space to avoid greedy)
        r'|(`(.+?)`)'                # Inline code
        r'|(\$([^$]+)\$)'            # Inline math
        r'|(~(.*?)~)'                # Strikethrough (using single ~)
        r'|(~~(.*?)~~)',             # Strikethrough (using ~~)
        re.DOTALL
    )

    # Simpler approach: process character by character
    parts = _split_inline(text)

    for part in parts:
        ptype = part["type"]
        ptext = part["text"]
        is_bold = part.get("bold", False)
        is_italic = part.get("italic", False)

        if ptype == "bold":
            run = paragraph.add_run(ptext)
            run.bold = True
        elif ptype == "italic":
            run = paragraph.add_run(ptext)
            run.italic = True
        elif ptype == "code":
            run = paragraph.add_run(ptext)
            run.font.name = "Consolas"
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0xC7, 0x25, 0x4E)
            if is_bold:
                run.bold = True
            # Light gray background via shading
            shd = etree.SubElement(run._element.get_or_add_rPr(), qn('w:shd'))
            shd.set(qn('w:val'), 'clear')
            shd.set(qn('w:color'), 'auto')
            shd.set(qn('w:fill'), 'F5F5F5')
        elif ptype == "math":
            _insert_inline_math(paragraph, ptext, bold=is_bold, italic=is_italic)
        elif ptype == "strikethrough":
            run = paragraph.add_run(ptext)
            run.font.strike = True
        else:
            run = paragraph.add_run(ptext)
            if is_bold:
                run.bold = True
            if is_italic:
                run.italic = True


def _split_inline(text: str) -> list[dict]:
    """Split inline markdown text into typed parts."""
    parts = []
    i = 0

    while i < len(text):
        # Bold: **text**
        if text[i:i+2] == '**':
            end = text.find('**', i + 2)
            if end != -1:
                inner = text[i+2:end]
                inner_parts = _split_inline(inner)
                for ip in inner_parts:
                    ip["bold"] = True
                    parts.append(ip)
                i = end + 2
                continue

        # Italic: *text* (single *)
        if text[i] == '*' and (i + 1 < len(text) and text[i+1] != '*'):
            end = text.find('*', i + 1)
            if end != -1 and text[end-1:end+1] != '**':
                inner = text[i+1:end]
                inner_parts = _split_inline(inner)
                for ip in inner_parts:
                    ip["italic"] = True
                    parts.append(ip)
                i = end + 1
                continue

        # Inline code: `text`
        if text[i] == '`':
            end = text.find('`', i + 1)
            if end != -1:
                parts.append({"type": "code", "text": text[i+1:end]})
                i = end + 1
                continue

        # Display math: $$text$$
        if text[i:i+2] == '$$':
            end = text.find('$$', i + 2)
            if end != -1:
                parts.append({"type": "math", "text": text[i+2:end]})
                i = end + 2
                continue

        # Inline math: $text$
        if text[i] == '$':
            end = text.find('$', i + 1)
            if end != -1:
                parts.append({"type": "math", "text": text[i+1:end]})
                i = end + 1
                continue

        # Strikethrough: ~~text~~
        if text[i:i+2] == '~~':
            end = text.find('~~', i + 2)
            if end != -1:
                parts.append({"type": "strikethrough", "text": text[i+2:end]})
                i = end + 2
                continue

        # Plain text: consume until next special char
        j = i + 1
        while j < len(text) and text[j] not in ('*', '`', '$', '~'):
            j += 1
        parts.append({"type": "text", "text": text[i:j]})
        i = j

    return parts


def _insert_inline_math(paragraph, latex: str, bold: bool = False, italic: bool = False) -> None:
    """Insert an inline OMML math element into a paragraph."""
    omml = latex_to_omml(latex, display=False)
    if omml is not None:
        # Apply bold/italic to all math runs if needed
        if bold or italic:
            _apply_math_style(omml, bold=bold, italic=italic)
        # Insert the OMML element directly into the paragraph's XML
        paragraph._element.append(omml)
    else:
        # Fallback: insert as plain text with math font
        run = paragraph.add_run(f"${latex}$")
        run.font.name = "Cambria Math"
        run.font.italic = True
        if bold:
            run.bold = True


def _apply_math_style(omml: etree._Element, bold: bool = False, italic: bool = False) -> None:
    """Apply bold/italic styling to all math runs in an OMML element."""
    OMML_NS_LOCAL = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    for mr in omml.iter(f"{{{OMML_NS_LOCAL}}}r"):
        # Get or create math run properties
        mrPr = mr.find(f"{{{OMML_NS_LOCAL}}}rPr")
        if mrPr is None:
            mrPr = etree.Element(f"{{{OMML_NS_LOCAL}}}rPr")
            mr.insert(0, mrPr)
        # Set style: 'p' = plain, 'i' = italic, 'b' = bold, 'bi' = bold-italic
        sty = mrPr.find(f"{{{OMML_NS_LOCAL}}}sty")
        if sty is None:
            sty = etree.SubElement(mrPr, f"{{{OMML_NS_LOCAL}}}sty")
        current = sty.get(f"{{{OMML_NS_LOCAL}}}val", "p")
        if bold and italic:
            sty.set(f"{{{OMML_NS_LOCAL}}}val", "bi")
        elif bold:
            sty.set(f"{{{OMML_NS_LOCAL}}}val", "b")
        elif italic:
            if current == "p":
                sty.set(f"{{{OMML_NS_LOCAL}}}val", "i")


def _add_display_math(doc: Document, tok: dict) -> None:
    """Add a display math block to the document."""
    latex = tok.get("latex", "")
    omml = latex_to_omml(latex, display=True)
    if omml is not None:
        # Create a paragraph and insert the oMathPara
        p = doc.add_paragraph()
        p._element.append(omml)
    else:
        # Fallback: monospace text block
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(f"$$ {latex} $$")
        run.font.name = "Cambria Math"
        run.font.size = Pt(12)


def _add_code_block(doc: Document, tok: dict) -> None:
    """Add a syntax-highlighted code block to the document."""
    code = tok.get("code", "")
    language = tok.get("language", "")

    # Add language label if present
    if language:
        lang_p = doc.add_paragraph()
        lang_run = lang_p.add_run(f"  {language.upper()}  ")
        lang_run.font.name = "Consolas"
        lang_run.font.size = Pt(8)
        lang_run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        # Gray background for language label
        shd = etree.SubElement(lang_run._element.get_or_add_rPr(), qn('w:shd'))
        shd.set(qn('w:val'), 'clear')
        shd.set(qn('w:color'), 'auto')
        shd.set(qn('w:fill'), 'E8E8E8')

    # Tokenize code for syntax highlighting
    tokenized = tokenize_code(code, language) if language else [("text", None)]

    p = doc.add_paragraph()
    p.style = doc.styles['Normal']

    # Add monospace background shading to the paragraph
    pPr = p._element.get_or_add_pPr()
    shd = etree.SubElement(pPr, qn('w:shd'))
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), 'F6F8FA')

    # Add left border for code blocks
    pBdr = etree.SubElement(pPr, qn('w:pBdr'))
    left_bdr = etree.SubElement(pBdr, qn('w:left'))
    left_bdr.set(qn('w:val'), 'single')
    left_bdr.set(qn('w:sz'), '12')
    left_bdr.set(qn('w:space'), '4')
    left_bdr.set(qn('w:color'), 'CCCCCC')

    for text, color_hex in tokenized:
        run = p.add_run(text)
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        if color_hex:
            run.font.color.rgb = RGBColor(
                int(color_hex[0:2], 16),
                int(color_hex[2:4], 16),
                int(color_hex[4:6], 16)
            )


def _add_table(doc: Document, tok: dict) -> None:
    """Add a table to the document."""
    rows_data = tok.get("rows", [])
    if not rows_data:
        return

    num_cols = max(len(row) for row in rows_data)
    table = doc.add_table(rows=len(rows_data), cols=num_cols)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for i, row_data in enumerate(rows_data):
        row = table.rows[i]
        for j, cell_text in enumerate(row_data):
            if j < num_cols:
                cell = row.cells[j]
                cell.text = ""
                p = cell.paragraphs[0]
                _add_inline_content(p, cell_text)

    # Bold the first row (header)
    if rows_data:
        for cell in table.rows[0].cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
            # Gray background for header
            tc = cell._element
            tcPr = tc.get_or_add_tcPr()
            shd = etree.SubElement(tcPr, qn('w:shd'))
            shd.set(qn('w:val'), 'clear')
            shd.set(qn('w:color'), 'auto')
            shd.set(qn('w:fill'), 'F2F2F2')


def _add_list(doc: Document, tok: dict) -> None:
    """Add an ordered or unordered list to the document."""
    items = tok.get("items", [])
    ordered = tok.get("ordered", False)

    for idx, item_text in enumerate(items):
        if ordered:
            p = doc.add_paragraph(style='List Number')
        else:
            p = doc.add_paragraph(style='List Bullet')
        _add_inline_content(p, item_text)


def _add_blockquote(doc: Document, tok: dict) -> None:
    """Add a blockquote to the document."""
    text = tok.get("text", "")
    p = doc.add_paragraph()

    # Add left border and gray color for blockquote
    pPr = p._element.get_or_add_pPr()
    pBdr = etree.SubElement(pPr, qn('w:pBdr'))
    left_bdr = etree.SubElement(pBdr, qn('w:left'))
    left_bdr.set(qn('w:val'), 'single')
    left_bdr.set(qn('w:sz'), '18')
    left_bdr.set(qn('w:space'), '4')
    left_bdr.set(qn('w:color'), 'CCCCCC')

    # Indent
    ind = etree.SubElement(pPr, qn('w:ind'))
    ind.set(qn('w:left'), '720')  # 0.5 inch

    _add_inline_content(p, text)

    # Make text gray
    for run in p.runs:
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)


def _add_horizontal_rule(doc: Document) -> None:
    """Add a horizontal rule (paragraph with bottom border)."""
    p = doc.add_paragraph()
    pPr = p._element.get_or_add_pPr()
    pBdr = etree.SubElement(pPr, qn('w:pBdr'))
    bottom = etree.SubElement(pBdr, qn('w:bottom'))
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), 'CCCCCC')
