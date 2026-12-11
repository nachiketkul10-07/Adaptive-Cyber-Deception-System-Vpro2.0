import re


from adcs.deception.deception_engine import DeceptionEngine


class TraceMonitor:

    def __init__(self, trace_database):

        self.trace_database = trace_database

    def check_text(self, text):

        visible_ids = re.findall(
            # Accept legacy 48-bit markers already persisted in the project
            # database and current 128-bit markers. Match the complete token
            # so a long marker is never truncated to its legacy prefix.
            r"ADCS-(?:[A-F0-9]{32}|[A-F0-9]{12})\b",
            text.upper()
        )
        invisible_ids = DeceptionEngine.decode_invisible_traces(text)
        trace_ids = list(dict.fromkeys([*visible_ids, *invisible_ids]))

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
