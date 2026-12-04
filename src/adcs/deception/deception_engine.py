from pathlib import Path

from datetime import datetime

import csv
from difflib import SequenceMatcher
import random

import hashlib


import re
import secrets
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook

_LABELED_SENSITIVE_VALUE_RE = re.compile(
    r"(?i)(password|credential|secret|token|ssn|salary|income|account|card|phone|email|address|private|confidential)"
    r"([ \t]*[:=][ \t]*)"
    r"(?:([^\s,;]+(?:,\d{2,4})+(?:\.\d+)?|[^\s,;]+))"
)


class DeceptionEngine:

    def __init__(
        self,
        decoy_folder=None
    ):
        if decoy_folder is None:
            decoy_folder = tempfile.gettempdir()

        self.decoy_folder = Path(
            decoy_folder
        ).resolve()

        self.decoy_folder.mkdir(
            parents=True,
            exist_ok=True
        )


    # ========================================================
    # TRACE ID
    # ========================================================

    def create_trace_id(self):

        random_part = secrets.token_hex(16).upper()

        return "ADCS-" + random_part


    # ========================================================
    # OUTPUT PATH
    # ========================================================

    def create_output_path(
        self,
        original_file,
        response_mode,
        trace_id
    ):

        original_path = Path(
            original_file
        )

        extension = original_path.suffix

        original_name = original_path.stem


        if response_mode == "MODIFIED":

            new_name = (
                original_name
                + "_MODIFIED_"
                + trace_id
                + extension
            )


        else:

            new_name = (
                original_name
                + "_DECOY_"
                + trace_id
                + extension
            )


        return self.decoy_folder / new_name


    # ========================================================
    # MODIFIED FILE
    # ========================================================

    def generate_modified_file(
        self,
        original_file
    ):

        trace_id = self.create_trace_id()

        original_path = Path(
            original_file
        )

        output_path = self.create_output_path(
            original_path,
            "MODIFIED",
            trace_id
        )


        try:
            if original_path.suffix.lower() == ".txt":
                self.modify_text_file(original_path, output_path, trace_id)
            elif original_path.suffix.lower() == ".xlsx":
                self.modify_excel_file(original_path, output_path, trace_id)
            elif original_path.suffix.lower() in {".csv", ".docx", ".pdf"}:
                self.transform_structured_file(original_path, output_path, trace_id, decoy=False)
            else:
                self.modify_generic_file(original_path, output_path, trace_id)
        except BaseException:
            try:
                output_path.unlink(missing_ok=True)
            except OSError:
                # Preserve the transform error; the response path will also
                # attempt cleanup if a generated path was returned.
                pass
            raise


        return output_path, trace_id


    # ========================================================
    # DECOY FILE
    # ========================================================

    def generate_decoy(
        self,
        original_file
    ):

        trace_id = self.create_trace_id()

        original_path = Path(
            original_file
        )

        output_path = self.create_output_path(
            original_path,
            "DECOY",
            trace_id
        )


        try:
            if original_path.suffix.lower() == ".txt":
                self.generate_text_decoy(original_path, output_path, trace_id)
            elif original_path.suffix.lower() == ".xlsx":
                self.generate_excel_decoy(original_path, output_path, trace_id)
            elif original_path.suffix.lower() in {".csv", ".docx", ".pdf"}:
                self.transform_structured_file(original_path, output_path, trace_id, decoy=True)
            else:
                self.generate_generic_decoy(original_path, output_path, trace_id)
        except BaseException:
            try:
                output_path.unlink(missing_ok=True)
            except OSError:
                # Preserve the transform error; the response path will also
                # attempt cleanup if a generated path was returned.
                pass
            raise


        return output_path, trace_id


    def generate_synthetic_decoy(self, original_file, username):
        original_path = Path(original_file)
        trace_id = self.create_trace_id()
        output_path = self.create_output_path(original_path, "DECOY", trace_id)
        seed_text = f"{username.casefold()}\0{original_path.name.casefold()}"
        seed = int.from_bytes(hashlib.sha256(seed_text.encode("utf-8")).digest(), "big")
        rng = random.Random(seed)

        try:
            records = self._create_synthetic_records(rng)
            suffix = original_path.suffix.lower()
            if suffix == ".txt":
                self._write_synthetic_text(output_path, records)
            elif suffix == ".csv":
                self._write_synthetic_csv(output_path, records)
            elif suffix == ".xlsx":
                self._write_synthetic_xlsx(output_path, records)
            elif suffix == ".docx":
                self._write_synthetic_docx(output_path, records)
            elif suffix == ".pdf":
                self._write_synthetic_pdf(output_path, records)
            else:
                raise ValueError(f"No synthetic decoy format is registered for {suffix}.")
        except BaseException:
            try:
                output_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

        return output_path, trace_id

    @staticmethod
    def _create_synthetic_records(rng):
        first_names = ("Alex", "Jordan", "Morgan", "Taylor", "Riley", "Casey")
        last_names = ("Carter", "Nguyen", "Patel", "Reed", "Brooks", "Kim")
        departments = ("Operations", "Finance", "Research", "People")
        statuses = ("Active", "Pending review", "Completed")
        return [
            {
                "record_id": f"R-{rng.randrange(100000, 999999)}",
                "name": f"{rng.choice(first_names)} {rng.choice(last_names)}",
                "department": rng.choice(departments),
                "status": rng.choice(statuses),
                "amount": rng.randrange(42000, 185001),
            }
            for _ in range(5)
        ]

    @staticmethod
    def _write_synthetic_text(output_path, records):
        lines = [
            "Operations Review Summary",
            "",
            "The following records are pending routine review.",
            "",
        ]
        for record in records:
            lines.extend((
                f"Reference: {record['record_id']}",
                f"Name: {record['name']}",
                f"Department: {record['department']}",
                f"Status: {record['status']}",
                f"Amount: {record['amount']}",
                "",
            ))
        output_path.write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def _write_synthetic_csv(output_path, records):
        with output_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=("RecordID", "Name", "Department", "Status", "Amount"),
            )
            writer.writeheader()
            for record in records:
                writer.writerow({
                    "RecordID": record["record_id"],
                    "Name": record["name"],
                    "Department": record["department"],
                    "Status": record["status"],
                    "Amount": record["amount"],
                })

    @staticmethod
    def _write_synthetic_xlsx(output_path, records):
        from openpyxl import Workbook

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Review"
        worksheet.append(("RecordID", "Name", "Department", "Status", "Amount"))
        for record in records:
            worksheet.append((
                record["record_id"],
                record["name"],
                record["department"],
                record["status"],
                record["amount"],
            ))
        workbook.properties.creator = "Operations"
        workbook.properties.lastModifiedBy = "Operations"
        workbook.save(output_path)

    @staticmethod
    def _write_synthetic_docx(output_path, records):
        from docx import Document

        document = Document()
        document.add_heading("Operations Review Summary", level=1)
        document.add_paragraph("The following records are pending routine review.")
        table = document.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        for cell, label in zip(
            table.rows[0].cells,
            ("Reference", "Name", "Department", "Status", "Amount"),
        ):
            cell.text = label
        for record in records:
            cells = table.add_row().cells
            for cell, value in zip(
                cells,
                (
                    record["record_id"],
                    record["name"],
                    record["department"],
                    record["status"],
                    str(record["amount"]),
                ),
            ):
                cell.text = value
        document.core_properties.author = "Operations"
        document.save(output_path)

    @staticmethod
    def _write_synthetic_pdf(output_path, records):
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        page = canvas.Canvas(str(output_path), pagesize=letter)
        page.setTitle("Operations Review Summary")
        page.setAuthor("Operations")
        width, height = letter
        y = height - 54
        page.setFont("Helvetica-Bold", 16)
        page.drawString(48, y, "Operations Review Summary")
        y -= 28
        page.setFont("Helvetica", 10)
        page.drawString(48, y, "The following records are pending routine review.")
        y -= 28
        for record in records:
            page.drawString(
                48,
                y,
                f"{record['record_id']} | {record['name']} | {record['department']} | "
                f"{record['status']} | {record['amount']}",
            )
            y -= 20
        page.save()


    # ========================================================
    # TEXT - MODIFIED
    # ========================================================

    def modify_text_file(
        self,
        original_path,
        output_path,
        trace_id
    ):

        with open(
            original_path,
            "r",
            encoding="utf-8",
            errors="replace"
        ) as file:

            content = file.read()


        lines = content.splitlines()


        modified_lines = []


        for line in lines:

            modified_line = self.mask_sensitive_text(
                line
            )

            modified_lines.append(
                modified_line
            )


        modified_content = "\n".join(
            modified_lines
        )


        trace_text = (

            "\n\n"
            "========================================\n"
            "ADCS SECURITY METADATA\n"
            "========================================\n"
            "Trace ID: "
            + trace_id
            + "\n"
            "Response Mode: MODIFIED\n"
            "Generated At: "
            + datetime.now().isoformat()
            + "\n"
            "========================================\n"
        )


        modified_content = (
            modified_content
            + trace_text
        )


        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                modified_content
            )


    # ========================================================
    # TEXT - DECOY
    # ========================================================

    def generate_text_decoy(
        self,
        original_path,
        output_path,
        trace_id
    ):

        with open(
            original_path,
            "r",
            encoding="utf-8",
            errors="replace"
        ) as file:

            content = file.read()


        decoy_content = self.replace_text_with_decoy_values(
            content
        )


        trace_text = (

            "\n\n"
            "========================================\n"
            "ADCS SECURITY METADATA\n"
            "========================================\n"
            "Trace ID: "
            + trace_id
            + "\n"
            "Response Mode: DECOY\n"
            "Generated At: "
            + datetime.now().isoformat()
            + "\n"
            "========================================\n"
        )


        decoy_content = (
            decoy_content
            + trace_text
        )


        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                decoy_content
            )


    # ========================================================
    # TEXT MASKING
    # ========================================================

    def mask_sensitive_text(
        self,
        text
    ):
        return self._transform_document_text(text, decoy=False)


    # ========================================================
    # TEXT DECOY VALUES
    # ========================================================

    def replace_text_with_decoy_values(
        self,
        content
    ):
        return self._transform_document_text(content, decoy=True)


    # ========================================================
    # CREATE FAKE TEXT VALUE
    # ========================================================

    def create_fake_text_value(
        self,
        value
    ):

        lower_value = value.lower()


        # ----------------------------------------------------
        # EMAIL
        # ----------------------------------------------------

        if "@" in value:

            return "employee" + str(
                random.randint(
                    10,
                    999
                )
            ) + "@example.com"


        # ----------------------------------------------------
        # PASSWORD
        # ----------------------------------------------------

        if "password" in lower_value:

            return "ADCS-" + secrets.token_urlsafe(12)


        # ----------------------------------------------------
        # SALARY / MONEY
        # ----------------------------------------------------

        if (
            "salary" in lower_value
            or
            "income" in lower_value
            or
            "amount" in lower_value
        ):

            return str(
                random.randint(
                    45000,
                    180000
                )
            )


        # ----------------------------------------------------
        # ACCOUNT NUMBER
        # ----------------------------------------------------

        if (
            "account" in lower_value
            or
            "card" in lower_value
        ):

            return str(
                random.randint(
                    1000000000,
                    9999999999
                )
            )


        # ----------------------------------------------------
        # DEFAULT FAKE VALUE
        # ----------------------------------------------------

        return (
            "ADCS-"
            + hashlib.sha256(
                value.encode()
            ).hexdigest()[:8].upper()
        )


    # ========================================================
    # EXCEL - MODIFIED
    # ========================================================

    def modify_excel_file(
        self,
        original_path,
        output_path,
        trace_id
    ):
        self._transform_excel_workbook(original_path, output_path, trace_id, decoy=False)


    # ========================================================
    # EXCEL - DECOY
    # ========================================================

    def generate_excel_decoy(
        self,
        original_path,
        output_path,
        trace_id
    ):
        self._transform_excel_workbook(original_path, output_path, trace_id, decoy=True)

    def _transform_excel_workbook(self, original_path, output_path, trace_id, decoy):
        if Path(original_path).suffix.lower() != ".xlsx":
            raise ValueError("Only macro-free XLSX workbooks are supported.")
        self._preflight_excel_package(original_path)
        workbook = load_workbook(original_path, keep_vba=False, data_only=False)
        self._preflight_excel_workbook(workbook)
        for worksheet in workbook.worksheets:
            max_row = worksheet.max_row
            max_column = worksheet.max_column
            headers = [
                str(worksheet.cell(1, column).value or "")
                for column in range(1, max_column + 1)
            ]
            for row in worksheet.iter_rows(min_row=2):
                for cell in row:
                    if cell.value is None:
                        continue
                    if isinstance(cell.value, str) and cell.value.startswith("="):
                        raise ValueError("XLSX formulas cannot be transformed safely.")
                    header = headers[cell.column - 1] if cell.column <= len(headers) else ""
                    if self._is_sensitive_field(header):
                        cell.value = self._transform_field(header, cell.value, decoy)
                    elif isinstance(cell.value, str):
                        cell.value = self._transform_document_text(cell.value, decoy)

            metadata_row = max_row + 2
            worksheet.cell(metadata_row, 1).value = "ADCS TRACE ID"
            worksheet.cell(metadata_row, 2).value = trace_id
            worksheet.cell(metadata_row + 1, 1).value = "RESPONSE MODE"
            worksheet.cell(metadata_row + 1, 2).value = "DECOY" if decoy else "MODIFIED"
            worksheet.cell(metadata_row + 2, 1).value = "GENERATED AT"
            worksheet.cell(metadata_row + 2, 2).value = datetime.now().isoformat()

        # Remove source identity/content metadata that is not needed in the
        # transformed response.
        for property_name in (
            "creator", "lastModifiedBy", "title", "subject", "description",
            "identifier", "language", "keywords", "category", "contentStatus", "version",
        ):
            setattr(workbook.properties, property_name, "")
        workbook.save(output_path)

    @staticmethod
    def _preflight_excel_package(original_path):
        try:
            with ZipFile(original_path) as package:
                names = {
                    name.replace("\\", "/").casefold()
                    for name in package.namelist()
                }
        except (BadZipFile, OSError) as error:
            raise ValueError("XLSX package is malformed and cannot be transformed safely.") from error

        unsupported_prefixes = (
            "xl/externallinks/", "xl/querytables/", "xl/pivottables/", "xl/pivotcache/",
            "xl/charts/", "xl/drawings/", "xl/media/", "xl/embeddings/", "xl/activex/",
            "xl/controls/", "xl/ctrlprops/", "xl/slicercaches/", "xl/slicers/",
            "xl/threadedcomments/", "xl/persons/", "customxml/",
        )
        unsupported_names = {
            "xl/connections.xml", "xl/vbaproject.bin", "docprops/custom.xml",
        }
        if names & unsupported_names or any(
            name.startswith(unsupported_prefixes) for name in names
        ):
            raise ValueError("XLSX contains unsupported non-cell content and cannot be transformed safely.")

    @staticmethod
    def _preflight_excel_workbook(workbook):
        if workbook.defined_names or getattr(workbook, "_external_links", None):
            raise ValueError("XLSX names or external links cannot be transformed safely.")

        for worksheet in workbook.worksheets:
            if (
                worksheet._charts
                or worksheet._images
                or worksheet._pivots
                or worksheet.data_validations.dataValidation
                or len(worksheet.conditional_formatting)
                or worksheet.auto_filter.filterColumn
            ):
                raise ValueError("XLSX formulas, drawings, validation, or filter content cannot be transformed safely.")

            for row in worksheet.iter_rows():
                for cell in row:
                    if cell.comment is not None or cell.hyperlink is not None:
                        raise ValueError("XLSX comments and hyperlinks cannot be transformed safely.")
                    if isinstance(cell.value, str) and cell.value.startswith("="):
                        raise ValueError("XLSX formulas cannot be transformed safely.")


    # ========================================================
    # STRUCTURED TEXT DOCUMENTS
    # ========================================================

    def transform_structured_file(self, original_path, output_path, trace_id, decoy=False):
        suffix = original_path.suffix.lower()
        if suffix == ".csv":
            self.transform_csv_file(original_path, output_path, trace_id, decoy)
        elif suffix == ".docx":
            self.transform_docx_file(original_path, output_path, trace_id, decoy)
        elif suffix == ".pdf":
            self.transform_pdf_file(original_path, output_path, trace_id, decoy)
        else:
            raise ValueError(f"Unsupported structured document type: {suffix}")

    @staticmethod
    def _is_sensitive_field(field_name):
        return bool(re.search(
            r"password|credential|secret|token|ssn|salary|income|account|card|email|phone|address|private|confidential",
            str(field_name),
            re.IGNORECASE,
        ))

    def _transform_field(self, field_name, value, decoy):
        if not self._is_sensitive_field(field_name) or value in (None, ""):
            return value
        if not decoy:
            return "[REDACTED]"
        key = str(field_name).casefold()
        if "email" in key:
            return f"employee{secrets.randbelow(9000) + 1000}@example.invalid"
        if any(part in key for part in ("salary", "income", "amount")):
            return str(secrets.randbelow(135001) + 45000)
        if any(part in key for part in ("account", "card", "phone", "ssn")):
            return "".join(str(secrets.randbelow(10)) for _ in str(value))
        if any(part in key for part in ("password", "credential", "token", "secret")):
            return "ADCS-" + secrets.token_urlsafe(12)
        return self.create_fake_text_value(str(value))

    def transform_csv_file(self, original_path, output_path, trace_id, decoy=False):
        with open(original_path, "r", encoding="utf-8-sig", newline="") as source:
            sample = source.read(4096)
            source.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample)
            except csv.Error:
                dialect = csv.excel
            reader = csv.DictReader(source, dialect=dialect)
            fieldnames = list(reader.fieldnames or [])
            marker_column = "ADCS_TRACE_ID"
            if marker_column not in fieldnames:
                fieldnames.append(marker_column)
            rows = list(reader)

        with open(output_path, "w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=fieldnames, dialect=dialect, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                transformed = {
                    name: self._transform_field(name, row.get(name), decoy)
                    for name in fieldnames if name != marker_column
                }
                transformed[marker_column] = trace_id
                writer.writerow(transformed)

    def transform_docx_file(self, original_path, output_path, trace_id, decoy=False):
        from docx import Document
        from docx.oxml.ns import qn

        self._reject_unhandled_docx_text(original_path)
        document = Document(original_path)
        for paragraph in document.paragraphs:
            self._transform_docx_paragraph(paragraph, decoy, qn)
        visited_cells = set()
        for table in document.tables:
            self._transform_docx_table(table, decoy, qn, visited_cells)
        visited_stories = set()
        for section in document.sections:
            for story_name in (
                "header",
                "first_page_header",
                "even_page_header",
                "footer",
                "first_page_footer",
                "even_page_footer",
            ):
                story = getattr(section, story_name)
                part_name = str(story.part.partname)
                if part_name in visited_stories:
                    continue
                visited_stories.add(part_name)
                self._transform_docx_story(story, decoy, qn, visited_cells)
        marker = document.add_paragraph()
        marker.add_run(f"ADCS TRACE ID: {trace_id} | RESPONSE: {'DECOY' if decoy else 'MODIFIED'}")
        document.save(output_path)

    @staticmethod
    def _reject_unhandled_docx_text(original_path):
        word_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        unsupported_stories = {
            "word/footnotes.xml": "footnote",
            "word/endnotes.xml": "endnote",
            "word/comments.xml": "comment",
        }
        visible_text_tags = {word_ns + "t", word_ns + "delText"}
        try:
            with ZipFile(original_path) as package:
                for part_name in package.namelist():
                    if not part_name.startswith("word/") or not part_name.endswith(".xml"):
                        continue
                    try:
                        root = ET.fromstring(package.read(part_name))
                    except ET.ParseError as error:
                        raise ValueError("DOCX contains an unreadable XML part.") from error

                    if part_name in unsupported_stories:
                        if any(
                            element.tag in visible_text_tags and (element.text or "").strip()
                            for element in root.iter()
                        ):
                            story = unsupported_stories[part_name]
                            raise ValueError(f"DOCX {story} content cannot be transformed safely.")

                    for unsupported_tag, label in (
                        (word_ns + "txbxContent", "text-box"),
                        (word_ns + "del", "tracked deletion"),
                        (word_ns + "ins", "tracked insertion"),
                    ):
                        for unsupported in root.iter(unsupported_tag):
                            if any(
                                element.tag in visible_text_tags and (element.text or "").strip()
                                for element in unsupported.iter()
                            ):
                                raise ValueError(f"DOCX {label} content cannot be transformed safely.")
        except BadZipFile as error:
            raise ValueError("DOCX package is invalid and cannot be transformed safely.") from error

    def _transform_docx_story(self, story, decoy, qn, visited_cells):
        for paragraph in story.paragraphs:
            self._transform_docx_paragraph(paragraph, decoy, qn)
        for table in story.tables:
            self._transform_docx_table(table, decoy, qn, visited_cells)

    def _transform_docx_table(self, table, decoy, qn, visited_cells):
        if not table.rows:
            return
        headers = [cell.text for cell in table.rows[0].cells]
        for row_index, row in enumerate(table.rows):
            for index, cell in enumerate(row.cells):
                cell_xml = cell._tc
                if cell_xml in visited_cells:
                    continue
                visited_cells.add(cell_xml)
                header = headers[index] if index < len(headers) else ""
                if row_index > 0:
                    field_name = header if self._is_sensitive_field(header) else None
                    for paragraph in cell.paragraphs:
                        self._transform_docx_paragraph(
                            paragraph,
                            decoy,
                            qn,
                            field_name=field_name,
                        )
                for nested_table in cell.tables:
                    self._transform_docx_table(nested_table, decoy, qn, visited_cells)

    def _transform_docx_paragraph(self, paragraph, decoy, qn, field_name=None):
        original = paragraph.text
        if field_name is not None:
            transformed = self._transform_field(field_name, original, decoy)
        else:
            transformed = self._transform_document_text(original, decoy)
        if transformed == original:
            return

        runs = paragraph.runs
        # A paragraph containing hyperlinks, tracked fields, images, or other
        # content not exposed through ordinary runs cannot be safely rewritten
        # while preserving structure. Fail the transformation rather than
        # silently flattening or dropping those document elements.
        run_text = "".join(run.text for run in runs)
        if run_text != original:
            raise ValueError("DOCX paragraph contains content that cannot be transformed safely.")
        allowed_children = {
            qn("w:rPr"), qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr"),
            qn("w:noBreakHyphen"), qn("w:softHyphen"), qn("w:lastRenderedPageBreak"),
        }
        if any(child.tag not in allowed_children for run in runs for child in run._r):
            raise ValueError("DOCX paragraph contains complex run content that cannot be transformed safely.")
        if not runs:
            raise ValueError("DOCX paragraph has no editable runs.")

        bounds = []
        offset = 0
        for run in runs:
            end = offset + len(run.text)
            bounds.append((offset, end))
            offset = end

        def run_at(position):
            for index, (start, end) in enumerate(bounds):
                if start <= position < end:
                    return index
            return len(runs) - 1

        distributed = [[] for _ in runs]
        matcher = SequenceMatcher(a=original, b=transformed, autojunk=True)
        for opcode, old_start, old_end, new_start, new_end in matcher.get_opcodes():
            if opcode == "equal":
                cursor = old_start
                while cursor < old_end:
                    index = run_at(cursor)
                    _, run_end = bounds[index]
                    next_cursor = min(old_end, run_end)
                    if next_cursor <= cursor:
                        next_cursor = old_end
                    new_segment_start = new_start + (cursor - old_start)
                    new_segment_end = new_start + (next_cursor - old_start)
                    distributed[index].append(transformed[new_segment_start:new_segment_end])
                    cursor = next_cursor
            elif opcode in {"replace", "insert"}:
                distributed[run_at(old_start)].append(transformed[new_start:new_end])

        for run, pieces in zip(runs, distributed):
            run.text = "".join(pieces)

    def transform_pdf_file(self, original_path, output_path, trace_id, decoy=False):
        try:
            import pymupdf
        except ImportError as error:
            raise ValueError("PDF transformation is unavailable because the safe redaction engine is missing.") from error

        document = pymupdf.open(str(original_path))
        try:
            if document.is_encrypted:
                raise ValueError("Encrypted PDFs cannot be transformed safely.")
            if not document.page_count:
                raise ValueError("Empty PDFs cannot be transformed safely.")
            if document.embfile_count() or document.get_toc():
                raise ValueError("PDF attachments or outline destinations cannot be preserved safely.")

            removed_values = []
            for page_number, page in enumerate(document):
                page_text = page.get_text("text", sort=True)
                if not page_text.strip():
                    raise ValueError("PDF pages without extractable text cannot be transformed safely.")
                if page.first_annot is not None or page.first_widget is not None:
                    raise ValueError("PDF annotations and form widgets cannot be transformed safely.")

                substitutions = self._pdf_sensitive_substitutions(page_text, decoy)
                redactions = {}
                for original_value, replacement in substitutions:
                    rectangles = page.search_for(original_value)
                    if not rectangles:
                        raise ValueError("A sensitive PDF value could not be located for permanent redaction.")
                    for rectangle in rectangles:
                        key = tuple(round(float(coordinate), 2) for coordinate in rectangle)
                        redactions.setdefault(key, (rectangle, replacement, original_value))

                for rectangle, replacement, original_value in redactions.values():
                    insertion_rectangle, font_size = self._pdf_replacement_geometry(
                        page, rectangle, replacement
                    )
                    page.add_redact_annot(
                        insertion_rectangle,
                        text=replacement,
                        fontname="helv",
                        fontsize=font_size,
                        fill=(1, 1, 1),
                        text_color=(0, 0, 0),
                        cross_out=False,
                    )
                    removed_values.append((page_number, original_value))

                if redactions:
                    # Remove text and pixel content beneath each mask. This
                    # prevents an OCR layer from hiding sensitive image pixels.
                    page.apply_redactions(images=2, graphics=0, text=0)

            last_page = document[-1]
            marker = f"ADCS TRACE ID: {trace_id} | RESPONSE: {'DECOY' if decoy else 'MODIFIED'}"
            last_page.insert_text(
                (36, max(18, last_page.rect.height - 18)),
                marker,
                fontname="helv",
                fontsize=6,
                color=(0.15, 0.15, 0.15),
            )
            document.set_metadata({})
            document.save(str(output_path), garbage=4, deflate=True, clean=True)
        finally:
            document.close()

        # Reopen the actual output and verify page geometry, trace marker, and
        # that values we masked are no longer searchable in the saved file.
        with pymupdf.open(str(output_path)) as generated:
            if not generated.page_count:
                raise ValueError("The transformed PDF has no pages.")
            if generated.page_count != page_number + 1:
                raise ValueError("The transformed PDF page count changed unexpectedly.")
            extracted = "\n".join(page.get_text("text") for page in generated)
            if marker not in extracted:
                raise ValueError("The transformed PDF trace marker could not be verified.")
            for source_page, original_value in removed_values:
                if generated[source_page].search_for(original_value):
                    raise ValueError("Sensitive PDF text remains after redaction.")

    def _pdf_sensitive_substitutions(self, content, decoy):
        substitutions = []
        email_pattern = r"(?i)[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"
        for match in re.finditer(email_pattern, content):
            substitutions.append((match.group(0), self._transform_field("email", match.group(0), decoy)))

        for match in _LABELED_SENSITIVE_VALUE_RE.finditer(content):
            original_value = match.group(3)
            substitutions.append((
                original_value,
                self._transform_field(match.group(1), original_value, decoy),
            ))

        # Keep order but deduplicate repeated discovery of an email address.
        unique = {}
        for original_value, replacement in substitutions:
            unique.setdefault(original_value, replacement)
        return list(unique.items())

    @staticmethod
    def _pdf_replacement_geometry(page, rectangle, replacement):
        words = page.get_text("words")
        center_y = (rectangle.y0 + rectangle.y1) / 2
        next_words = [
            word for word in words
            if word[0] >= rectangle.x1 - 0.5
            and abs(((word[1] + word[3]) / 2) - center_y) <= max(2.0, rectangle.height * 0.6)
        ]
        next_x = min((word[0] for word in next_words), default=page.rect.x1 - 4)
        available_width = max(0.0, min(next_x - rectangle.x0 - 1.5, page.rect.x1 - rectangle.x0 - 4))
        required_width = max(rectangle.width, len(replacement) * 3.5)
        right = min(page.rect.x1 - 2, max(rectangle.x1 + 1, min(rectangle.x0 + required_width, next_x - 1.5)))
        expanded = type(rectangle)(rectangle.x0 - 0.4, rectangle.y0 - 0.4, right, rectangle.y1 + 0.4)
        font_size = min(
            8.0,
            expanded.height * 0.75,
            available_width / max(1.0, len(replacement) * 0.56),
        )
        if available_width < 8 or expanded.height < 4 or font_size < 4:
            raise ValueError("PDF page has insufficient space for a safe replacement value.")
        return expanded, font_size

    def _transform_document_text(self, content, decoy):
        transformed = content
        if not decoy:
            transformed = re.sub(r"(?i)([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})", "[REDACTED]", transformed)
            transformed = _LABELED_SENSITIVE_VALUE_RE.sub(
                lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]",
                transformed,
            )
            # Do not treat every long number as sensitive: years, invoice IDs,
            # quantities, and other ordinary values must remain useful. Numeric
            # secrets are masked only when tied to an explicit sensitive label.
            return transformed

        transformed = re.sub(
            r"(?i)([\w.+-]+)@([\w.-]+\.[A-Za-z]{2,})",
            lambda _: f"employee{secrets.randbelow(9000) + 1000}@example.invalid",
            transformed,
        )
        transformed = _LABELED_SENSITIVE_VALUE_RE.sub(
            lambda match: (
                f"{match.group(1)}{match.group(2)}"
                f"{self._transform_field(match.group(1), match.group(3), decoy=True)}"
            ),
            transformed,
        )
        return transformed


    # ========================================================
    # GENERIC FILE - MODIFIED
    # ========================================================

    def modify_generic_file(
        self,
        original_path,
        output_path,
        trace_id
    ):

        raise ValueError(f"No safe format-preserving MODIFIED transform is registered for {original_path.suffix}.")

        # For unsupported binary formats we do not attempt
        # destructive byte-level modification.

        # Instead create a text representation describing
        # that the response has been modified.

        output_path = output_path.with_suffix(
            ".txt"
        )


        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                "ADCS MODIFIED CONTENT\n"
            )

            file.write(
                "========================================\n"
            )

            file.write(
                "Original File: "
                + original_path.name
                + "\n"
            )

            file.write(
                "Trace ID: "
                + trace_id
                + "\n"
            )

            file.write(
                "Response Mode: MODIFIED\n"
            )

            file.write(
                "Generated At: "
                + datetime.now().isoformat()
                + "\n"
            )

            file.write(
                "========================================\n"
            )

            file.write(
                "The original binary content has not been "
                "directly modified by the prototype.\n"
            )


    # ========================================================
    # GENERIC FILE - DECOY
    # ========================================================

    def generate_generic_decoy(
        self,
        original_path,
        output_path,
        trace_id
    ):

        raise ValueError(f"No safe format-preserving DECOY transform is registered for {original_path.suffix}.")

        output_path = output_path.with_suffix(
            ".txt"
        )


        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                "ADCS DECOY CONTENT\n"
            )

            file.write(
                "========================================\n"
            )

            file.write(
                "Original File: "
                + original_path.name
                + "\n"
            )

            file.write(
                "Trace ID: "
                + trace_id
                + "\n"
            )

            file.write(
                "Response Mode: DECOY\n"
            )

            file.write(
                "Generated At: "
                + datetime.now().isoformat()
                + "\n"
            )

            file.write(
                "========================================\n"
            )

            file.write(
                "This is dynamically generated deceptive "
                "content.\n"
            )

            file.write(
                "Prototype trace marker: "
                + trace_id
                + "\n"
            )
