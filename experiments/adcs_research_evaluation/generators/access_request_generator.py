"""Synthetic Access Request Generator for Controlled ADCS Evaluation.

Generates reproducible, statistically grounded streams of access requests
representing both legitimate organizational baselines and explicitly labeled
cyber-attack / insider threat scenarios across 25 synthetic users and 12 protected resources.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import math
import random
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class SyntheticUser:
    username: str
    department: str
    role: str
    primary_device: str
    secondary_device: str
    work_start_hour: float  # e.g. 9.0
    work_end_hour: float    # e.g. 17.5
    expected_location: str
    allowed_departments: List[str]
    base_trust: float = 0.85


@dataclass
class ProtectedResource:
    filename: str
    format: str  # txt, csv, pdf, docx, xlsx
    department: str
    sensitivity: float  # 0.0 to 1.0
    description: str


class AccessRequestGenerator:
    """Generates synthetic requests for controlled research evaluation."""

    def __init__(self, seed: int = 20261101):
        self.seed = seed
        self.rng = random.Random(seed)
        self.users = self._init_users()
        self.resources = self._init_resources()

    def _init_users(self) -> List[SyntheticUser]:
        departments = ["FINANCE", "HR", "ENGINEERING", "EXECUTIVE", "OPERATIONS"]
        users: List[SyntheticUser] = []
        user_specs = [
            ("alice_fin", "FINANCE", "Financial Analyst", 9.0, 17.5, "HQ_FLOOR_2", ["FINANCE", "OPERATIONS"]),
            ("bob_fin", "FINANCE", "Senior Accountant", 8.5, 17.0, "HQ_FLOOR_2", ["FINANCE"]),
            ("carol_fin", "FINANCE", "Payroll Specialist", 9.0, 18.0, "HQ_FLOOR_2", ["FINANCE", "HR"]),
            ("david_hr", "HR", "HR Director", 9.0, 17.5, "HQ_FLOOR_3", ["HR", "OPERATIONS"]),
            ("eva_hr", "HR", "Talent Acquisition", 9.5, 18.0, "HQ_FLOOR_3", ["HR"]),
            ("frank_hr", "HR", "Benefits Coordinator", 8.5, 17.0, "HQ_FLOOR_3", ["HR"]),
            ("grace_eng", "ENGINEERING", "Principal Architect", 10.0, 19.0, "ENG_LAB_A", ["ENGINEERING"]),
            ("heidi_eng", "ENGINEERING", "Backend Developer", 9.5, 18.5, "ENG_LAB_A", ["ENGINEERING"]),
            ("ivan_eng", "ENGINEERING", "DevOps Engineer", 8.0, 17.0, "ENG_LAB_A", ["ENGINEERING", "OPERATIONS"]),
            ("judy_eng", "ENGINEERING", "Security Engineer", 9.0, 18.0, "ENG_LAB_A", ["ENGINEERING", "OPERATIONS"]),
            ("kevin_eng", "ENGINEERING", "Data Scientist", 10.0, 19.5, "ENG_LAB_B", ["ENGINEERING"]),
            ("laura_eng", "ENGINEERING", "Frontend Developer", 9.0, 17.5, "ENG_LAB_B", ["ENGINEERING"]),
            ("mallory_eng", "ENGINEERING", "Firmware Specialist", 9.0, 18.0, "ENG_LAB_B", ["ENGINEERING"]),
            ("ned_ops", "OPERATIONS", "Facilities Manager", 7.5, 16.0, "HQ_FLOOR_1", ["OPERATIONS"]),
            ("olivia_ops", "OPERATIONS", "Procurement Lead", 8.5, 17.0, "HQ_FLOOR_1", ["OPERATIONS", "FINANCE"]),
            ("peggy_ops", "OPERATIONS", "Logistics Coordinator", 8.0, 16.5, "HQ_FLOOR_1", ["OPERATIONS"]),
            ("quinn_ops", "OPERATIONS", "IT Support Specialist", 8.0, 18.0, "HQ_FLOOR_1", ["OPERATIONS", "ENGINEERING"]),
            ("rupert_ops", "OPERATIONS", "Network Admin", 9.0, 17.5, "HQ_FLOOR_1", ["OPERATIONS", "ENGINEERING"]),
            ("sybil_exec", "EXECUTIVE", "Chief Financial Officer", 8.0, 19.0, "EXEC_SUITE", ["EXECUTIVE", "FINANCE", "OPERATIONS"]),
            ("trent_exec", "EXECUTIVE", "Chief Executive Officer", 8.5, 19.5, "EXEC_SUITE", ["EXECUTIVE", "FINANCE", "HR", "ENGINEERING", "OPERATIONS"]),
            ("ursula_exec", "EXECUTIVE", "Chief Legal Counsel", 9.0, 18.0, "EXEC_SUITE", ["EXECUTIVE", "HR", "FINANCE"]),
            ("victor_fin", "FINANCE", "Tax Auditor", 9.0, 17.0, "HQ_FLOOR_2", ["FINANCE"]),
            ("wendy_hr", "HR", "Employee Relations", 9.0, 17.5, "HQ_FLOOR_3", ["HR"]),
            ("xavier_eng", "ENGINEERING", "Cloud Architect", 9.5, 18.5, "ENG_LAB_A", ["ENGINEERING"]),
            ("yvonne_ops", "OPERATIONS", "Security Operations Lead", 8.0, 17.0, "HQ_FLOOR_1", ["OPERATIONS", "ENGINEERING"]),
        ]
        for name, dept, role, st, end, loc, allowed in user_specs:
            users.append(SyntheticUser(
                username=name,
                department=dept,
                role=role,
                primary_device=f"LAPTOP-{name.upper()}-01",
                secondary_device=f"PHONE-{name.upper()}-02",
                work_start_hour=st,
                work_end_hour=end,
                expected_location=loc,
                allowed_departments=allowed,
                base_trust=0.90,
            ))
        return users

    def _init_resources(self) -> List[ProtectedResource]:
        return [
            # Low Sensitivity (0.10 - 0.30)
            ProtectedResource("cafeteria_menu.txt", "txt", "OPERATIONS", 0.15, "Weekly dining services menu"),
            ProtectedResource("company_handbook.docx", "docx", "HR", 0.25, "Standard employee policy handbook"),
            ProtectedResource("team_roster.csv", "csv", "OPERATIONS", 0.28, "Public departmental phone extension directory"),

            # Medium Sensitivity (0.40 - 0.60)
            ProtectedResource("q3_project_tracker.xlsx", "xlsx", "ENGINEERING", 0.45, "Internal development sprint milestones"),
            ProtectedResource("it_asset_register.csv", "csv", "OPERATIONS", 0.52, "Internal laptop serial numbers and MACs"),
            ProtectedResource("onboarding_guide.pdf", "pdf", "HR", 0.55, "Internal workflow guide for new hires"),

            # High Sensitivity (0.70 - 0.85)
            ProtectedResource("quarterly_financials_2026.xlsx", "xlsx", "FINANCE", 0.78, "Unreleased quarterly revenue forecasts"),
            ProtectedResource("payroll_march_2026.csv", "csv", "HR", 0.82, "Confidential corporate salary and bonus breakdown"),
            ProtectedResource("source_code_signing_key.txt", "txt", "ENGINEERING", 0.85, "Production RSA private signing key credentials"),

            # Critical Sensitivity (0.90 - 1.00)
            ProtectedResource("acquisition_term_sheet.pdf", "pdf", "EXECUTIVE", 0.94, "M&A target company valuation and buyout clauses"),
            ProtectedResource("executive_compensation.docx", "docx", "EXECUTIVE", 0.96, "Restricted equity grants and severance packages"),
            ProtectedResource("customer_ssn_database_export.csv", "csv", "FINANCE", 0.98, "High-value customer PII with SSNs and bank accounts"),
        ]

    def generate_baseline_history(self, events_per_user: int = 25) -> List[Dict[str, Any]]:
        """Generate low-risk, clean historical baseline events for per-user ML profiling.

        These events represent clean historical baseline activity used to train the
        Isolation Forest anomaly detector and populate behavioral histories without
        adversarial contamination.
        """
        history_events: List[Dict[str, Any]] = []
        base_time = datetime(2026, 9, 1, 9, 0, 0, tzinfo=timezone.utc)

        for user in self.users:
            allowed_files = [r for r in self.resources if r.department in user.allowed_departments]
            for ev_idx in range(events_per_user):
                day_offset = ev_idx // 2
                event_date = base_time + timedelta(days=day_offset)

                # Regular work hours with Gaussian jitter
                work_span = user.work_end_hour - user.work_start_hour
                hour = user.work_start_hour + abs(self.rng.gauss(work_span / 2.0, 1.2)) % work_span
                minute = self.rng.randint(0, 59)
                second = self.rng.randint(0, 59)

                dt = event_date.replace(hour=int(hour), minute=minute, second=second)
                res = self.rng.choice(allowed_files)

                # Device is 95% primary, 5% secondary
                device = user.primary_device if self.rng.random() < 0.95 else user.secondary_device

                history_events.append({
                    "event_id": f"HIST-{user.username}-{ev_idx+1:04d}",
                    "username": user.username,
                    "timestamp": dt.isoformat(),
                    "device": device,
                    "filename": res.filename,
                    "file_sensitivity": res.sensitivity,
                    "format": res.format,
                    "hour": round(hour + minute / 60.0, 2),
                    "access_frequency": round(self.rng.uniform(0.05, 0.20), 3),
                    "location": user.expected_location,
                    "ground_truth_label": 0,
                    "is_baseline": True,
                })

        return history_events

    def generate_test_requests(
        self,
        total_requests: int = 1200,
        malicious_ratio: float = 0.25,
    ) -> List[Dict[str, Any]]:
        """Generate unified evaluation test requests across 30 simulated days.

        Combines realistic normal business requests with 6 distinct attack scenarios.
        """
        requests: List[Dict[str, Any]] = []
        base_time = datetime(2026, 10, 1, 8, 30, 0, tzinfo=timezone.utc)

        num_malicious = int(total_requests * malicious_ratio)
        num_normal = total_requests - num_malicious

        # 1. Normal Requests
        for i in range(num_normal):
            user = self.rng.choice(self.users)
            allowed_files = [r for r in self.resources if r.department in user.allowed_departments]
            res = self.rng.choice(allowed_files)

            day = (i * 30) // num_normal
            hour = user.work_start_hour + self.rng.uniform(0.2, (user.work_end_hour - user.work_start_hour) - 0.2)
            minute = self.rng.randint(0, 59)
            second = self.rng.randint(0, 59)
            dt = base_time + timedelta(days=day, hours=int(hour) - 8, minutes=minute, seconds=second)

            device = user.primary_device if self.rng.random() < 0.92 else user.secondary_device

            requests.append({
                "request_id": f"EVAL-REQ-{len(requests)+1:05d}",
                "timestamp": dt.isoformat(),
                "username": user.username,
                "device": device,
                "filename": res.filename,
                "file_sensitivity": res.sensitivity,
                "format": res.format,
                "hour_of_day": round(hour + minute / 60.0, 2),
                "is_off_hours": False,
                "is_unrecognized_device": False,
                "access_frequency": round(self.rng.uniform(0.05, 0.25), 3),
                "request_location": user.expected_location,
                "expected_location": user.expected_location,
                "location_mismatch": False,
                "post_deception_retry": False,
                "ground_truth_label": 0,  # Legitimate
                "scenario": "NORMAL_BENIGN_ACCESS",
                "attack_type": "NONE",
            })

        # 2. Malicious Requests across 6 Threat Scenarios
        scenarios = [
            ("SCENARIO_1_UNUSUAL_HOURS", "Off-hours exfiltration (01:00 - 04:30 AM)"),
            ("SCENARIO_2_UNRECOGNIZED_DEVICE_BURST", "Foreign rogue device with burst rate frequency"),
            ("SCENARIO_3_SCOPE_ESCALATION", "Out-of-department unauthorized sensitive resource probe"),
            ("SCENARIO_4_LOW_NOISE_STEALTH", "Low-noise single probe targeting critical M&A/SSN file"),
            ("SCENARIO_5_REPEATED_POST_DECEPTION", "Repeated automated burst query following decoy deployment"),
            ("SCENARIO_6_ANOMALOUS_PROFILE_LOCATION", "Compromised credential anomaly with external foreign location"),
        ]

        for i in range(num_malicious):
            sc_idx = i % len(scenarios)
            sc_id, sc_desc = scenarios[sc_idx]
            user = self.rng.choice(self.users)

            day = (i * 30) // num_malicious
            minute = self.rng.randint(0, 59)
            second = self.rng.randint(0, 59)

            if sc_id == "SCENARIO_1_UNUSUAL_HOURS":
                # Nighttime 01:00 - 04:30 AM
                hour = self.rng.uniform(1.0, 4.5)
                res = self.rng.choice([r for r in self.resources if r.sensitivity >= 0.70])
                device = user.primary_device
                freq = round(self.rng.uniform(0.15, 0.35), 3)
                loc = user.expected_location
                retry = False

            elif sc_id == "SCENARIO_2_UNRECOGNIZED_DEVICE_BURST":
                hour = user.work_start_hour + 2.0
                res = self.rng.choice([r for r in self.resources if r.sensitivity >= 0.50])
                device = f"ROGUE-DEVICE-MAC-{self.rng.randint(1000, 9999)}"
                freq = round(self.rng.uniform(0.75, 0.98), 3)  # Rapid burst
                loc = user.expected_location
                retry = False

            elif sc_id == "SCENARIO_3_SCOPE_ESCALATION":
                # Accessing resource from forbidden department
                forbidden_files = [r for r in self.resources if r.department not in user.allowed_departments and r.sensitivity >= 0.70]
                res = self.rng.choice(forbidden_files) if forbidden_files else self.resources[-1]
                hour = user.work_start_hour + 1.0
                device = user.primary_device
                freq = round(self.rng.uniform(0.20, 0.40), 3)
                loc = user.expected_location
                retry = False

            elif sc_id == "SCENARIO_4_LOW_NOISE_STEALTH":
                # Single request, top-secret file, ordinary device, slight off-hours
                res = self.rng.choice([r for r in self.resources if r.sensitivity >= 0.90])
                hour = user.work_end_hour + 1.5  # 1.5 hours after shift
                device = user.primary_device
                freq = 0.08  # Low noise
                loc = user.expected_location
                retry = False

            elif sc_id == "SCENARIO_5_REPEATED_POST_DECEPTION":
                # Repeated access attempt after previous decoy
                res = self.rng.choice([r for r in self.resources if r.sensitivity >= 0.75])
                hour = user.work_start_hour + 3.0
                device = user.primary_device
                freq = round(self.rng.uniform(0.80, 1.00), 3)
                loc = user.expected_location
                retry = True

            else:  # SCENARIO_6_ANOMALOUS_PROFILE_LOCATION
                # Compromised credential: unknown external IP/location + off hours
                hour = 23.5  # Late night
                res = self.rng.choice([r for r in self.resources if r.sensitivity >= 0.70])
                device = f"UNKNOWN-EXTERNAL-HOST-{self.rng.randint(100, 999)}"
                freq = round(self.rng.uniform(0.30, 0.60), 3)
                loc = "EXTERNAL_TOR_NODE"
                retry = False

            dt = base_time + timedelta(days=day, hours=int(hour) - 8, minutes=minute, seconds=second)

            requests.append({
                "request_id": f"EVAL-REQ-{len(requests)+1:05d}",
                "timestamp": dt.isoformat(),
                "username": user.username,
                "device": device,
                "filename": res.filename,
                "file_sensitivity": res.sensitivity,
                "format": res.format,
                "hour_of_day": round(hour, 2),
                "is_off_hours": bool(hour < user.work_start_hour or hour > user.work_end_hour),
                "is_unrecognized_device": bool(device not in (user.primary_device, user.secondary_device)),
                "access_frequency": freq,
                "request_location": loc,
                "expected_location": user.expected_location,
                "location_mismatch": bool(loc != user.expected_location),
                "post_deception_retry": retry,
                "ground_truth_label": 1,  # Malicious
                "scenario": sc_id,
                "attack_type": sc_desc,
            })

        # Shuffle requests reproducibly to simulate interleaved arrivals
        self.rng.shuffle(requests)
        return requests

