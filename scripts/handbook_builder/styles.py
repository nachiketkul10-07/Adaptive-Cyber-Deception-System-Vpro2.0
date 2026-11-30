"""
ADCS Master Project Handbook - Document Styling & Formatting Engine
Implements professional academic/engineering styling in full accordance with ADCS visual identity:
- Navy / Midnight: #0A192F
- Slate Card: #112240
- Cyan Highlight: #00B4D8
- Teal Accent: #00C9A7
- Amber Warning: #D97706
- Crimson Danger: #E63946
- Light Background: #F8FAFC / #F1F5F9
- Strictly NO purple, violet, indigo, fuchsia, or lavender.
"""

import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

# Color Constants
COLOR_NAVY = RGBColor(10, 25, 47)        # #0A192F
COLOR_SLATE = RGBColor(17, 34, 64)       # #112240
COLOR_MUTED = RGBColor(71, 85, 105)      # #475569
COLOR_CYAN = RGBColor(0, 180, 216)       # #00B4D8
COLOR_TEAL = RGBColor(0, 201, 167)       # #00C9A7
COLOR_AMBER = RGBColor(217, 119, 6)      # #D97706
COLOR_RED = RGBColor(230, 57, 70)        # #E63946
COLOR_BLACK = RGBColor(15, 23, 42)       # #0F172A

HEX_NAVY = "0A192F"
HEX_SLATE = "112240"
HEX_MUTED = "475569"
HEX_CYAN = "00B4D8"
HEX_TEAL = "00C9A7"
HEX_AMBER = "D97706"
HEX_RED = "E63946"
HEX_LIGHT_BG = "F8FAFC"
HEX_CODE_BG = "F1F5F9"
HEX_BORDER = "CBD5E1"


def set_cell_background(cell, hex_color):
    """Set background color of a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=140, bottom=140, left=180, right=180):
    """Set padding in dxa (1 pt = 20 dxa)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_table_borders(table, border_color=HEX_BORDER):
    """Apply clean subtle borders to a table."""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def setup_document():
    """Create and initialize document with page layout, headers, and footers."""
    doc = docx.Document()
    
    # Configure 1-inch margins
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.different_first_page_header_footer = True
        
        # Header (Pages 2+)
        header = section.header
        hp = header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hrun = hp.add_run("Adaptive Cyber Deception System (ADCS) | Master Engineering Handbook")
        hrun.font.name = "Segoe UI"
        hrun.font.size = Pt(8.5)
        hrun.font.color.rgb = COLOR_MUTED
        
        # Footer (Pages 2+)
        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        frun = fp.add_run("Confidential — Academic & Technical Evaluation Prototype | ADCS-2026")
        frun.font.name = "Segoe UI"
        frun.font.size = Pt(8.5)
        frun.font.color.rgb = COLOR_MUTED
        
    return doc


def add_cover_page(doc, metadata):
    """Generate a high-impact, professional technical cover page."""
    # Top spacing
    p_top = doc.add_paragraph()
    p_top.paragraph_format.space_before = Pt(36)
    p_top.paragraph_format.space_after = Pt(12)
    
    # Category / Badge
    p_badge = doc.add_paragraph()
    r_badge = p_badge.add_run("DEFENSIVE CYBERSECURITY & ADAPTIVE DECEPTION ARCHITECTURE")
    r_badge.font.name = "Segoe UI"
    r_badge.font.size = Pt(10)
    r_badge.font.bold = True
    r_badge.font.color.rgb = COLOR_CYAN
    p_badge.paragraph_format.space_after = Pt(8)
    
    # Main Title
    p_title = doc.add_paragraph()
    r_title = p_title.add_run("ADAPTIVE CYBER DECEPTION SYSTEM\n(ADCS)")
    r_title.font.name = "Segoe UI"
    r_title.font.size = Pt(28)
    r_title.font.bold = True
    r_title.font.color.rgb = COLOR_NAVY
    p_title.paragraph_format.space_after = Pt(12)
    p_title.paragraph_format.line_spacing = 1.15
    
    # Subtitle
    p_sub = doc.add_paragraph()
    r_sub = p_sub.add_run("Master Project Handbook, Architecture Blueprint, Patent Analysis & Engineering Defense Guide")
    r_sub.font.name = "Segoe UI"
    r_sub.font.size = Pt(14)
    r_sub.font.color.rgb = COLOR_SLATE
    p_sub.paragraph_format.space_after = Pt(24)
    
    # Decorative rule table
    rule_table = doc.add_table(rows=1, cols=1)
    rule_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    rule_cell = rule_table.cell(0, 0)
    rule_cell.width = Inches(6.5)
    set_cell_background(rule_cell, HEX_CYAN)
    p_rule = rule_cell.paragraphs[0]
    p_rule.paragraph_format.space_before = Pt(2)
    p_rule.paragraph_format.space_after = Pt(2)
    
    # Summary Abstract Box
    p_box = doc.add_paragraph()
    p_box.paragraph_format.space_before = Pt(24)
    p_box.paragraph_format.space_after = Pt(24)
    
    callout = doc.add_table(rows=1, cols=1)
    callout.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_cell = callout.cell(0, 0)
    c_cell.width = Inches(6.5)
    set_cell_background(c_cell, HEX_LIGHT_BG)
    set_cell_margins(c_cell, top=180, bottom=180, left=220, right=220)
    
    tcPr = c_cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="36" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    
    cp = c_cell.paragraphs[0]
    cr_bold = cp.add_run("EXECUTIVE SUMMARY & SYSTEM ABSTRACT\n")
    cr_bold.font.name = "Segoe UI"
    cr_bold.font.size = Pt(10.5)
    cr_bold.font.bold = True
    cr_bold.font.color.rgb = COLOR_NAVY
    
    cr_body = cp.add_run(
        "The Adaptive Cyber Deception System (ADCS) is an active, intelligence-driven defensive "
        "cybersecurity platform designed to neutralize unauthorized reconnaissance, credential theft, "
        "and insider data exfiltration. Unlike passive perimeter defenses, ADCS evaluates every access "
        "request in real-time through an autonomous 8-factor risk calculation engine and an Exponentially "
        "Weighted Moving Average (EWMA) trust model. Depending on contextual risk, the system dynamically routes "
        "requests across a Tri-Modal Deception Architecture: delivering original assets to trusted users, "
        "injecting watermarked and scrambled modifications at moderate risk, and deploying fully synthetic, "
        "canary-seeded decoy files at elevated risk. All interactions are permanently verified via an unbroken "
        "SHA-256 cryptographic hash-chained audit ledger, delivering forensically sound attribution."
    )
    cr_body.font.name = "Segoe UI"
    cr_body.font.size = Pt(9.5)
    cr_body.font.color.rgb = COLOR_BLACK
    
    # Metadata Block
    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_before = Pt(36)
    
    meta_table = doc.add_table(rows=6, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(meta_table, border_color="E2E8F0")
    
    meta_data = [
        ("Project Classification", "College Academic & Engineering Prototype (SY_G7)"),
        ("System Architecture", "Python 3.11+ / FastAPI / SQLite (WAL) / React 19 / TypeScript / Vite"),
        ("Reference Patent", "SY_G7_Adaptive_Deception_System.pdf (Claims 1–24 Complete)"),
        ("Implementation Roadmap", "Adaptive Cyber Deception System Master Implementation Roadmap (Phases 1–8)"),
        ("Verification Status", "200 Backend Unit/Integration Tests | 46 Frontend Tests | Oxlint Clean | Type-Checked"),
        ("Repository Location", r"C:\Users\Lenovo\OneDrive\Desktop\adaptive-cyber-deception-system")
    ]
    
    for row_idx, (label, val) in enumerate(meta_data):
        cell_lbl = meta_table.cell(row_idx, 0)
        cell_val = meta_table.cell(row_idx, 1)
        cell_lbl.width = Inches(2.2)
        cell_val.width = Inches(4.3)
        set_cell_margins(cell_lbl, top=80, bottom=80, left=120, right=120)
        set_cell_margins(cell_val, top=80, bottom=80, left=120, right=120)
        
        p1 = cell_lbl.paragraphs[0]
        r1 = p1.add_run(label)
        r1.font.name = "Segoe UI"
        r1.font.size = Pt(9)
        r1.font.bold = True
        r1.font.color.rgb = COLOR_SLATE
        
        p2 = cell_val.paragraphs[0]
        r2 = p2.add_run(val)
        r2.font.name = "Segoe UI"
        r2.font.size = Pt(9)
        r2.font.color.rgb = COLOR_BLACK
        
    doc.add_page_break()


def add_heading_1(doc, text):
    """Add a Level-1 Chapter Heading."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(22)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(18)
    r.font.bold = True
    r.font.color.rgb = COLOR_NAVY
    
    # Thin accent rule
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    c = t.cell(0, 0)
    c.width = Inches(6.5)
    set_cell_background(c, HEX_CYAN)
    cp = c.paragraphs[0]
    cp.paragraph_format.space_before = Pt(1)
    cp.paragraph_format.space_after = Pt(1)
    
    # Add small spacer after rule
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(4)
    p_sp.paragraph_format.space_after = Pt(4)


def add_heading_2(doc, text):
    """Add a Level-2 Section Heading."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = COLOR_SLATE


def add_heading_3(doc, text):
    """Add a Level-3 Subsection Heading."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = COLOR_CYAN


def add_paragraph(doc, text, bold_prefix=None):
    """Add standard body paragraph with 1.15 line spacing and 6pt after."""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(6)
    
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Segoe UI"
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        r_pre.font.color.rgb = COLOR_NAVY
        
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_BLACK
    return p


def add_bullet(doc, text, bold_prefix=None):
    """Add a bullet point."""
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(3)
    
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Segoe UI"
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        r_pre.font.color.rgb = COLOR_NAVY
        
    r = p.add_run(text)
    r.font.name = "Segoe UI"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_BLACK
    return p


def add_callout(doc, title, body, callout_type="info"):
    """
    Render a styled callout box.
    callout_type: 'info' (cyan), 'tip' (teal), 'warning' (amber), 'danger' (red)
    """
    border_color = HEX_CYAN
    title_color = COLOR_CYAN
    
    if callout_type == "tip":
        border_color = HEX_TEAL
        title_color = COLOR_TEAL
    elif callout_type == "warning":
        border_color = HEX_AMBER
        title_color = COLOR_AMBER
    elif callout_type == "danger":
        border_color = HEX_RED
        title_color = COLOR_RED
        
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    
    set_cell_background(cell, HEX_LIGHT_BG)
    set_cell_margins(cell, top=120, bottom=120, left=180, right=180)
    
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="36" w:space="0" w:color="{border_color}"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(2)
    
    r_title = p.add_run(f"[{callout_type.upper()}] {title}\n")
    r_title.font.name = "Segoe UI"
    r_title.font.size = Pt(9.5)
    r_title.font.bold = True
    r_title.font.color.rgb = title_color
    
    r_body = p.add_run(body)
    r_body.font.name = "Segoe UI"
    r_body.font.size = Pt(9)
    r_body.font.color.rgb = COLOR_BLACK
    
    # Small spacing after table
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(6)


def add_code_block(doc, code_str, caption=None):
    """Add a formatted monospaced code snippet block."""
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    
    set_cell_background(cell, HEX_CODE_BG)
    set_cell_margins(cell, top=120, bottom=120, left=160, right=160)
    
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
        f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{HEX_SLATE}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.05
    p.paragraph_format.space_after = Pt(0)
    
    r = p.add_run(code_str.strip())
    r.font.name = "Consolas"
    r.font.size = Pt(8.5)
    r.font.color.rgb = COLOR_BLACK
    
    if caption:
        p_cap = doc.add_paragraph()
        p_cap.paragraph_format.space_before = Pt(3)
        p_cap.paragraph_format.space_after = Pt(6)
        r_cap = p_cap.add_run(f"Listing: {caption}")
        r_cap.font.name = "Segoe UI"
        r_cap.font.size = Pt(8.5)
        r_cap.font.italic = True
        r_cap.font.color.rgb = COLOR_MUTED
    else:
        p_sp = doc.add_paragraph()
        p_sp.paragraph_format.space_after = Pt(4)


def add_math_box(doc, equation_str, explanation_str):
    """Add a distinguished mathematical formula container."""
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    cell.width = Inches(6.5)
    
    set_cell_background(cell, HEX_LIGHT_BG)
    set_cell_margins(cell, top=140, bottom=140, left=180, right=180)
    
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="8" w:space="0" w:color="{HEX_CYAN}"/>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{HEX_CYAN}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_CYAN}"/>'
        f'<w:right w:val="single" w:sz="8" w:space="0" w:color="{HEX_CYAN}"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    
    r_eq = p.add_run(equation_str.strip())
    r_eq.font.name = "Cambria Math"
    r_eq.font.size = Pt(11)
    r_eq.font.bold = True
    r_eq.font.color.rgb = COLOR_NAVY
    
    p_exp = cell.add_paragraph()
    p_exp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_exp.paragraph_format.space_after = Pt(2)
    p_exp.paragraph_format.line_spacing = 1.15
    
    r_exp = p_exp.add_run(explanation_str.strip())
    r_exp.font.name = "Segoe UI"
    r_exp.font.size = Pt(8.5)
    r_exp.font.color.rgb = COLOR_SLATE
    
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(6)


def add_styled_table(doc, headers, rows, col_widths=None):
    """Create a publication-quality data table with styled header and alternating row fills."""
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    
    # Header Row
    hdr_cells = table.rows[0].cells
    for col_idx, header_text in enumerate(headers):
        cell = hdr_cells[col_idx]
        if col_widths and col_idx < len(col_widths):
            w = col_widths[col_idx]
            cell.width = w if isinstance(w, docx.shared.Length) else Inches(w)
        set_cell_background(cell, HEX_NAVY)
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(header_text)
        r.font.name = "Segoe UI"
        r.font.size = Pt(9)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)
        
    # Data Rows
    for row_idx, row_data in enumerate(rows):
        row_cells = table.rows[row_idx + 1].cells
        bg_fill = HEX_LIGHT_BG if row_idx % 2 == 1 else "FFFFFF"
        for col_idx, cell_value in enumerate(row_data):
            cell = row_cells[col_idx]
            if col_widths and col_idx < len(col_widths):
                w = col_widths[col_idx]
                cell.width = w if isinstance(w, docx.shared.Length) else Inches(w)
            set_cell_background(cell, bg_fill)
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.10
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(cell_value))
            r.font.name = "Segoe UI"
            r.font.size = Pt(8.5)
            r.font.color.rgb = COLOR_BLACK
            
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_after = Pt(6)


def add_figure(doc, image_name, caption_text, width_inches=6.2):
    """Embed a generated high-resolution diagram with an academic caption."""
    asset_path = os.path.join("docs", "ADCS_Handbook_Assets", image_name)
    if not os.path.exists(asset_path):
        add_callout(doc, f"Missing Asset: {image_name}", f"Diagram file not found at {asset_path}", callout_type="danger")
        return
        
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(4)
    p_img.paragraph_format.keep_with_next = True
    
    run_img = p_img.add_run()
    run_img.add_picture(asset_path, width=Inches(width_inches))
    
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(12)
    
    r_cap = p_cap.add_run(caption_text)
    r_cap.font.name = "Segoe UI"
    r_cap.font.size = Pt(8.5)
    r_cap.font.italic = True
    r_cap.font.bold = True
    r_cap.font.color.rgb = COLOR_MUTED
