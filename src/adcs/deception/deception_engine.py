from pathlib import Path

from datetime import datetime

import csv
from difflib import SequenceMatcher
import random

import hashlib
import os
import re
import secrets
import shutil
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from adcs.storage.cloud_storage import get_decoy_storage

_LABELED_SENSITIVE_VALUE_RE = re.compile(
    r"(?i)(password|passcode|credential|secret|token|api_key|key|ssn|salary|income|compensation|payroll|pay|budget|revenue|balance|account|card|phone|email|address|private|confidential)"
    r"([ \t]*[:=][ \t]*)"
    r"(?:([^\s,;]+(?:,\d{2,4})+(?:\.\d+)?|[^\s,;]+))"
)


class DeceptionEngine:

    def __init__(
        self,
        decoy_folder=None,
        storage=None,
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
        self.storage = storage

    @staticmethod
    def decode_invisible_traces(text: str) -> list[str]:
        """Decode any zero-width steganographic ADCS trace IDs from text."""
        found: list[str] = []
        for match in re.finditer(r"\u200d([\u200b\u200c]+)\u200d", text):
            bits = "".join("0" if ch == "\u200b" else "1" for ch in match.group(1))
            if len(bits) % 8 != 0:
                continue
            try:
                decoded = bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8)).decode("utf-8")
            except (UnicodeDecodeError, ValueError):
                continue
            if re.fullmatch(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})", decoded.upper()):
                found.append(decoded.upper())
        return found

    @classmethod
    def extract_trace_ids_from_bytes(cls, filename: str, raw_bytes: bytes) -> list[str]:
        """Extract visible or invisible metadata/steganographic ADCS trace IDs from any supported file."""
        import io

        suffix = Path(filename).suffix.lower()
        found: list[str] = []
        if suffix == ".pdf":
            try:
                import pymupdf
                with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
                    meta_text = " ".join(str(v) for v in (doc.metadata or {}).values() if v)
                    found.extend(re.findall(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b", meta_text.upper()))
                    for page in doc:
                        found.extend(re.findall(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b", page.get_text().upper()))
            except Exception:
                pass
        elif suffix == ".docx":
            try:
                from docx import Document
                doc = Document(io.BytesIO(raw_bytes))
                props = doc.core_properties
                meta_text = f"{props.comments or ''} {props.identifier or ''} {props.keywords or ''}"
                found.extend(re.findall(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b", meta_text.upper()))
            except Exception:
                pass
        elif suffix == ".xlsx":
            try:
                wb = load_workbook(io.BytesIO(raw_bytes), read_only=True)
                props = wb.properties
                meta_text = f"{props.keywords or ''} {props.identifier or ''} {props.description or ''}"
                found.extend(re.findall(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b", meta_text.upper()))
                wb.close()
            except Exception:
                pass

        text = raw_bytes.decode("utf-8", errors="ignore")
        found.extend(cls.decode_invisible_traces(text))
        found.extend(re.findall(r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b", text.upper()))
        # Preserve order while deduplicating
        return list(dict.fromkeys(found))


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
    ):

        original_path = Path(
            original_file
        )

        extension = original_path.suffix

        original_name = original_path.stem
        artifact_token = secrets.token_hex(8).upper()

        new_name = f"{original_name}_{artifact_token}{extension}"

        return self.decoy_folder / new_name

    def cached_decoy_path(self, original_file, cache_key):
        if not re.fullmatch(r"[a-f0-9]{64}", cache_key):
            raise ValueError("A valid stable-decoy cache key is required.")
        cache_folder = self.decoy_folder / "stable"
        cache_folder.mkdir(parents=True, exist_ok=True)
        return cache_folder / f"{cache_key}{Path(original_file).suffix.lower()}"

    @staticmethod
    def persist_cached_decoy(generated_path, cached_path):
        cached_path = Path(cached_path)
        cached_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = cached_path.with_name(
            f".{cached_path.name}.{secrets.token_hex(8)}.tmp"
        )
        try:
            shutil.copyfile(generated_path, temporary_path)
            os.replace(temporary_path, cached_path)
        finally:
            temporary_path.unlink(missing_ok=True)

    def copy_cached_decoy_for_delivery(self, cached_path, original_file):
        delivery_path = self.create_output_path(original_file)
        try:
            shutil.copyfile(cached_path, delivery_path)
        except BaseException:
            delivery_path.unlink(missing_ok=True)
            raise
        return delivery_path

    @staticmethod
    def replace_delivery_with_cached(delivery_path, cached_path):
        delivery_path = Path(delivery_path)
        temporary_path = delivery_path.with_name(
            f".{delivery_path.name}.{secrets.token_hex(8)}.tmp"
        )
        try:
            shutil.copyfile(cached_path, temporary_path)
            os.replace(temporary_path, delivery_path)
        finally:
            temporary_path.unlink(missing_ok=True)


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


        self._sync_to_cloud_storage(output_path)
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


        self._sync_to_cloud_storage(output_path)
        return output_path, trace_id

    def _sync_to_cloud_storage(self, output_path: Path) -> str | None:
        """Replicate generated artifacts to S3/GCS when distributed storage is configured."""
        storage = self.storage
        if storage is None:
            import os
            if os.environ.get("ADCS_STORAGE_BACKEND", "local").strip().lower() in {"s3", "gcs"}:
                storage = get_decoy_storage(self.decoy_folder)
        if storage is not None and output_path.exists():
            return storage.store_file(output_path, output_path.name)
        return None


    @staticmethod
    def _synthesize_plain_text_variant(content: str, decoy: bool = False) -> str:
        """Produce a natural-looking modified/decoy variant for plain prose without numbers or key=value pairs."""
        replacements = [
            (r"\bQ[1-4]\b", lambda _m: f"Q{secrets.randbelow(4) + 1}"),
            (r"\b20\d{2}\b", lambda _m: str(2024 + secrets.randbelow(4))),
            (r"\b(internal|confidential|restricted|production|harmless|primary)\b",
             lambda m: "archived" if not decoy else "staging"),
            (r"\b(project|budget|roadmap|summary|report|fixture|memo)\b",
             lambda m: f"{m.group(1)}-draft" if not decoy else f"{m.group(1)}-sandbox"),
        ]
        variant = content
        for pattern, fn in replacements:
            variant = re.sub(pattern, fn, variant, flags=re.IGNORECASE)
        if variant.strip() == content.strip():
            # Ensure even arbitrary single-line text is never leaked verbatim
            words = content.split()
            if len(words) > 2:
                words[1] = f"{words[1]}-rev{secrets.randbelow(8) + 2}"
                variant = " ".join(words) + ("\n" if content.endswith("\n") else "")
            else:
                variant = f"{content.rstrip()} (rev-{secrets.randbelow(90) + 10})\n"
        return variant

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
        if modified_content.strip() == content.strip() and content.strip():
            modified_content = self._synthesize_plain_text_variant(content, decoy=False)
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
        if re.search(r"\b(salary|income|budget|revenue|payroll)\b", decoy_content, re.IGNORECASE):
            decoy_content = re.sub(
                r"\b([2-9]\d{4,6})\b",
                lambda m: str(secrets.randbelow(135001) + 45000) if int(m.group(1)) != 2026 else m.group(1),
                decoy_content,
            )

        if decoy_content.strip() == content.strip() and content.strip():
            decoy_content = self._synthesize_plain_text_variant(content, decoy=True)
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
            worksheet_rows = list(
                worksheet.iter_rows(min_row=2, max_row=max_row, max_col=max_column)
            )
            original_rows = [
                [cell.value for cell in row]
                for row in worksheet_rows
            ]
            transformed_rows = [
                list(original_row)
                for original_row in original_rows
            ]
            for row_index, row in enumerate(worksheet_rows):
                for column_index, cell in enumerate(row):
                    if cell.value is None:
                        continue
                    if isinstance(cell.value, str) and cell.value.startswith("="):
                        raise ValueError("XLSX formulas cannot be transformed safely.")
                    header = headers[cell.column - 1] if cell.column <= len(headers) else ""
                    if self._is_sensitive_field(header):
                        transformed_rows[row_index][column_index] = self._transform_field(
                            header,
                            cell.value,
                            decoy,
                        )
                    elif isinstance(cell.value, str):
                        transformed_rows[row_index][column_index] = self._transform_document_text(
                            cell.value,
                            decoy,
                        )

            if decoy:
                self._apply_role_salary_order(headers, original_rows, transformed_rows)
            for row_index, row in enumerate(worksheet_rows):
                for column_index, cell in enumerate(row):
                    cell.value = transformed_rows[row_index][column_index]

        # Remove source identity/content metadata that is not needed in the
        # transformed response.
        for property_name in (
            "creator", "lastModifiedBy", "title", "subject", "description",
            "language", "category", "contentStatus", "version",
        ):
            setattr(workbook.properties, property_name, "")
        workbook.properties.keywords = ""
        workbook.properties.identifier = ""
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
        return bool(
            re.search(
                r"password|credential|secret|token|ssn|salary|income|budget|revenue|balance|account|card|email|phone|address|private|confidential",
                str(field_name),
                re.IGNORECASE,
            )
            or DeceptionEngine._is_salary_field_name(field_name)
        )

    @staticmethod
    def _is_salary_field_name(field_name):
        tokens = set(re.findall(r"[a-z0-9]+", str(field_name).casefold()))
        return bool(tokens.intersection({"salary", "income", "compensation", "pay", "payroll"}))

    @staticmethod
    def _role_column_index(headers):
        role_headers = {
            "role",
            "jobrole",
            "jobtitle",
            "position",
            "positiontitle",
            "designation",
            "occupation",
            "title",
        }
        for index, header in enumerate(headers):
            normalized = re.sub(r"[^a-z0-9]", "", str(header).casefold())
            if normalized in role_headers:
                return index
        return None

    @staticmethod
    def _salary_column_indices(headers):
        return [
            index
            for index, header in enumerate(headers)
            if DeceptionEngine._is_salary_field_name(header)
        ]

    @staticmethod
    def _role_seniority(role):
        role_text = str(role).strip().casefold()

        # Executive and management hierarchy. These checks intentionally use
        # title words rather than the original company or department names.
        if re.search(r"\b(?:chief\s+executive\s+officer|ceo|president)\b", role_text):
            return 100
        if re.search(r"\b(?:chief\s+(?:financial|technology|operating|information|people|security)\s+officer)\b", role_text):
            return 90
        if re.search(r"\bc[- ]?(?:suite|level)\b", role_text):
            return 90
        if re.search(r"\bexecutive\s+vice\s+president\b", role_text):
            return 85
        if re.search(r"\bsenior\s+vice\s+president\b|\bsvp\b", role_text):
            return 80
        if re.search(r"\bvice\s+president\b|\bvp\b", role_text):
            return 70
        if re.search(r"\bdirector\b|\bhead\s+of\b", role_text):
            return 60
        if re.search(r"\bmanager\b|\bsupervisor\b", role_text):
            return 50
        if re.search(r"\b(?:principal|staff\s+(?:engineer|lead|architect)|team\s+lead|lead)\b", role_text):
            return 40
        if re.search(r"\bsenior\b", role_text):
            return 30

        match = re.search(
            r"\b(?:sde|software(?:\s+development)?\s+engineer|engineer|developer)"
            r"[\s-]*(?:level[\s-]*)?(?P<level>VIII|VII|VI|V|IV|III|II|I|[1-9])"
            r"(?:st|nd|rd|th)?\b",
            str(role),
            re.IGNORECASE,
        )
        if match is None:
            return 0
        level = match.group("level").upper()
        if level.isdigit():
            return 10 + int(level)
        engineer_level = {
            "I": 1,
            "II": 2,
            "III": 3,
            "IV": 4,
            "V": 5,
            "VI": 6,
            "VII": 7,
            "VIII": 8,
        }[level]
        return 10 + engineer_level

    @staticmethod
    def _numeric_salary(value):
        match = re.search(r"(\d[\d,]*(?:\.\d+)?)", str(value).strip())
        if match is None:
            return None
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            return None

    @staticmethod
    def _format_salary_like(template, amount):
        raw = str(template).strip()
        match = re.search(r"\d[\d,]*(?:\.\d+)?", raw)
        if match is None:
            return str(amount)
        original_number = match.group(0)
        if "." in original_number:
            decimals = len(original_number.rsplit(".", 1)[1])
            formatted = f"{amount:,.{decimals}f}" if "," in original_number else f"{amount:.{decimals}f}"
        else:
            rounded = int(round(amount))
            formatted = f"{rounded:,}" if "," in original_number else str(rounded)
        return f"{raw[:match.start()]}{formatted}{raw[match.end():]}"

    @classmethod
    def _apply_role_salary_order(cls, headers, original_rows, transformed_rows):
        role_index = cls._role_column_index(headers)
        salary_indices = cls._salary_column_indices(headers)
        if role_index is None or not salary_indices:
            return

        for salary_index in salary_indices:
            entries = []
            for row_index, original_row in enumerate(original_rows):
                seniority = cls._role_seniority(original_row[role_index])
                original_salary = cls._numeric_salary(original_row[salary_index])
                transformed_salary = cls._numeric_salary(transformed_rows[row_index][salary_index])
                if seniority is None or original_salary is None or transformed_salary is None:
                    continue
                entries.append((seniority, original_salary, row_index, transformed_salary))

            entries.sort(key=lambda entry: (entry[0], entry[1], entry[2]))
            previous_salary = None
            for _, _, row_index, transformed_salary in entries:
                original_value = original_rows[row_index][salary_index]
                template = str(original_value)
                has_decimal = "." in template
                minimum_step = 0.01 if has_decimal else 100.0
                if previous_salary is not None and transformed_salary <= previous_salary:
                    transformed_salary = previous_salary + minimum_step
                transformed_rows[row_index][salary_index] = cls._format_salary_like(
                    original_value,
                    transformed_salary,
                )
                previous_salary = cls._numeric_salary(transformed_rows[row_index][salary_index])

    def _transform_field(self, field_name, value, decoy):
        if not self._is_sensitive_field(field_name) or value in (None, ""):
            return value
        raw_str = str(value).strip()
        key = str(field_name).casefold()
        if "email" in key:
            aliases = ("m.vance", "e.rostova", "d.mercer", "s.alvarez", "p.nair", "k.thorne")
            alias = secrets.choice(aliases)
            suffix = secrets.randbelow(90) + 10
            if not decoy and "@" in raw_str:
                domain = raw_str.split("@", 1)[1]
                candidate = f"{alias}{suffix}@{domain}"
                return candidate if candidate.casefold() != raw_str.casefold() else f"{alias}{suffix + 1}@{domain}"
            return f"{alias}{suffix}@corp-internal.net"
        if self._is_salary_field_name(key) or any(
            part in key for part in ("amount", "budget", "revenue", "balance")
        ):
            numeric_match = re.search(r"(\d[\d,]*(?:\.\d+)?)", raw_str)
            if numeric_match:
                base_val = float(numeric_match.group(1).replace(",", ""))
                if not decoy:
                    # Subtle realistic perturbation (+/- 8% to 18%) for MODIFIED mode
                    factor = (secrets.randbelow(11) + 8) / 100.0
                    sign = -1 if secrets.randbelow(2) == 0 else 1
                    new_val = max(1000.0, round(base_val * (1.0 + sign * factor), -2))
                else:
                    # Larger decoy shift (+/- 22% to 45%) for DECOY mode
                    factor = (secrets.randbelow(24) + 22) / 100.0
                    sign = -1 if secrets.randbelow(2) == 0 else 1
                    new_val = max(1000.0, round(base_val * (1.0 + sign * factor), -2))
                if int(new_val) == int(base_val):
                    new_val += 2500.0
                if "." in numeric_match.group(1):
                    formatted = f"{new_val:,.2f}" if "," in numeric_match.group(1) else f"{new_val:.2f}"
                else:
                    formatted = f"{int(new_val):,}" if "," in numeric_match.group(1) else str(int(new_val))
                return f"${formatted}" if raw_str.startswith("$") else formatted
            new_amount = secrets.randbelow(180000) + 45000
            return f"${new_amount:,}" if raw_str.startswith("$") else str(new_amount)
        if any(part in key for part in ("account", "card", "phone", "ssn")):
            mutated = "".join(str(secrets.randbelow(10)) if ch.isdigit() else ch for ch in raw_str)
            if mutated == raw_str and any(ch.isdigit() for ch in raw_str):
                mutated = re.sub(r"\d", lambda m: str((int(m.group(0)) + 3) % 10), raw_str, count=2)
            return mutated
        if any(part in key for part in ("password", "credential", "token", "secret")):
            return "Tr4p#" + secrets.token_urlsafe(8) if not decoy else "sk_live_" + secrets.token_hex(10)
        return self.create_fake_text_value(raw_str)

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
            rows = list(reader)

        original_rows = [
            [row.get(name) for name in fieldnames]
            for row in rows
        ]
        transformed_rows = [
            [
                self._transform_field(name, value, decoy)
                for name, value in zip(fieldnames, original_row)
            ]
            for original_row in original_rows
        ]
        if decoy:
            self._apply_role_salary_order(fieldnames, original_rows, transformed_rows)

        with open(output_path, "w", encoding="utf-8", newline="") as destination:
            writer = csv.DictWriter(destination, fieldnames=fieldnames, dialect=dialect, extrasaction="ignore")
            writer.writeheader()
            for transformed_row in transformed_rows:
                writer.writerow(dict(zip(fieldnames, transformed_row)))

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
        document.core_properties.comments = ""
        document.core_properties.identifier = ""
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
        rows = list(table.rows)
        headers = [cell.text for cell in table.rows[0].cells]
        body_rows = rows[1:]
        original_rows = [
            [cell.text for cell in row.cells]
            for row in body_rows
        ]
        role_original_rows = [list(row) for row in original_rows]
        transformed_rows = [list(row) for row in original_rows]
        salary_indices = self._salary_column_indices(headers)
        for row_index, row in enumerate(body_rows):
            for salary_index in salary_indices:
                cell = row.cells[salary_index]
                if (
                    cell._tc in visited_cells
                    or len(cell.paragraphs) != 1
                    or cell.tables
                    or any(
                        other._tc is cell._tc
                        for column_index, other in enumerate(row.cells)
                        if column_index != salary_index
                    )
                ):
                    role_original_rows[row_index][salary_index] = None

        for row_index, row in enumerate(rows):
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
                    transformed_rows[row_index - 1][index] = cell.text
                for nested_table in cell.tables:
                    self._transform_docx_table(nested_table, decoy, qn, visited_cells)

        if decoy:
            self._apply_role_salary_order(headers, role_original_rows, transformed_rows)
            for row_index, row in enumerate(body_rows):
                for salary_index in salary_indices:
                    cell = row.cells[salary_index]
                    replacement = transformed_rows[row_index][salary_index]
                    if replacement != cell.text and len(cell.paragraphs) == 1 and not cell.tables:
                        self._transform_docx_paragraph(
                            cell.paragraphs[0],
                            decoy,
                            qn,
                            replacement_value=replacement,
                        )

    def _transform_docx_paragraph(
        self,
        paragraph,
        decoy,
        qn,
        field_name=None,
        replacement_value=None,
    ):
        original = paragraph.text
        if replacement_value is not None:
            transformed = replacement_value
        elif field_name is not None:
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

            document.set_metadata({
                "keywords": "",
                "subject": "Corporate Document",
            })
            document.save(str(output_path), garbage=4, deflate=True, clean=True)
        finally:
            document.close()

        # Reopen the actual output and verify page geometry and
        # that values we masked are no longer searchable in the saved file.
        with pymupdf.open(str(output_path)) as generated:
            if not generated.page_count:
                raise ValueError("The transformed PDF has no pages.")
            if generated.page_count != page_number + 1:
                raise ValueError("The transformed PDF page count changed unexpectedly.")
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
        transformed = re.sub(
            r"(?i)([\w.+-]+)@([\w.-]+\.[A-Za-z]{2,})",
            lambda m: self._transform_field("email", m.group(0), decoy=decoy),
            transformed,
        )
        transformed = _LABELED_SENSITIVE_VALUE_RE.sub(
            lambda match: (
                f"{match.group(1)}{match.group(2)}"
                f"{self._transform_field(match.group(1), match.group(3), decoy=decoy)}"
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
