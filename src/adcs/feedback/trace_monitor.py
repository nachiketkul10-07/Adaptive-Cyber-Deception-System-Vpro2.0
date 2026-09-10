import re


class TraceMonitor:

    def __init__(self, trace_database):

        self.trace_database = trace_database

    def check_text(self, text):

        trace_ids = re.findall(
            r"ADCS-[A-F0-9]{12}",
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