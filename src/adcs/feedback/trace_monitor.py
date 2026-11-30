import re


class TraceMonitor:

    def __init__(self, trace_database):

        self.trace_database = trace_database

    def check_text(self, text):

        trace_ids = re.findall(
            # Accept legacy 48-bit markers already persisted in the project
            # database and current 128-bit markers. Match the complete token
            # so a long marker is never truncated to its legacy prefix.
            r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b",
            text.upper()
        )

        results = []

        for trace_id in trace_ids:

            record = self.trace_database.find_trace(
                trace_id
            )

            if record is not None:

                results.append({
                    "trace_id": trace_id,
                    "detected": True,
                    "record": record
                })

        return results
