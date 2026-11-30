from dataclasses import dataclass
from datetime import datetime


@dataclass
class AccessEvent:

    username: str
    device: str
    filename: str
    timestamp: datetime

    # Raw risk before trust is applied
    risk_score: float

    # Final risk classification
    risk_level: str

    # Trust value at the time of access
    trust_value: float = 0.5

    # Risk after trust is applied
    effective_risk: float = 0.0

    # Decision made by the basic threshold engine
    baseline_decision: str = "UNKNOWN"

    # Policy that made the final decision
    policy_name: str = "UNKNOWN"

    # Explanation for the policy decision
    policy_reason: str = ""

    # ORIGINAL / MODIFIED / DECOY
    response_mode: str = "UNKNOWN"

    # Trace ID for modified or decoy content
    trace_id: str | None = None

    # Request ID for correlated tracking
    request_id: str | None = None

    # Risk inputs and evidence-availability flags at decision time
    feature_snapshot: dict | None = None

    # Populated when events are read from persistence for feedback-aware
    # behavioral baselines; these values are not duplicated in access_events.
    event_id: int | None = None
    feedback_types: tuple[str, ...] = ()
