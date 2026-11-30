"""Cryptographic Tamper-Evidence Verification & Attack Resistance Suite for ADCS Audit Chains.

Directly evaluates HMAC-SHA256 chained audit logs against 8 attack vectors:
  1. Benign Chain Verification (Baseline)
  2. Record Modification Attack (payload bit-flip)
  3. Record Deletion Attack (omission of an intermediate block)
  4. Record Reordering Attack (permutation of chronological events)
  5. Historical Truncation Attack (chopping earlier entries)
  6. Foreign Injection / Chain Break Attack
  7. Invalid Secret Key Verification
  8. Missing / Null Key Rejection
Also benchmarks verification throughput across 100 to 10,000 entries.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, List, Tuple


class AuditChainEvaluator:
    """Evaluates HMAC audit chain generation, verification, and tamper detection."""

    def __init__(self, secret_key: bytes = b"adcs-tamper-audit-secret-2026"):
        self.secret_key = secret_key
        self.genesis_hash = "00000000000000000000000000000000GENESIS_BLOCK_ADCS_2026"

    def generate_chain(self, n_entries: int) -> List[Dict[str, Any]]:
        """Generate a valid sequential HMAC-SHA256 audit log chain."""
        chain: List[Dict[str, Any]] = []
        prev_hash = self.genesis_hash

        for idx in range(n_entries):
            payload = f"{idx:06d}|REQ-{idx:06d}|USER_{idx%25:03d}|DECOY|ADCS-{idx:08X}"
            data_to_sign = f"{payload}|{prev_hash}".encode("utf-8")
            current_hash = hmac.new(self.secret_key, data_to_sign, hashlib.sha256).hexdigest()
            chain.append({
                "index": idx,
                "payload": payload,
                "prev_hash": prev_hash,
                "current_hash": current_hash,
            })
            prev_hash = current_hash

        return chain

    def verify_chain(
        self,
        chain: List[Dict[str, Any]],
        key: bytes = None,
        expected_genesis: str = None,
    ) -> Tuple[bool, Optional[str], int]:
        """Verify chain integrity. Returns (is_valid, error_reason, failed_index)."""
        key = key if key is not None else self.secret_key
        if not key:
            return False, "Verification key is missing or null", 0

        expected_genesis = expected_genesis or self.genesis_hash
        prev_hash = expected_genesis

        for i, entry in enumerate(chain):
            # Check linkage
            if entry["prev_hash"] != prev_hash:
                return False, f"Broken link at index {i}: expected prev_hash {prev_hash[:12]}..., got {entry['prev_hash'][:12]}...", i

            # Recompute HMAC
            data_to_sign = f"{entry['payload']}|{entry['prev_hash']}".encode("utf-8")
            recomputed = hmac.new(key, data_to_sign, hashlib.sha256).hexdigest()

            if recomputed != entry["current_hash"]:
                return False, f"HMAC signature mismatch at index {i}", i

            prev_hash = entry["current_hash"]

        return True, None, -1

    def run_security_attack_suite(self) -> Dict[str, Any]:
        """Execute all 8 security validation tests."""
        results = {}

        # 1. Baseline Valid Chain
        chain = self.generate_chain(100)
        valid, err, _ = self.verify_chain(chain)
        results["test1_valid_chain"] = {"passed": valid, "detected": True, "details": "Intact chain verified"}

        # 2. Record Modification Attack
        mod_chain = self.generate_chain(100)
        mod_chain[42]["payload"] = mod_chain[42]["payload"].replace("DECOY", "ORIGINAL")
        valid, err, idx = self.verify_chain(mod_chain)
        results["test2_record_modification"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 42),
        }

        # 3. Record Deletion Attack
        del_chain = self.generate_chain(100)
        del del_chain[15]  # Delete record 15
        valid, err, idx = self.verify_chain(del_chain)
        results["test3_record_deletion"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 15),
        }

        # 4. Record Reordering Attack
        reord_chain = self.generate_chain(100)
        reord_chain[20], reord_chain[21] = reord_chain[21], reord_chain[20]
        valid, err, idx = self.verify_chain(reord_chain)
        results["test4_record_reordering"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx in (20, 21)),
        }

        # 5. Historical Truncation Attack
        trunc_chain = self.generate_chain(100)
        trunc_chain = trunc_chain[10:]  # Chop first 10 records
        valid, err, idx = self.verify_chain(trunc_chain, expected_genesis=self.genesis_hash)
        results["test5_historical_truncation"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 0),
        }

        # 6. Foreign Injection / Chain Break Attack
        inj_chain = self.generate_chain(100)
        inj_chain[50] = {
            "index": 50,
            "payload": "000050|REQ-INJECTED|ATTACKER|ORIGINAL|ADCS-00000000",
            "prev_hash": inj_chain[49]["current_hash"],
            "current_hash": "bad000000000000000000000000000000000000000000000000000000000cafe",
        }
        valid, err, idx = self.verify_chain(inj_chain)
        results["test6_foreign_injection"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 50),
        }

        # 7. Invalid Key Verification
        wrong_key = b"completely-wrong-adversary-key"
        valid, err, idx = self.verify_chain(chain, key=wrong_key)
        results["test7_invalid_key"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 0),
        }

        # 8. Missing / Null Key Rejection
        valid, err, idx = self.verify_chain(chain, key=b"")
        results["test8_null_key"] = {
            "tamper_detected": not valid,
            "failed_at_index": idx,
            "error": err,
            "passed": (not valid and idx == 0),
        }

        all_passed = all(t["passed"] for t in results.values())
        results["overall_security_suite_passed"] = all_passed
        return results

    def benchmark_scaling(self, counts: List[int] = None, repetitions: int = 5) -> Dict[str, Any]:
        """Benchmark verification scaling across log scales with repeated trials."""
        counts = counts or [100, 500, 1000, 5000, 10000]
        scaling_summary = {}

        for count in counts:
            chain = self.generate_chain(count)
            latencies_ms = []

            for _ in range(repetitions):
                t0 = time.perf_counter()
                valid, _, _ = self.verify_chain(chain)
                t1 = time.perf_counter()
                assert valid, f"Verification failed during benchmark at N={count}"
                latencies_ms.append((t1 - t0) * 1000.0)

            latencies_ms.sort()
            mean_lat = sum(latencies_ms) / len(latencies_ms)
            median_lat = latencies_ms[len(latencies_ms) // 2]
            p95_lat = latencies_ms[min(int(0.95 * len(latencies_ms)), len(latencies_ms) - 1)]
            throughput = count / (mean_lat / 1000.0) if mean_lat > 0 else 0.0

            scaling_summary[f"{count}_entries"] = {
                "entry_count": count,
                "repetitions": repetitions,
                "mean_verification_ms": round(mean_lat, 3),
                "median_verification_ms": round(median_lat, 3),
                "p95_verification_ms": round(p95_lat, 3),
                "throughput_entries_per_sec": round(throughput, 1),
                "integrity_valid": True,
            }

        return scaling_summary


if __name__ == "__main__":
    evaluator = AuditChainEvaluator()
    attacks = evaluator.run_security_attack_suite()
    print("Attack suite result:", attacks["overall_security_suite_passed"])
    scaling = evaluator.benchmark_scaling([100, 500, 1000, 5000, 10000])
    for k, v in scaling.items():
        print(f"  {k}: {v['mean_verification_ms']} ms ({v['throughput_entries_per_sec']} entries/sec)")

