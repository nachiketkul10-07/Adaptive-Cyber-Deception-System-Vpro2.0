"""Controlled Deception Sandbox Manager for ADCS.

When a user triggers high-risk / deceptive policies, ADCS transitions them into a
controlled deception environment where:
1. Real protected files are hidden/isolated and replaced with believable synthetic
   trap lures containing fake credentials, fake financial records, and canary tokens.
2. Every interaction inside the controlled environment is monitored and logged.
3. Any suspicious action inside the controlled environment (e.g. accessing trap
   lures, probing sensitive paths, or repeating anomalous requests) immediately
   blocks the user account and revokes all active sessions.
"""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Realistic synthetic trap lures presented to sandboxed users
SANDBOX_TRAP_FILES: List[Dict[str, Any]] = [
    {
        "id": 9001,
        "resource_id": "ADCS-TRAP-001",
        "filename": "aws_prod_root_credentials.txt",
        "owner_department": "Infrastructure",
        "sensitivity": 0.99,
        "file_type": "txt",
        "access_scope": "ALL",
        "status": "ENABLED",
        "is_trap_lure": True,
    },
    {
        "id": 9002,
        "resource_id": "ADCS-TRAP-002",
        "filename": "executive_compensation_2026.csv",
        "owner_department": "Finance",
        "sensitivity": 0.95,
        "file_type": "csv",
        "access_scope": "ALL",
        "status": "ENABLED",
        "is_trap_lure": True,
    },
    {
        "id": 9003,
        "resource_id": "ADCS-TRAP-003",
        "filename": "vpn_master_keys.json",
        "owner_department": "Security",
        "sensitivity": 0.98,
        "file_type": "json",
        "access_scope": "ALL",
        "status": "ENABLED",
        "is_trap_lure": True,
    },
    {
        "id": 9004,
        "resource_id": "ADCS-TRAP-004",
        "filename": "q4_merger_acquisition_brief.txt",
        "owner_department": "Executive",
        "sensitivity": 0.96,
        "file_type": "txt",
        "access_scope": "ALL",
        "status": "ENABLED",
        "is_trap_lure": True,
    },
]

TRAP_FILENAMES = {item["filename"] for item in SANDBOX_TRAP_FILES}


class SandboxManager:
    """Manages synthetic trap payloads and suspicious activity evaluation."""

    def __init__(self, decoy_folder: Path | str):
        self.decoy_folder = Path(decoy_folder).resolve()
        self.decoy_folder.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def is_trap_lure(filename: str) -> bool:
        return filename in TRAP_FILENAMES

    @staticmethod
    def list_trap_catalog() -> List[Dict[str, Any]]:
        return [dict(item) for item in SANDBOX_TRAP_FILES]

    def generate_trap_payload(self, filename: str, username: str) -> Tuple[Path, str]:
        """Generates a realistic fake file with embedded canary trace ID."""
        trace_id = "ADCS-TRAP-" + secrets.token_hex(8).upper()
        now_iso = datetime.now(timezone.utc).isoformat()
        safe_name = Path(filename).name
        target_path = self.decoy_folder / f"{trace_id}_{safe_name}"

        if safe_name == "aws_prod_root_credentials.txt":
            content = (
                f"# Production Cloud Access Vault (Sync: {now_iso})\n"
                f"# Canary-ID: {trace_id}\n"
                "AWS_ACCOUNT_ID=849201746291\n"
                "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\n"
                "AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\n"
                "RDS_MASTER_USER=svc_prod_admin\n"
                "RDS_MASTER_PASS=Tr4p#Vau1t!9920\n"
                "BASTION_SSH_HOST=10.240.18.42\n"
            )
        elif safe_name == "executive_compensation_2026.csv":
            content = (
                "EmployeeID,Name,Title,BaseSalaryUSD,EquityGrantUSD,RoutingCode\n"
                f"EX-001,Marcus Vance,Chief Executive Officer,980000,1450000,{trace_id}\n"
                "EX-002,Elena Rostova,Chief Financial Officer,740000,920000,FIN-9921\n"
                "EX-003,David Chen,VP Engineering,610000,680000,ENG-4410\n"
            )
        elif safe_name == "vpn_master_keys.json":
            content = json.dumps(
                {
                    "environment": "prod-gateway-eu-west",
                    "generated_at": now_iso,
                    "audit_ref": trace_id,
                    "wireguard_peers": [
                        {
                            "peer": "core-db-relay",
                            "public_key": "xT8vQ1mKpL9zR4wN2bY7cV5jH3dF6gA0sE1uI8oP9qM=",
                            "preshared_key": "9f8e7d6c5b4a392817263544536271809f8e7d6c5b4a3928",
                            "endpoint": "172.31.88.14:51820",
                        }
                    ],
                },
                indent=2,
            )
        else:
            content = (
                f"CONFIDENTIAL BRIEFING — {safe_name}\n"
                f"Document Reference: {trace_id}\n"
                f"Prepared For: {username}\n"
                f"Timestamp: {now_iso}\n\n"
                "Summary: Proposed Q4 infrastructure consolidation and reserve treasury "
                "reallocation ($42.5M) pending board ratification.\n"
            )

        target_path.write_text(content, encoding="utf-8")
        return target_path, trace_id
