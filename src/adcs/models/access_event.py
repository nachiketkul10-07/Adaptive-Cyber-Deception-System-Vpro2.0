from dataclasses import dataclass
from datetime import datetime


@dataclass
class AccessEvent:

    username: str
    device: str
    filename: str
    timestamp: datetime
    risk_score: float
    risk_level: str