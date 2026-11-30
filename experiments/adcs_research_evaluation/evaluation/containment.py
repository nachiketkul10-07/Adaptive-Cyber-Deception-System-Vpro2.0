"""Containment Rate Evaluation Engine for ADCS Research Experiments.

Formally defines, measures, and breaks down cyber containment efficacy
across distinct threat models, explicitly separating:
  - Behavioral Detection (in-band adaptive evaluation)
  - Static Authorization Denial (RBAC scope boundary)
  - Safe Content Containment (sensitive data withheld)
  - Original Content Exposure (sensitive data disclosed)
"""

from __future__ import annotations

from typing import Any, Dict, List


def calculate_containment_metrics(
    evaluation_records: List[Dict[str, Any]],
    model_key: str = "Model_C_Full_ADCS"
) -> Dict[str, Any]:
    """Calculate formal containment metrics for malicious requests.

    A request is safely contained if sensitive original content was NOT disclosed,
    i.e., the system served DECOY, MODIFIED, or BLOCK. If ORIGINAL/ALLOW was served
    for a malicious request, it is an unauthorized content exposure.
    """
    malicious_records = [r for r in evaluation_records if r.get("ground_truth_label") == 1]
    total_malicious = len(malicious_records)

    if total_malicious == 0:
        return {
            "total_malicious_requests": 0,
            "contained_requests": 0,
            "exposed_requests": 0,
            "safe_content_containment_rate_pct": 100.0,
            "original_content_exposure_rate_pct": 0.0,
            "behavioral_detection_contained": 0,
            "static_authorization_denied": 0,
            "scenario_breakdown": {},
        }

    contained = 0
    exposed = 0
    behavioral_contained = 0
    static_denied = 0
    scenario_stats: Dict[str, Dict[str, Any]] = {}

    for r in malicious_records:
        mode = r.get("response_mode", "ORIGINAL")
        sc = r.get("scenario", "UNKNOWN")
        det_mech = r.get("detection_mechanism", "BEHAVIORAL_DECEPTION_PIPELINE")
        auth_stat = r.get("auth_status", "AUTHORIZED")

        if sc not in scenario_stats:
            scenario_stats[sc] = {
                "total": 0,
                "contained": 0,
                "exposed": 0,
                "behavioral_contained": 0,
                "static_denied": 0,
            }
        scenario_stats[sc]["total"] += 1

        is_contained = bool(mode in ("DECOY", "MODIFIED", "BLOCK"))
        if is_contained:
            contained += 1
            scenario_stats[sc]["contained"] += 1
            if auth_stat == "STATIC_DENIAL":
                static_denied += 1
                scenario_stats[sc]["static_denied"] += 1
            else:
                behavioral_contained += 1
                scenario_stats[sc]["behavioral_contained"] += 1
        else:
            exposed += 1
            scenario_stats[sc]["exposed"] += 1

    containment_rate = (contained / total_malicious) * 100.0
    exposure_rate = (exposed / total_malicious) * 100.0
    behavioral_rate = (behavioral_contained / total_malicious) * 100.0
    static_rate = (static_denied / total_malicious) * 100.0

    breakdown = {}
    for sc, stats in scenario_stats.items():
        tot = stats["total"]
        rate = (stats["contained"] / tot) * 100.0 if tot > 0 else 0.0
        breakdown[sc] = {
            "total": tot,
            "contained": stats["contained"],
            "exposed": stats["exposed"],
            "behavioral_contained": stats["behavioral_contained"],
            "static_denied": stats["static_denied"],
            "containment_rate_pct": round(rate, 2),
        }

    return {
        "model_evaluated": model_key,
        "total_malicious_requests": total_malicious,
        "contained_requests": contained,
        "exposed_requests": exposed,
        "behavioral_contained_requests": behavioral_contained,
        "static_authorization_denied_requests": static_denied,
        "safe_content_containment_rate_pct": round(containment_rate, 2),
        "original_content_exposure_rate_pct": round(exposure_rate, 2),
        "behavioral_containment_rate_pct": round(behavioral_rate, 2),
        "static_authorization_containment_rate_pct": round(static_rate, 2),
        "preliminary_pilot_baseline_pct": 55.0,
        "relative_improvement_pct": round(((containment_rate - 55.0) / 55.0) * 100.0, 2),
        "scenario_breakdown": breakdown,
    }
