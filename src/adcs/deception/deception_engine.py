from pathlib import Path
from uuid import uuid4


class DeceptionEngine:

    def __init__(self, decoy_folder="data/decoys"):

        self.decoy_folder = Path(
            decoy_folder
        )

        self.decoy_folder.mkdir(
            parents=True,
            exist_ok=True
        )

    def generate_modified_file(
        self,
        original_file
    ):

        original_path = Path(
            original_file
        )

        trace_id = self.create_trace_id()

        modified_filename = (
            original_path.stem
            + "_MODIFIED_"
            + trace_id
            + original_path.suffix
        )

        modified_path = (
            self.decoy_folder
            / modified_filename
        )

        if original_path.suffix.lower() == ".txt":

            self.create_modified_text(
                original_path,
                modified_path,
                trace_id
            )

        else:

            self.create_generic_modified_file(
                original_path,
                modified_path,
                trace_id
            )

        return modified_path, trace_id

    def generate_decoy(
        self,
        original_file
    ):

        original_path = Path(
            original_file
        )

        trace_id = self.create_trace_id()

        decoy_filename = (
            original_path.stem
            + "_DECOY_"
            + trace_id
            + original_path.suffix
        )

        decoy_path = (
            self.decoy_folder
            / decoy_filename
        )

        if original_path.suffix.lower() == ".txt":

            self.create_decoy_text(
                original_path,
                decoy_path,
                trace_id
            )

        else:

            self.create_generic_decoy(
                original_path,
                decoy_path,
                trace_id
            )

        return decoy_path, trace_id

    def create_trace_id(self):

        return (
            "ADCS-"
            + uuid4().hex[:12].upper()
        )

    def create_modified_text(
        self,
        original_path,
        modified_path,
        trace_id
    ):

        original_content = original_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        lines = original_content.splitlines()

        modified_lines = []

        modified_lines.append(
            "ADCS MODIFIED DOCUMENT"
        )

        modified_lines.append(
            "Trace ID: "
            + trace_id
        )

        modified_lines.append("")

        for line in lines:

            if line.strip() == "":

                modified_lines.append("")

            else:

                modified_lines.append(
                    self.mask_sensitive_data(
                        line
                    )
                )

        modified_path.write_text(
            "\n".join(modified_lines),
            encoding="utf-8"
        )

    def create_decoy_text(
        self,
        original_path,
        decoy_path,
        trace_id
    ):

        original_content = original_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        lines = original_content.splitlines()

        decoy_lines = []

        decoy_lines.append(
            "ADCS CONTROLLED DOCUMENT"
        )

        decoy_lines.append(
            "Trace ID: "
            + trace_id
        )

        decoy_lines.append("")

        for line in lines:

            if line.strip() == "":

                decoy_lines.append("")

            else:

                words = line.split()

                fake_words = []

                for word in words:

                    if len(word) > 6:

                        fake_words.append(
                            self.generate_fake_value()
                        )

                    else:

                        fake_words.append(
                            word
                        )

                decoy_lines.append(
                    " ".join(fake_words)
                )

        decoy_path.write_text(
            "\n".join(decoy_lines),
            encoding="utf-8"
        )

    def create_generic_modified_file(
        self,
        original_path,
        modified_path,
        trace_id
    ):

        content = (
            "ADCS MODIFIED FILE\n"
            "Trace ID: "
            + trace_id
            + "\n"
            "Original File Type: "
            + original_path.suffix
            + "\n"
            "Sensitive information has been restricted."
        )

        modified_path.write_text(
            content,
            encoding="utf-8"
        )

    def create_generic_decoy(
        self,
        original_path,
        decoy_path,
        trace_id
    ):

        content = (
            "ADCS DECOY FILE\n"
            "Trace ID: "
            + trace_id
            + "\n"
            "Simulated File Type: "
            + original_path.suffix
            + "\n"
            "This document contains simulated information."
        )

        decoy_path.write_text(
            content,
            encoding="utf-8"
        )

    def mask_sensitive_data(
        self,
        line
    ):

        words = line.split()

        modified_words = []

        for word in words:

            if len(word) > 4:

                modified_words.append(
                    "[REDACTED]"
                )

            else:

                modified_words.append(
                    word
                )

        return " ".join(
            modified_words
        )

    def generate_fake_value(self):

        fake_values = [
            "SIMULATED",
            "REDACTED",
            "PLACEHOLDER",
            "TEST-DATA",
            "UNAVAILABLE"
        ]

        index = uuid4().int % len(
            fake_values
        )

        return fake_values[index]