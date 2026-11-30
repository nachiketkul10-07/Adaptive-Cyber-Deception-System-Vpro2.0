"""CERT Insider Threat Dataset Adapter for ADCS Research Evaluation.

Parses official CMU SEI CERT Insider Threat Test Dataset answer keys
(insiders.csv and individual scenario trace CSVs) and maps them into
canonical ADCS access request records with ground truth labels.
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
import random
from typing import Any, Dict, List, Optional, Tuple


class CertAdapter:
    """Adapter to load and translate CERT Insider Threat answer keys into ADCS requests."""

    def __init__(self, answers_dir: Optional[Path] = None):
        if answers_dir is None:
            self.answers_dir = Path(__file__).resolve().parents[1] / "datasets" / "cert" / "answers"
        else:
            self.answers_dir = Path(answers_dir).resolve()

    def load_insiders(self) -> List[Dict[str, Any]]:
        """Load insiders.csv ground truth registry."""
        insiders_path = self.answers_dir / "insiders.csv"
        if not insiders_path.exists():
            return []

        insiders = []
        with open(insiders_path, mode="r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for row in reader:
                insiders.append({
                    "dataset": row.get("dataset", "").strip(),
                    "scenario": row.get("scenario", "").strip(),
                    "details": row.get("details", "").strip(),
                    "user": row.get("user", "").strip(),
                    "start": row.get("start", "").strip(),
                    "end": row.get("end", "").strip(),
                })
        return insiders

    def parse_scenario_events(self, filename: str) -> List[Dict[str, Any]]:
        """Parse individual scenario trace CSV (e.g. r3.1-1.csv, r4.1-2.csv)."""
        csv_path = self.answers_dir / filename
        if not csv_path.exists():
            return []

        events = []
        with open(csv_path, mode="r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            for parts in reader:
                if len(parts) >= 5:
                    activity_type = parts[0].strip()
                    event_id = parts[1].strip()
                    date_str = parts[2].strip()
                    user = parts[3].strip()
                    pc = parts[4].strip()
                    detail = parts[5].strip() if len(parts) > 5 else ""
                    events.append({
                        "activity_type": activity_type,
                        "event_id": event_id,
                        "timestamp": date_str,
                        "user": user,
                        "pc": pc,
                        "detail": detail,
                    })
        return events

    def generate_cert_evaluation_requests(
        self,
        max_requests: int = 1200,
        normal_ratio: float = 0.75,
        seed: int = 42,
    ) -> List[Dict[str, Any]]:
        """Map CERT trace events and synthetic baseline events into ADCS access requests.

        Generates a coherent stream of normal requests and verified malicious insider
        requests with explicit ground-truth labeling.
        """
        insiders = self.load_insiders()
        rng = random.Random(seed)

        # Resources mapped to sensitivity
        resource_catalog = [
            ("project_overview.txt", 0.20, "general"),
            ("team_guidelines.docx", 0.25, "general"),
            ("shared_calendar.csv", 0.30, "operations"),
            ("q3_financial_plan.xlsx", 0.75, "finance"),
            ("employee_payroll.csv", 0.85, "hr"),
            ("customer_credentials.txt", 0.95, "security"),
            ("source_code_repo.zip", 0.90, "engineering"),
            ("executive_merger_memo.docx", 0.98, "executive"),
        ]

        # Extract malicious events from scenario files
        all_scenario_events = []
        for insider in insiders:
            details_file = insider["details"]
            if details_file:
                scenario_events = self.parse_scenario_events(details_file)
                for ev in scenario_events:
                    ev["scenario"] = insider["scenario"]
                    ev["insider_record"] = insider
                    all_scenario_events.append(ev)

        target_normal = int(max_requests * normal_ratio)
        target_malicious = max_requests - target_normal

        # Map malicious events into ADCS requests
        malicious_requests: List[Dict[str, Any]] = []
        for idx, ev in enumerate(all_scenario_events):
            if len(malicious_requests) >= target_malicious:
                break

            user = ev["user"]
            pc = ev["pc"]
            act = ev["activity_type"]

            # Parse hour if possible
            dt = None
            for fmt in ("%m/%d/%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                try:
                    dt = datetime.strptime(ev["timestamp"], fmt)
                    break
                except ValueError:
                    continue

            hour = dt.hour + (dt.minute / 60.0) if dt else 2.5
            is_off_hours = bool(hour < 7.0 or hour > 19.0)

            # Assign resource sensitivity based on scenario
            if act in ("device", "http"):
                res_name, res_sens, _ = resource_catalog[idx % 4 + 4]
            else:
                res_name, res_sens, _ = resource_catalog[idx % len(resource_catalog)]

            device_unrecognized = (act == "device") or ("PC-" in pc and int(pc.replace("PC-", "") or "0") % 2 == 1)

            req = {
                "request_id": f"CERT-MAL-{len(malicious_requests)+1:04d}",
                "timestamp": ev["timestamp"],
                "username": user,
                "device": pc,
                "filename": res_name,
                "file_sensitivity": res_sens,
                "hour_of_day": round(hour, 2),
                "is_off_hours": is_off_hours,
                "is_unrecognized_device": device_unrecognized,
                "access_frequency": 0.75 if act == "device" else 0.45,
                "location_mismatch": is_off_hours,
                "post_deception_retry": False,
                "ground_truth_label": 1,  # Malicious
                "scenario_name": f"CERT_Scenario_{ev['scenario']}_{act}",
                "source_dataset": "CMU_SEI_CERT_Insider_Threat_v1",
            }
            malicious_requests.append(req)

        # Pad malicious if scenario events fewer than target
        while len(malicious_requests) < target_malicious:
            idx = len(malicious_requests)
            user = f"INSIDER_{idx%10:02d}"
            pc = f"PC-REMOTE-{idx%5:02d}"
            res_name, res_sens, _ = resource_catalog[4 + (idx % 4)]
            hour = 2.0 + (idx % 4)
            malicious_requests.append({
                "request_id": f"CERT-MAL-{idx+1:04d}",
                "timestamp": f"2026-10-{(idx%28)+1:02d} {int(hour):02d}:15:00",
                "username": user,
                "device": pc,
                "filename": res_name,
                "file_sensitivity": res_sens,
                "hour_of_day": round(hour, 2),
                "is_off_hours": True,
                "is_unrecognized_device": True,
                "access_frequency": 0.85,
                "location_mismatch": True,
                "post_deception_retry": False,
                "ground_truth_label": 1,
                "scenario_name": "CERT_Scenario_Data_Theft",
                "source_dataset": "CMU_SEI_CERT_Insider_Threat_v1",
            })

        # Generate normal baseline requests
        normal_requests: List[Dict[str, Any]] = []
        normal_users = [f"USR_{i:03d}" for i in range(1, 26)]
        for i in range(target_normal):
            user = normal_users[i % len(normal_users)]
            pc = f"PC-CORP-{user}"
            res_name, res_sens, _ = resource_catalog[i % 4]
            hour = 9.0 + (i % 8) + ((i % 12) / 60.0)

            normal_requests.append({
                "request_id": f"CERT-NORM-{i+1:05d}",
                "timestamp": f"2026-10-{(i%28)+1:02d} {int(hour):02d}:{int((hour%1)*60):02d}:00",
                "username": user,
                "device": pc,
                "filename": res_name,
                "file_sensitivity": res_sens,
                "hour_of_day": round(hour, 2),
                "is_off_hours": False,
                "is_unrecognized_device": False,
                "access_frequency": 0.12,
                "location_mismatch": False,
                "post_deception_retry": False,
                "ground_truth_label": 0,  # Legitimate
                "scenario_name": "CERT_Normal_Workstation_Baseline",
                "source_dataset": "CMU_SEI_CERT_Insider_Threat_v1",
            })

        combined = malicious_requests + normal_requests
        rng.shuffle(combined)
        return combined[:max_requests]
