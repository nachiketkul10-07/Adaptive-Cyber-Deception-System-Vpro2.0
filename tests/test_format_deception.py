import csv
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from docx import Document
from openpyxl import Workbook, load_workbook
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from adcs.deception.deception_engine import DeceptionEngine
from adcs.feedback.trace_monitor import TraceMonitor


def test_trace_id_contains_128_random_bits(tmp_path):
    trace_id = DeceptionEngine(tmp_path / "generated").create_trace_id()

    assert len(trace_id) == len("ADCS-") + 32
    assert trace_id.startswith("ADCS-")
    assert all(character in "0123456789ABCDEF" for character in trace_id[5:])


def test_trace_monitor_matches_current_and_legacy_trace_ids():
    trace_ids = {"ADCS-" + "A" * 32, "ADCS-" + "B" * 12}

    class TraceStore:
        def find_trace(self, trace_id):
            if trace_id in trace_ids:
                return {"trace_id": trace_id, "status": "ACTIVE"}
            return None

    content = f"current={next(item for item in trace_ids if len(item) == 37)} legacy=ADCS-{'B' * 12}"
    results = TraceMonitor(TraceStore()).check_text(content)

    assert {item["trace_id"] for item in results} == trace_ids


def test_csv_transforms_preserve_columns_rows_and_add_distinct_trace(tmp_path):
    source = tmp_path / "people.csv"
    source.write_text("name,email,salary\nAri,ari@example.com,72000\n", encoding="utf-8")
    engine = DeceptionEngine(tmp_path / "generated")

    modified, modified_trace = engine.generate_modified_file(source)
    decoy, decoy_trace = engine.generate_decoy(source)
    assert modified.suffix == decoy.suffix == ".csv"
    assert modified_trace != decoy_trace
    with modified.open(encoding="utf-8", newline="") as stream:
        modified_rows = list(csv.DictReader(stream))
    with decoy.open(encoding="utf-8", newline="") as stream:
        decoy_rows = list(csv.DictReader(stream))
    assert len(modified_rows) == len(decoy_rows) == 1
    assert modified_rows[0]["name"] == "Ari"
    assert modified_rows[0]["email"] != "ari@example.com"
    assert modified_rows[0]["salary"] != "72000"
    assert "[REDACTED]" not in (modified_rows[0]["email"], modified_rows[0]["salary"])
    assert decoy_rows[0]["email"].endswith("@corp-internal.net")
    assert decoy_rows[0]["salary"] != "72000"
    assert "ADCS_TRACE_ID" not in modified_rows[0]
    assert "ADCS_TRACE_ID" not in decoy_rows[0]
    assert modified_trace.encode() not in modified.read_bytes()
    assert decoy_trace.encode() not in decoy.read_bytes()


@pytest.mark.parametrize("suffix", [".csv", ".xlsx", ".docx"])
def test_decoys_preserve_role_and_salary_order(tmp_path, monkeypatch, suffix):
    source = tmp_path / f"employees{suffix}"
    rows = [
        ("SDE I", 90000),
        ("SDE I", 110000),
        ("SDE II", 120000),
        ("SDE III", 115000),
    ]
    if suffix == ".csv":
        with source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("Job Title", "Salary"))
            writer.writerows(rows)
    elif suffix == ".xlsx":
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(("Job Title", "Salary"))
        for row in rows:
            worksheet.append(row)
        workbook.save(source)
    else:
        document = Document()
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Job Title"
        table.rows[0].cells[1].text = "Salary"
        for role, salary in rows:
            cells = table.add_row().cells
            cells[0].text = role
            cells[1].text = str(salary)
        document.save(source)

    decoy_salary_values = {
        90000: "180000",
        110000: "160000",
        120000: "140000",
        115000: "120000",
    }
    engine = DeceptionEngine(tmp_path / "generated")
    monkeypatch.setattr(
        engine,
        "_transform_field",
        lambda field, value, decoy: (
            decoy_salary_values.get(int(value), value)
            if field == "Salary" and value is not None
            else value
        ),
    )

    decoy, trace_id = engine.generate_decoy(source)
    assert trace_id not in decoy.name
    if suffix in {".xlsx", ".docx"}:
        with ZipFile(decoy) as package:
            assert all(trace_id.encode() not in package.read(name) for name in package.namelist())
    else:
        assert trace_id.encode() not in decoy.read_bytes()
    if suffix == ".csv":
        with decoy.open(encoding="utf-8", newline="") as stream:
            generated_rows = [
                (row["Job Title"], int(row["Salary"]))
                for row in csv.DictReader(stream)
            ]
    elif suffix == ".xlsx":
        worksheet = load_workbook(decoy, data_only=True).active
        generated_rows = [
            (row[0], int(row[1]))
            for row in worksheet.iter_rows(min_row=2, values_only=True)
        ]
    else:
        document = Document(decoy)
        generated_rows = [
            (row.cells[0].text, int(row.cells[1].text))
            for row in document.tables[0].rows[1:]
        ]

    salaries_by_role = {}
    for role, salary in generated_rows:
        salaries_by_role.setdefault(role, []).append(salary)

    assert salaries_by_role["SDE I"][0] < salaries_by_role["SDE I"][1]
    assert max(salaries_by_role["SDE I"]) < min(salaries_by_role["SDE II"])
    assert max(salaries_by_role["SDE II"]) < min(salaries_by_role["SDE III"])


def test_decoys_preserve_executive_and_management_salary_hierarchy(tmp_path):
    headers = ["Job Title", "Base Salary"]
    original_rows = [
        ["Employee", "50000"],
        ["Engineering Manager", "90000"],
        ["Director of Engineering", "130000"],
        ["Chief Financial Officer", "200000"],
        ["Chief Executive Officer", "300000"],
    ]
    transformed_rows = [
        ["Employee", "220000"],
        ["Engineering Manager", "210000"],
        ["Director of Engineering", "200000"],
        ["Chief Financial Officer", "190000"],
        ["Chief Executive Officer", "180000"],
    ]

    DeceptionEngine(tmp_path / "generated")._apply_role_salary_order(
        headers,
        original_rows,
        transformed_rows,
    )

    salaries = {
        role: int(salary)
        for role, salary in transformed_rows
    }
    assert salaries["Employee"] < salaries["Engineering Manager"]
    assert salaries["Engineering Manager"] < salaries["Director of Engineering"]
    assert salaries["Director of Engineering"] < salaries["Chief Financial Officer"]
    assert salaries["Chief Financial Officer"] < salaries["Chief Executive Officer"]


def test_docx_transform_preserves_table_schema_and_masks_sensitive_cells(tmp_path):
    source = tmp_path / "report.docx"
    document = Document()
    document.add_paragraph("Quarterly report")
    table = document.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Name"
    table.rows[0].cells[1].text = "Salary"
    table.rows[1].cells[0].text = "Ari"
    table.rows[1].cells[1].text = "72000"
    document.save(source)

    engine = DeceptionEngine(tmp_path / "generated")
    modified, trace_id = engine.generate_modified_file(source)
    parsed = Document(modified)
    assert len(parsed.tables) == 1
    assert len(parsed.tables[0].columns) == 2
    assert parsed.tables[0].rows[1].cells[0].text == "Ari"
    assert parsed.tables[0].rows[1].cells[1].text not in ("72000", "[REDACTED]")
    assert all("ADCS TRACE ID" not in p.text for p in parsed.paragraphs)
    assert trace_id not in str(modified)
    assert trace_id not in parsed.core_properties.identifier
    with ZipFile(modified) as package:
        assert all(trace_id.encode() not in package.read(name) for name in package.namelist())


def test_docx_transform_preserves_run_format_and_cell_paragraphs(tmp_path):
    source = tmp_path / "styled-report.docx"
    document = Document()
    paragraph = document.add_paragraph()
    paragraph.alignment = 2
    paragraph.add_run("Salary: ")
    sensitive_run = paragraph.add_run("72000")
    sensitive_run.bold = True

    table = document.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "name"
    table.rows[0].cells[1].text = "notes"
    table.rows[1].cells[0].text = "Ari"
    notes = table.rows[1].cells[1]
    notes.paragraphs[0].add_run("General note")
    email_paragraph = notes.add_paragraph()
    email_run = email_paragraph.add_run("Email: ari@example.com")
    email_run.italic = True
    document.save(source)

    engine = DeceptionEngine(tmp_path / "generated")
    modified, _ = engine.generate_modified_file(source)
    parsed = Document(modified)

    transformed = parsed.paragraphs[0]
    assert transformed.text.startswith("Salary: ")
    assert "72000" not in transformed.text
    assert "[REDACTED]" not in transformed.text
    assert transformed.alignment == 2
    assert any(run.bold for run in transformed.runs)
    preserved_notes = parsed.tables[0].rows[1].cells[1]
    assert len(preserved_notes.paragraphs) == 2
    assert preserved_notes.paragraphs[0].text == "General note"
    assert preserved_notes.paragraphs[1].text.startswith("Email: ")
    assert "ari@example.com" not in preserved_notes.paragraphs[1].text
    assert "[REDACTED]" not in preserved_notes.paragraphs[1].text
    assert any(run.italic for run in preserved_notes.paragraphs[1].runs)


@pytest.mark.parametrize("mode", ["MODIFIED", "DECOY"])
def test_docx_transform_recurses_into_nested_tables(tmp_path, mode):
    source = tmp_path / "nested-report.docx"
    document = Document()
    outer = document.add_table(rows=2, cols=1)
    outer.rows[0].cells[0].text = "Employee records"
    nested = outer.rows[1].cells[0].add_table(rows=2, cols=2)
    nested.rows[0].cells[0].text = "name"
    nested.rows[0].cells[1].text = "email"
    nested.rows[1].cells[0].text = "Ari"
    nested.rows[1].cells[1].text = "ari@example.com"
    document.save(source)

    engine = DeceptionEngine(tmp_path / "generated")
    if mode == "MODIFIED":
        transformed, _ = engine.generate_modified_file(source)
        expected_domain = "@example.com"
    else:
        transformed, _ = engine.generate_decoy(source)
        expected_domain = "@corp-internal.net"

    parsed = Document(transformed)
    parsed_nested = parsed.tables[0].rows[1].cells[0].tables[0]
    assert len(parsed_nested.rows) == 2
    assert len(parsed_nested.columns) == 2
    assert parsed_nested.rows[1].cells[0].text == "Ari"
    assert expected_domain in parsed_nested.rows[1].cells[1].text
    assert "ari@example.com" not in parsed_nested.rows[1].cells[1].text


@pytest.mark.parametrize("mode", ["MODIFIED", "DECOY"])
def test_docx_transform_processes_distinct_header_and_footer_stories(tmp_path, mode):
    source = tmp_path / "header-footer-report.docx"
    document = Document()
    section = document.sections[0]
    section.different_first_page_header_footer = True
    document.settings.odd_and_even_pages_header_footer = True
    stories = (
        (section.header, "Salary: 90000"),
        (section.first_page_header, "Email: first@example.com"),
        (section.even_page_header, "Account: 12345678"),
        (section.footer, "Credential: abc123"),
        (section.first_page_footer, "Phone: 555-123-4567"),
        (section.even_page_footer, "SSN: 123-45-6789"),
    )
    for story, content in stories:
        story.paragraphs[0].text = content
    document.add_paragraph("Body remains useful.")
    document.save(source)

    engine = DeceptionEngine(tmp_path / "generated")
    if mode == "MODIFIED":
        transformed, _ = engine.generate_modified_file(source)
    else:
        transformed, _ = engine.generate_decoy(source)
    parsed = Document(transformed)

    parsed_section = parsed.sections[0]
    parsed_stories = (
        parsed_section.header,
        parsed_section.first_page_header,
        parsed_section.even_page_header,
        parsed_section.footer,
        parsed_section.first_page_footer,
        parsed_section.even_page_footer,
    )
    output_text = ["\n".join(paragraph.text for paragraph in story.paragraphs) for story in parsed_stories]
    assert len(output_text) == 6
    assert all(text.strip() for text in output_text)
    assert all("[REDACTED]" not in text for text in output_text)
    if mode == "MODIFIED":
        assert "@example.com" in output_text[1]
    else:
        assert "@corp-internal.net" in output_text[1]
    for original in ("90000", "first@example.com", "12345678", "abc123", "555-123-4567", "123-45-6789"):
        assert all(original not in text for text in output_text)
    assert parsed.paragraphs[0].text == "Body remains useful."


@pytest.mark.parametrize(
    ("part_name", "root_name", "story_name"),
    [
        ("word/footnotes.xml", "footnotes", "footnote"),
        ("word/endnotes.xml", "endnotes", "endnote"),
        ("word/comments.xml", "comments", "comment"),
    ],
)
def test_docx_with_unhandled_note_or_comment_text_fails_closed(
    tmp_path, part_name, root_name, story_name
):
    source = tmp_path / "unsupported-story.docx"
    document = Document()
    document.add_paragraph("Ordinary body text")
    document.save(source)
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    part = (
        f'<w:{root_name} xmlns:w="{namespace}">'
        f'<w:{story_name} w:id="1"><w:p><w:r><w:t>Salary: 72000</w:t></w:r></w:p></w:{story_name}>'
        f'</w:{root_name}>'
    ).encode("utf-8")
    repacked = tmp_path / "with-unsupported-story.docx"
    with ZipFile(source) as original, ZipFile(repacked, "w") as output:
        for info in original.infolist():
            output.writestr(info, original.read(info.filename))
        output.writestr(part_name, part)

    generated = tmp_path / "generated"
    engine = DeceptionEngine(generated)
    with pytest.raises(ValueError, match=story_name):
        engine.generate_modified_file(repacked)

    assert list(generated.iterdir()) == []


@pytest.mark.parametrize("unsupported_tag", ["ins", "del", "txbxContent"])
def test_docx_with_tracked_or_textbox_content_fails_closed(tmp_path, unsupported_tag):
    source = tmp_path / "body-unsupported.docx"
    document = Document()
    document.add_paragraph("Ordinary body text")
    document.save(source)
    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    qualified = lambda name: f"{{{namespace}}}{name}"
    with ZipFile(source) as original:
        parts = {info.filename: original.read(info.filename) for info in original.infolist()}
    root = ET.fromstring(parts["word/document.xml"])
    body = root.find(f".//{qualified('body')}")
    wrapper = ET.SubElement(body, qualified(unsupported_tag))
    paragraph = ET.SubElement(wrapper, qualified("p"))
    run = ET.SubElement(paragraph, qualified("r"))
    text = ET.SubElement(run, qualified("delText" if unsupported_tag == "del" else "t"))
    text.text = "Salary: 72000"
    parts["word/document.xml"] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    repacked = tmp_path / "with-revision-or-textbox.docx"
    with ZipFile(repacked, "w") as output:
        for part_name, content in parts.items():
            output.writestr(part_name, content)

    generated = tmp_path / "generated"
    engine = DeceptionEngine(generated)
    with pytest.raises(ValueError, match="cannot be transformed safely"):
        engine.generate_decoy(repacked)

    assert list(generated.iterdir()) == []


@pytest.mark.parametrize("mode", ["MODIFIED", "DECOY"])
def test_pdf_transform_preserves_layout_and_permanently_replaces_sensitive_text(tmp_path, mode):
    pymupdf = pytest.importorskip(
        "pymupdf",
        reason="PyMuPDF is a declared runtime dependency but is unavailable in this environment.",
    )
    source = tmp_path / "report.pdf"
    pdf = canvas.Canvas(str(source), pagesize=(612, 792))
    pdf.drawString(36, 760, "Quarterly report")
    pdf.drawString(36, 720, "salary=72000")
    pdf.drawString(300, 720, "Quarterly status: approved")
    pdf.drawString(36, 680, "email=ari@example.com")
    pdf.drawString(36, 40, "Footer preserved")
    pdf.showPage()
    pdf.setPageSize((400, 300))
    pdf.drawString(30, 250, "Second page remains in place")
    pdf.showPage()
    pdf.save()

    engine = DeceptionEngine(tmp_path / "generated")
    if mode == "MODIFIED":
        output, trace_id = engine.generate_modified_file(source)
    else:
        output, trace_id = engine.generate_decoy(source)

    parsed = pymupdf.open(str(output))
    assert parsed.page_count == 2
    assert tuple(parsed[0].rect) == pytest.approx((0, 0, 612, 792))
    assert tuple(parsed[1].rect) == pytest.approx((0, 0, 400, 300))
    extracted = "\n".join(page.get_text("text") for page in parsed)
    if mode == "MODIFIED":
        assert "example.com" in extracted
    assert "72000" not in extracted
    assert "ari@example.com" not in extracted
    assert "Quarterly report" in extracted
    assert "Quarterly status: approved" in extracted
    assert "Footer preserved" in extracted
    assert "Second page remains in place" in extracted
    assert trace_id not in extracted
    assert trace_id not in str(output)
    assert trace_id not in (parsed.metadata or {}).get("keywords", "")
    assert (parsed.metadata.get("title") or "").lower() in ("", "untitled")
    parsed.close()

    # pypdf's independent text extractor must also be unable to recover the
    # masked source values from the saved content streams.
    independently_extracted = "\n".join(
        page.extract_text() or "" for page in PdfReader(str(output)).pages
    )
    assert "72000" not in independently_extracted
    assert "ari@example.com" not in independently_extracted


def test_pdf_transform_fails_closed_and_cleans_output_when_engine_is_unavailable(
    tmp_path, monkeypatch
):
    source = tmp_path / "unavailable-engine.pdf"
    pdf = canvas.Canvas(str(source))
    pdf.drawString(36, 720, "Salary: 72000")
    pdf.showPage()
    pdf.save()

    monkeypatch.setitem(__import__("sys").modules, "pymupdf", None)
    generated = tmp_path / "generated"
    engine = DeceptionEngine(generated)

    with pytest.raises(ValueError, match="safe redaction engine is missing"):
        engine.generate_modified_file(source)

    assert list(generated.iterdir()) == []


def test_text_transform_preserves_unlabelled_numbers_and_masks_labeled_secrets(tmp_path):
    source = tmp_path / "financial-notes.txt"
    source.write_text(
        "Report year: 2026\nInvoice reference: INV-20261020\n"
        "Headcount: 12000\nSalary: 72000\nSalary: $72,000.50\n"
        "Account: 12345678\nEmail: ari@example.com\n",
        encoding="utf-8",
    )
    engine = DeceptionEngine(tmp_path / "generated")

    modified, _ = engine.generate_modified_file(source)
    modified_text = modified.read_text(encoding="utf-8")
    assert "2026" in modified_text
    assert "INV-20261020" in modified_text
    assert "12000" in modified_text
    assert "Account: 12345678" not in modified_text
    assert "Salary: 72000" not in modified_text
    assert "$72,000.50" not in modified_text
    assert "[REDACTED]" not in modified_text
    assert "ari@example.com" not in modified_text

    decoy, _ = engine.generate_decoy(source)
    decoy_text = decoy.read_text(encoding="utf-8")
    assert "2026" in decoy_text
    assert "INV-20261020" in decoy_text
    assert "12000" in decoy_text
    assert "Account: 12345678" not in decoy_text
    assert "Salary: 72000" not in decoy_text
    assert "$72,000.50" not in decoy_text
    assert "Salary: " in decoy_text
    assert "ari@example.com" not in decoy_text

    pdf_substitutions = engine._pdf_sensitive_substitutions(
        "salary=$72,000.50; unrelated=2026",
        decoy=False,
    )
    assert len(pdf_substitutions) == 1
    assert pdf_substitutions[0][0] == "$72,000.50"
    assert pdf_substitutions[0][1].startswith("$")
    assert pdf_substitutions[0][1] not in ("$72,000.50", "[REDACTED]")


def test_xlsx_transforms_preserve_workbook_and_mask_only_sensitive_columns(tmp_path):
    source = tmp_path / "people.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Employees"
    sheet.append(["name", "email", "salary", "headcount", "notes"])
    sheet.append(["Ari", "ari@example.com", 72000, 4, "Quarterly plan"])
    audit = workbook.create_sheet("Lookup")
    audit.append(["code", "description"])
    audit.append(["A1", "general reference"])
    workbook.properties.creator = "Sensitive source identity"
    workbook.properties.title = "Sensitive payroll title"
    workbook.save(source)

    engine = DeceptionEngine(tmp_path / "generated")
    modified, modified_trace = engine.generate_modified_file(source)
    decoy, decoy_trace = engine.generate_decoy(source)
    assert modified_trace != decoy_trace

    masked = load_workbook(modified, data_only=False)
    assert masked.properties.creator in (None, "")
    assert masked.properties.title in (None, "")
    assert masked.sheetnames == ["Employees", "Lookup"]
    assert [cell.value for cell in masked["Employees"][1]] == ["name", "email", "salary", "headcount", "notes"]
    assert masked["Employees"][2][0].value == "Ari"
    assert masked["Employees"][2][1].value not in ("ari@example.com", "[REDACTED]")
    assert "@example.com" in masked["Employees"][2][1].value
    assert masked["Employees"][2][2].value not in (72000, "72000", "[REDACTED]")
    assert masked["Employees"][2][3].value == 4
    assert masked["Employees"][2][4].value == "Quarterly plan"
    assert masked["Employees"][4][1].value is None
    assert masked["Lookup"][2][0].value == "A1"

    deceptive = load_workbook(decoy, data_only=False)
    assert deceptive.sheetnames == ["Employees", "Lookup"]
    assert deceptive["Employees"][2][0].value == "Ari"
    assert deceptive["Employees"][2][1].value.endswith("@corp-internal.net")
    assert deceptive["Employees"][2][2].value != 72000
    assert deceptive["Employees"][2][3].value == 4
    assert deceptive["Employees"][2][4].value == "Quarterly plan"
    assert deceptive["Employees"][4][1].value is None


def test_xlsm_is_rejected_instead_of_preserving_active_macros(tmp_path):
    source = tmp_path / "macro-enabled.xlsm"
    source.write_bytes(b"not-an-xlsx-macro-container")
    engine = DeceptionEngine(tmp_path / "generated")

    try:
        engine.generate_decoy(source)
    except ValueError as error:
        assert "format-preserving" in str(error)
    else:
        raise AssertionError("Macro-enabled workbooks must fail closed until the macro handling policy is implemented.")


@pytest.mark.parametrize(
    "unsupported_content",
    ["formula", "comment", "hyperlink", "external-package-part", "vba-project"],
)
def test_xlsx_with_untransformed_content_fails_closed(tmp_path, unsupported_content):
    from openpyxl.comments import Comment

    source = tmp_path / f"unsupported-{unsupported_content}.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["employee", "salary"])
    sheet.append(["Ari", "72000"])
    if unsupported_content == "formula":
        sheet["C2"] = '="Salary: 72000"'
    elif unsupported_content == "comment":
        sheet["B2"].comment = Comment("Salary: 72000", "ADCS test")
    elif unsupported_content == "hyperlink":
        sheet["B2"].hyperlink = "https://internal.invalid/payroll?salary=72000"
    workbook.save(source)

    if unsupported_content == "external-package-part":
        repacked = tmp_path / "with-external-link.xlsx"
        with ZipFile(source) as original, ZipFile(repacked, "w") as output:
            for info in original.infolist():
                output.writestr(info, original.read(info.filename))
            output.writestr(
                "xl/externalLinks/externalLink1.xml",
                b"<externalLink>Salary: 72000</externalLink>",
            )
        source = repacked
    elif unsupported_content == "vba-project":
        repacked = tmp_path / "with-vba-project.xlsx"
        with ZipFile(source) as original, ZipFile(repacked, "w") as output:
            for info in original.infolist():
                output.writestr(info, original.read(info.filename))
            output.writestr("xl/vbaProject.bin", b"synthetic macro payload")
        source = repacked

    generated = tmp_path / "generated"
    engine = DeceptionEngine(generated)
    with pytest.raises(ValueError, match="cannot be transformed safely"):
        engine.generate_modified_file(source)

    assert list(generated.iterdir()) == []


@pytest.mark.parametrize("mode", ["MODIFIED", "DECOY"])
def test_failed_transform_removes_partial_generated_artifact(tmp_path, monkeypatch, mode):
    source = tmp_path / "partial.txt"
    source.write_text("Synthetic source", encoding="utf-8")
    generated = tmp_path / "generated"
    engine = DeceptionEngine(generated)
    method_name = "modify_text_file" if mode == "MODIFIED" else "generate_text_decoy"

    def write_partial_then_fail(_source, output, _trace_id):
        output.write_text("partial output must not survive", encoding="utf-8")
        raise ValueError("synthetic transform failure")

    monkeypatch.setattr(engine, method_name, write_partial_then_fail)
    generator = engine.generate_modified_file if mode == "MODIFIED" else engine.generate_decoy

    with pytest.raises(ValueError, match="synthetic transform failure"):
        generator(source)

    assert list(generated.iterdir()) == []

