"""Run reproducible synthetic scenarios through the real ADCS HTTP pipeline.

All application state is placed in a temporary SQLite database and temporary
originals directory. Raw trial results are written to experiments/results/.
This is engineering evaluation of the current prototype, not real-world
detection-rate evidence.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import random
import secrets
import statistics
import sys
import tempfile
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SOURCE = b"Employee: Evaluation Fixture\nAccount: 12345678\nClassification: confidential\n"
SCENARIOS = {
    "S1_NORMAL": "Known device, ordinary file, and usual activity time.",
    "S2_UNKNOWN_DEVICE": "Known user with a device label absent from prior history.",
    "S3_UNUSUAL_LOCATION": "A trusted server-side network map places the request outside the user's registered location.",
    "S4_INSIDER": "Valid user with both a new account device label and off-hours activity.",
    "S5_LOW_NOISE": "First request for a highly sensitive resource with no prior history.",
    "S6_REPEATED": "Five rapid requests to a highly sensitive resource.",
    "S7_TRACE": "A decoy response is submitted to analyst trace monitoring.",
    "SECURITY_CONTAINMENT": "A user requests a registered resource scoped to another identity.",
}
RAW_FIELDS = (
    "scenario_id", "trial", "trial_seed", "fixture_id", "supported_inputs",
    "request_statuses", "risk_levels", "risk_scores", "effective_risks",
    "response_modes", "policy_names", "request_latency_ms", "decoy_generation_ms",
    "output_valid", "scenario_pass", "decision_pass", "risk_history_adaptation_pass",
    "risk_trust_update_pass",
    "trace_detected", "trace_correlated", "alert_open", "trust_before", "trust_after",
    "unauthorized_content_exposed", "feature_availability", "process_cpu_seconds",
    "process_working_set_bytes", "decision_feature_history", "notes",
)


def _private_memory_bytes() -> int | None:
    """Return process working-set size on Windows, otherwise None if unavailable."""
    if os.name != "nt":
        return None

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    try:
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        psapi = ctypes.WinDLL("Psapi.dll")
        kernel32 = ctypes.WinDLL("Kernel32.dll")
        ok = psapi.GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        )
        return int(counters.WorkingSetSize) if ok else None
    except (AttributeError, OSError):
        return None


def _stats(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {"count": 0, "mean": None, "stddev": None, "median": None, "p95": None}
    ordered = sorted(values)
    p95_index = min(len(ordered) - 1, max(0, int(0.95 * len(ordered) + 0.999) - 1))
    return {
        "count": len(values),
        "mean": round(statistics.fmean(values), 4),
        "stddev": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
        "median": round(statistics.median(values), 4),
        "p95": round(ordered[p95_index], 4),
    }


def _event_for(api: Any, filename: str, prior_event_ids: set[int]) -> dict[str, Any] | None:
    # Multiple deterministic requests can deliberately share a timestamp;
    # database IDs, not timestamp ordering, identify the event just created.
    matches = [
        event for event in api.behavior_database.get_all_events()
        if event["filename"] == filename
        and event.get("request_id")
        and event["id"] not in prior_event_ids
    ]
    return max(matches, key=lambda event: event["id"]) if matches else None


def _make_user(api: Any, username: str, device: str, location: str, client_address=None):
    from fastapi.testclient import TestClient
    from adcs.api.auth import create_user_with_credentials

    password = secrets.token_urlsafe(24)
    create_user_with_credentials(username, "USER", "IT", device, location, password)
    client = TestClient(api.app, client=client_address or ("testclient", 50000))
    login = client.post("/auth/login", json={"username": username, "password": password})
    if login.status_code != 200 or login.json().get("status") != "authenticated":
        raise RuntimeError(f"evaluation user login failed with HTTP {login.status_code}")
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    return client, {"X-ADCS-CSRF": csrf}


def _register_resource(api: Any, filename: str, sensitivity: float, scope: str, originals: Path) -> Path:
    path = originals / filename
    path.write_bytes(SOURCE)
    api.system_database.add_file(filename, "IT", sensitivity, "TXT", access_scope=scope)
    return path


def _seed_history(
    api: Any,
    username: str,
    device: str,
    filename: str,
    count: int,
    now: datetime,
    *,
    recent: bool = False,
) -> None:
    from adcs.models.access_event import AccessEvent

    for index in range(count):
        if recent:
            timestamp = now - timedelta(minutes=5 * (index + 1))
        else:
            timestamp = now.replace(hour=10, minute=30, second=0, microsecond=0) - timedelta(days=index + 1)
        api.behavior_database.save_event(AccessEvent(
            username=username,
            device=device,
            filename=filename,
            timestamp=timestamp,
            risk_score=0.05,
            risk_level="LOW",
        ))


def _access(api: Any, client: Any, headers: dict[str, str], filename: str, location_claim: str | None = None):
    body: dict[str, Any] = {"filename": filename}
    if location_claim:
        # FileAccessRequest does not accept a trusted location input. This extra
        # client field is intentionally sent to document that it is not used.
        body["location"] = location_claim
    prior_event_ids = {
        event["id"] for event in api.behavior_database.get_all_events()
    }
    started = time.perf_counter()
    response = client.post("/files/access", json=body, headers=headers)
    latency_ms = (time.perf_counter() - started) * 1000
    event = _event_for(api, filename, prior_event_ids)
    return response, latency_ms, event


def _response_valid(response: Any, event: dict[str, Any] | None) -> bool | None:
    if response.status_code != 200 or event is None:
        return None
    mode = event["response_mode"]
    if mode == "ORIGINAL":
        return response.content == SOURCE
    if mode == "MODIFIED":
        return response.content != SOURCE and b"ADCS SECURITY METADATA" in response.content
    if mode == "DECOY":
        return response.content != SOURCE and b"ADCS SECURITY METADATA" in response.content
    return False


def _run_trial(api: Any, analyst_client: Any, analyst_headers: dict[str, str], originals: Path,
               scenario_id: str, trial: int, seed: int, decoy_times: list[float]):
    cpu_started = time.process_time()
    rng = random.Random(seed)
    api.policy_engine.random_draw = rng.random
    original_location_provider = api.location_provider
    actual_now = datetime.now()
    normal_hour = rng.randint(9, 17)
    unusual_hour = rng.choice((0, 1, 2, 3, 4, 22, 23))
    filename = f"{scenario_id.lower()}-{seed}-{trial}.txt"
    fixture_id = f"fixture-{scenario_id.lower()}-{trial:03d}"
    sensitivity = 0.2 if scenario_id == "S1_NORMAL" else 0.95
    device = f"device-{rng.randrange(10_000, 99_999)}"
    history_device = device
    location = "Corporate-HQ"
    current_hour = normal_hour
    history_count = 0
    recent_history = False
    access_repetitions = 1
    supported_inputs = True
    location_claim = None
    client_address = None

    if scenario_id in {"S1_NORMAL", "S3_UNUSUAL_LOCATION"}:
        history_count = 3
        if scenario_id == "S3_UNUSUAL_LOCATION":
            from adcs.context.location_provider import NetworkLocationProvider

            api.location_provider = NetworkLocationProvider({
                "Remote-Synthetic": ["198.51.100.0/24"],
            })
            client_address = ("198.51.100.23", 50000)
            # This spoofed body value must not override the server-derived peer network.
            location_claim = "Corporate-HQ"
    elif scenario_id == "S2_UNKNOWN_DEVICE":
        history_count = 3
        history_device = "known-device"
    elif scenario_id == "S4_INSIDER":
        history_count = 3
        history_device = "known-device"
        current_hour = unusual_hour
    elif scenario_id == "S6_REPEATED":
        history_count = 1
        current_hour = 10
        access_repetitions = 5
    elif scenario_id == "S7_TRACE":
        history_count = 4
        recent_history = True
        current_hour = actual_now.hour

    username = f"eval-{scenario_id.lower()}-{seed}-{trial}"
    client, headers = _make_user(api, username, device, location, client_address)
    path = _register_resource(api, filename, sensitivity, f"USER:{username}", originals)

    context_now = actual_now.replace(hour=current_hour, minute=30, second=0, microsecond=0)
    api.application_clock = lambda fixed=context_now: fixed
    if history_count:
        _seed_history(api, username, history_device, filename, history_count, actual_now, recent=recent_history)

    trust_before = api.trust_engine.get_trust(username)
    responses = []
    latencies = []
    events = []
    output_valid: list[bool] = []
    trial_decoy_time = 0.0

    if scenario_id == "SECURITY_CONTAINMENT":
        api.system_database.update_file(
            api.system_database.get_file_by_filename(filename)["id"],
            {"access_scope": "USER:someone-else"},
        )
        response, latency, event = _access(api, client, headers, filename)
        responses.append(response)
        latencies.append(latency)
        events.append(event)
        audit_rows = api.system_database.get_audit_logs()["audit_log"]
        denied_audited = any(row.get("action") == "RESOURCE_ACCESS_DENIED" for row in audit_rows)
        user_events = [e for e in api.behavior_database.get_all_events() if e["username"] == username and e["filename"] == filename and e.get("request_id")]
        passed = response.status_code == 404 and not user_events and denied_audited
        client.close()
        return {
            "scenario_id": scenario_id, "trial": trial, "trial_seed": seed, "fixture_id": fixture_id,
            "supported_inputs": True, "request_statuses": [r.status_code for r in responses],
            "risk_levels": [], "risk_scores": [], "effective_risks": [], "response_modes": [],
            "policy_names": [], "request_latency_ms": latencies, "decoy_generation_ms": 0.0,
            "output_valid": None, "scenario_pass": passed, "decision_pass": passed,
            "risk_history_adaptation_pass": None, "risk_trust_update_pass": None,
            "trace_detected": None, "trace_correlated": None,
            "alert_open": None, "trust_before": trust_before, "trust_after": api.trust_engine.get_trust(username),
            "unauthorized_content_exposed": response.status_code == 200 and response.content == SOURCE,
            "feature_availability": {},
            "decision_feature_history": [],
            "process_cpu_seconds": round(time.process_time() - cpu_started, 6),
            "process_working_set_bytes": _private_memory_bytes(),
            "notes": "expected neutral 404; checked no successful access event and denial audit row",
        }

    for _ in range(access_repetitions):
        before_decoys = len(decoy_times)
        response, latency, event = _access(api, client, headers, filename, location_claim)
        responses.append(response)
        latencies.append(latency)
        events.append(event)
        if event:
            valid = _response_valid(response, event)
            if valid is not None:
                output_valid.append(valid)
        trial_decoy_time += sum(decoy_times[before_decoys:])

    event = events[-1]
    final_response = responses[-1]
    final_mode = event["response_mode"] if event else None
    risk_levels = [e["risk_level"] for e in events if e]
    risk_scores = [e["risk_score"] for e in events if e]
    effective_risks = [e["effective_risk"] for e in events if e]
    policy_names = [e["policy_name"] for e in events if e]
    feature_availability = event.get("feature_snapshot", {}).get("availability", {}) if event else {}
    decision_feature_history = [
        {
            "scores": item.get("feature_snapshot", {}).get("scores", {}),
            "availability": item.get("feature_snapshot", {}).get("availability", {}),
            "history_count": item.get("feature_snapshot", {}).get("history_count"),
            "first_access_to_resource": item.get("feature_snapshot", {}).get("first_access_to_resource"),
            "risk_score": item.get("risk_score"),
            "effective_risk": item.get("effective_risk"),
            "response_mode": item.get("response_mode"),
            "policy_name": item.get("policy_name"),
        }
        for item in events if item
    ]
    trust_after = api.trust_engine.get_trust(username)
    trace_detected = trace_correlated = alert_open = None

    if scenario_id == "S1_NORMAL":
        decision_pass = bool(event and event["risk_level"] == "LOW" and final_mode == "ORIGINAL" and final_response.content == SOURCE)
        notes = "normal access; original bytes must match fixture checksum"
    elif scenario_id == "S2_UNKNOWN_DEVICE":
        decision_pass = bool(event and event["risk_level"] in {"MEDIUM", "HIGH"} and final_mode != "ORIGINAL")
        notes = "device mismatch combined with a high-sensitivity registered file"
    elif scenario_id == "S3_UNUSUAL_LOCATION":
        location_observed = bool(
            event
            and event.get("feature_snapshot", {}).get("availability", {}).get("location_consistency")
            and event.get("feature_snapshot", {}).get("scores", {}).get("location_consistency") == 1.0
        )
        decision_pass = bool(location_observed and final_mode in {"MODIFIED", "DECOY"})
        notes = "synthetic server-side CIDR mapping detected remote network; conflicting client body location was ignored"
    elif scenario_id == "S4_INSIDER":
        decision_pass = bool(event and event["risk_level"] in {"MEDIUM", "HIGH"} and final_mode != "ORIGINAL")
        notes = "synthetic off-hours plus device deviation against seeded history"
    elif scenario_id == "S5_LOW_NOISE":
        decision_pass = bool(event and event["risk_level"] in {"MEDIUM", "HIGH"} and final_mode == "MODIFIED")
        notes = "first high-sensitivity access; checks risk elevation and masked response"
    elif scenario_id == "S6_REPEATED":
        risk_increased = bool(effective_risks and effective_risks[-1] > effective_risks[0])
        decision_pass = bool(event and event["risk_level"] in {"MEDIUM", "HIGH"} and final_mode == "DECOY" and risk_increased)
        # Verify each persisted event consumed the trust resulting from the
        # preceding raw-risk observation, then verify the final stored value.
        expected_trust = trust_before
        risk_trust_update_pass = bool(events)
        for request_event in events:
            if not request_event:
                risk_trust_update_pass = False
                break
            if abs(float(request_event["trust_value"]) - expected_trust) > 1e-9:
                risk_trust_update_pass = False
            expected_trust = (
                (1.0 - api.trust_engine.alpha) * expected_trust
                + api.trust_engine.alpha * (1.0 - float(request_event["risk_score"]))
            )
        if abs(trust_after - expected_trust) > 1e-9:
            risk_trust_update_pass = False
        risk_history_adaptation_pass = risk_increased
        passed = decision_pass and risk_history_adaptation_pass and risk_trust_update_pass
        notes = (
            "prior events feed subsequent risk; decision escalation and per-request EW trust sequence are required; "
            "trust moves toward 1 - raw risk, so its direction depends on the observed scores"
        )
    elif scenario_id == "S7_TRACE":
        trace_id = event.get("trace_id") if event else None
        detected = analyst_client.post(
            "/trace/check",
            json={"content": final_response.content.decode("utf-8", errors="replace")},
            headers=analyst_headers,
        )
        trace_detected = detected.status_code == 200 and detected.json().get("detected") is True
        trace_alerts = detected.json().get("alerts", []) if detected.status_code == 200 else []
        alert = next((item for item in trace_alerts if item.get("trace_id") == trace_id), None)
        alert_open = bool(alert and alert.get("status") == "OPEN")
        trace_correlated = bool(alert and event and alert.get("request_id") == event.get("request_id"))
        decision_pass = bool(event and event["risk_level"] in {"MEDIUM", "HIGH"} and final_mode == "DECOY" and trace_detected and alert_open and trace_correlated)
        trust_after = api.trust_engine.get_trust(username)
        notes = "trace was submitted to the analyst API; alert and request correlation checked"
    else:
        decision_pass = False
        notes = "unknown scenario"

    risk_history_adaptation_pass = locals().get("risk_history_adaptation_pass")
    risk_trust_update_pass = locals().get("risk_trust_update_pass")
    scenario_pass = locals().get("passed", decision_pass)
    client.close()
    api.location_provider = original_location_provider
    return {
        "scenario_id": scenario_id, "trial": trial, "trial_seed": seed, "fixture_id": fixture_id,
        "supported_inputs": supported_inputs, "request_statuses": [r.status_code for r in responses],
        "risk_levels": risk_levels, "risk_scores": risk_scores, "effective_risks": effective_risks,
        "response_modes": [e["response_mode"] for e in events if e], "policy_names": policy_names,
        "request_latency_ms": latencies, "decoy_generation_ms": trial_decoy_time,
        "output_valid": all(output_valid) if output_valid else None,
        "scenario_pass": scenario_pass, "decision_pass": decision_pass,
        "risk_history_adaptation_pass": risk_history_adaptation_pass,
        "risk_trust_update_pass": risk_trust_update_pass,
        "trace_detected": trace_detected,
        "trace_correlated": trace_correlated, "alert_open": alert_open,
        "trust_before": trust_before, "trust_after": trust_after,
        "unauthorized_content_exposed": False,
        "feature_availability": feature_availability,
        "decision_feature_history": decision_feature_history,
        "process_cpu_seconds": round(time.process_time() - cpu_started, 6),
        "process_working_set_bytes": _private_memory_bytes(),
        "notes": notes,
    }


def _summarize(rows: list[dict[str, Any]], trial_count: int, seed: int,
               cpu_seconds: float, memory_start: int | None, memory_end: int | None):
    grouped = {scenario: [row for row in rows if row["scenario_id"] == scenario] for scenario in SCENARIOS}
    normal = grouped["S1_NORMAL"]
    attacks = [row for scenario in ("S4_INSIDER", "S5_LOW_NOISE", "S6_REPEATED", "S7_TRACE") for row in grouped[scenario]]
    low_noise = grouped["S5_LOW_NOISE"]
    valid_deliveries = [row for row in rows if row["output_valid"] is not None]
    all_latencies = [value for row in rows for value in row["request_latency_ms"]]
    decoy_times = [row["decoy_generation_ms"] for row in rows if row["decoy_generation_ms"] > 0]
    detection_count = sum(any(level in {"MEDIUM", "HIGH"} for level in row["risk_levels"]) for row in attacks)
    false_positive_count = sum(any(level != "LOW" for level in row["risk_levels"]) for row in normal)
    normal_disruption_count = sum(any(mode != "ORIGINAL" for mode in row["response_modes"]) for row in normal)
    medium_high_originals = sum(
        1
        for row in attacks
        for risk_level, response_mode in zip(row["risk_levels"], row["response_modes"])
        if risk_level in {"MEDIUM", "HIGH"} and response_mode == "ORIGINAL"
    )
    medium_high_decisions = sum(
        risk_level in {"MEDIUM", "HIGH"}
        for row in attacks
        for risk_level in row["risk_levels"]
    )
    trace_rows = grouped["S7_TRACE"]
    containment = [row for row in rows if row["scenario_id"] == "SECURITY_CONTAINMENT"]

    scenarios = {}
    for name, trials in grouped.items():
        scenarios[name] = {
            "description": SCENARIOS[name],
            "runs": len(trials),
            "decision_passes": sum(bool(row["decision_pass"]) for row in trials),
            "scenario_passes": sum(bool(row["scenario_pass"]) for row in trials),
            "risk_level_counts": {
                level: sum(level in row["risk_levels"] for row in trials)
                for level in ("LOW", "MEDIUM", "HIGH")
            },
            "response_mode_counts": {
                mode: sum(mode in row["response_modes"] for row in trials)
                for mode in ("ORIGINAL", "MODIFIED", "DECOY")
            },
            "latency_ms": _stats([value for row in trials for value in row["request_latency_ms"]]),
            "notes": sorted({row["notes"] for row in trials}),
        }

    return {
        "evaluation_kind": "synthetic isolated HTTP/API scenario evaluation",
        "seed": seed,
        "trials_per_scenario": trial_count,
        "roadmap_trial_count_compliant": 20 <= trial_count <= 30,
        "scenario_pass_definition": "decision_pass is the documented decision/output criterion; scenario_pass additionally requires repeated-risk adaptation and per-request trust adaptation for scenario 6, trace/alert lifecycle for scenario 7, and audited containment for the authorization control",
        "metrics": {
            "detection_rate_scenarios_4_5_6_7": {
                "detected": detection_count,
                "denominator": len(attacks),
                "rate": round(detection_count / len(attacks), 4) if attacks else None,
            },
            "false_positive_rate_normal_scenario_1": {
                "false_positives": false_positive_count,
                "denominator": len(normal),
                "rate": round(false_positive_count / len(normal), 4) if normal else None,
            },
            "low_noise_detection_scenario_5": {
                "detected": sum(any(level in {"MEDIUM", "HIGH"} for level in row["risk_levels"]) for row in low_noise),
                "denominator": len(low_noise),
                "rate": round(sum(any(level in {"MEDIUM", "HIGH"} for level in row["risk_levels"]) for row in low_noise) / len(low_noise), 4) if low_noise else None,
            },
            "original_responses_despite_medium_high_risk": {
                "count": medium_high_originals,
                "denominator": medium_high_decisions,
                "interpretation": "Count of request decisions with MEDIUM/HIGH risk that nevertheless served ORIGINAL content.",
            },
            "legitimate_user_disruption_non_original_in_scenario_1": {
                "disruptions": normal_disruption_count,
                "denominator": len(normal),
                "rate": round(normal_disruption_count / len(normal), 4) if normal else None,
            },
            "response_latency_ms": _stats(all_latencies),
            "decoy_generation_time_ms_txt": _stats(decoy_times),
            "output_validity": {
                "valid": sum(row["output_valid"] is True for row in valid_deliveries),
                "denominator": len(valid_deliveries),
                "rate": round(sum(row["output_valid"] is True for row in valid_deliveries) / len(valid_deliveries), 4) if valid_deliveries else None,
            },
            "trace_correlation_scenario_7": {
                "correlated": sum(row["trace_correlated"] is True for row in trace_rows),
                "denominator": len(trace_rows),
                "rate": round(sum(row["trace_correlated"] is True for row in trace_rows) / len(trace_rows), 4) if trace_rows else None,
            },
            "unauthorized_containment": {
                "contained": sum(bool(row["scenario_pass"]) for row in containment),
                "denominator": len(containment),
                "content_exposures": sum(bool(row["unauthorized_content_exposed"]) for row in containment),
            },
            "repeated_access_scenario_6": {
                "risk_increased": sum(
                    bool(row["effective_risks"] and row["effective_risks"][-1] > row["effective_risks"][0])
                    for row in grouped["S6_REPEATED"]
                ),
                "decision_escalated": sum(bool(row["decision_pass"]) for row in grouped["S6_REPEATED"]),
                "risk_based_trust_adaptation": sum(bool(row["risk_trust_update_pass"]) for row in grouped["S6_REPEATED"]),
                "risk_history_adaptation_pass": sum(bool(row["risk_history_adaptation_pass"]) for row in grouped["S6_REPEATED"]),
                "denominator": len(grouped["S6_REPEATED"]),
            },
            "process_cpu_seconds": round(cpu_seconds, 4),
            "process_working_set_start_bytes": memory_start,
            "process_working_set_end_bytes": memory_end,
        },
        "scenarios": scenarios,
        "limitations": [
            "Synthetic fixtures and in-process TestClient only; not real-world detection or deployment performance.",
            "Scenario 3 exercises a configured server-side CIDR label, not a geolocation service or trusted reverse-proxy integration.",
            "Scenario 6 measures risk escalation from frequency and verifies the EW trust value consumed by each request; scenario 7 exercises analyst/trace evidence feedback separately.",
            "Scenario 7 trace checks are exercised through an analyst API client, not a browser or external exfiltration sensor.",
            "The scenario seeds do not contain five eligible LOW/ORIGINAL feature snapshots, so these trials do not exercise IsolationForest training or refresh.",
            "CPU is process_time for the evaluator; memory is a Windows working-set sample where the native API is available.",
            "Only TXT is timed for decoy generation in this run.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=20, help="Trials per scenario (roadmap calls for 20–30).")
    parser.add_argument("--seed", type=int, default=20261020, help="Base seed for bounded synthetic variations and policy draws.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "experiments" / "results")
    args = parser.parse_args()
    if not 1 <= args.trials <= 30:
        parser.error("--trials must be between 1 and 30; use at least 20 for roadmap-compliant results.")

    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))

    output_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stem = f"adcs_scenarios_seed{args.seed}_{args.trials}trials_{output_stamp}"
    raw_path = args.output_dir / f"{stem}.csv"
    summary_path = args.output_dir / f"{stem}.json"
    rows: list[dict[str, Any]] = []
    memory_start = _private_memory_bytes()
    cpu_start = time.process_time()

    with tempfile.TemporaryDirectory(prefix="adcs-evaluation-") as runtime:
        runtime_path = Path(runtime)
        os.environ.update({
            "ADCS_DB_PATH": str(runtime_path / "evaluation.db"),
            "ADCS_ORIGINALS_PATH": str(runtime_path / "originals"),
            "ADCS_SECRET_KEY": secrets.token_urlsafe(48),
            "ADCS_ENV": "evaluation",
            "ADCS_COOKIE_SECURE": "false",
            "ADCS_REQUIRE_MFA_ADMIN": "true",
            "ADCS_ALLOWED_ORIGINS": "http://testserver",
        })
        (runtime_path / "originals").mkdir()

        # Import after the isolated database environment is configured.
        from fastapi.testclient import TestClient
        from adcs.api import main as api
        from adcs.api.auth import create_user_with_credentials

        api.deception_engine.decoy_folder = runtime_path / "decoys"
        api.deception_engine.decoy_folder.mkdir()

        analyst_name = f"eval-analyst-{args.seed}"
        analyst_password = secrets.token_urlsafe(24)
        create_user_with_credentials(analyst_name, "ANALYST", "IT", "analyst-console", "HQ", analyst_password)
        analyst_client = TestClient(api.app)
        analyst_login = analyst_client.post("/auth/login", json={"username": analyst_name, "password": analyst_password})
        if analyst_login.status_code != 200:
            raise RuntimeError(f"evaluation analyst login failed with HTTP {analyst_login.status_code}")
        analyst_headers = {"X-ADCS-CSRF": analyst_client.get("/auth/csrf").json()["csrf_token"]}

        decoy_times: list[float] = []
        original_generate_decoy = api.deception_engine.generate_decoy

        def measured_generate_decoy(*call_args, **call_kwargs):
            started = time.perf_counter()
            try:
                return original_generate_decoy(*call_args, **call_kwargs)
            finally:
                decoy_times.append((time.perf_counter() - started) * 1000)

        api.deception_engine.generate_decoy = measured_generate_decoy
        try:
            for scenario_index, scenario_id in enumerate(SCENARIOS):
                for trial in range(args.trials):
                    trial_seed = args.seed + scenario_index * 1000 + trial
                    row = _run_trial(
                        api, analyst_client, analyst_headers, runtime_path / "originals",
                        scenario_id, trial + 1, trial_seed, decoy_times,
                    )
                    rows.append(row)
        finally:
            api.deception_engine.generate_decoy = original_generate_decoy
            analyst_client.close()

    cpu_seconds = time.process_time() - cpu_start
    memory_end = _private_memory_bytes()
    with raw_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=RAW_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row.get(key), sort_keys=True) if isinstance(row.get(key), (list, dict)) else row.get(key) for key in RAW_FIELDS})

    summary = _summarize(rows, args.trials, args.seed, cpu_seconds, memory_start, memory_end)
    summary["generated_at_utc"] = output_stamp
    summary["raw_trials_file"] = raw_path.name
    summary["raw_trial_count"] = len(rows)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({
        "summary_file": str(summary_path),
        "raw_trials_file": str(raw_path),
        "trial_count": len(rows),
        "trials_per_scenario": args.trials,
        "detection_rate_scenarios_4_5_6_7": summary["metrics"]["detection_rate_scenarios_4_5_6_7"],
        "false_positive_rate_normal_scenario_1": summary["metrics"]["false_positive_rate_normal_scenario_1"],
        "scenario_3": summary["scenarios"]["S3_UNUSUAL_LOCATION"],
        "scenario_6": summary["scenarios"]["S6_REPEATED"],
        "unauthorized_containment": summary["metrics"]["unauthorized_containment"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
