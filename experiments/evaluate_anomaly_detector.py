"""Evaluate the actual ADCS anomaly detector on synthetic holdout cohorts.

The training and holdout rows are generated independently per trial. Results
measure behavior on specified synthetic feature shifts; they are not estimates
of real-world threat detection or false-positive rates.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import random
import statistics
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from adcs.ml.anomaly_detector import AnomalyDetector
from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine


SCENARIOS = ("BENIGN_HOLDOUT", "OFF_HOURS_SHIFT", "BURST_FREQUENCY_SHIFT", "HIGH_SENSITIVITY_SHIFT")
_POLICY = PolicyEngine(DecisionEngine(), random_draw=lambda: 0.999999)
POLICY_THRESHOLD_NAMES = {
    str(_POLICY.suspicious_anomaly_threshold): "suspicious_anomaly_threshold",
    str(_POLICY.high_anomaly_threshold): "high_anomaly_threshold",
}
THRESHOLDS = tuple(sorted({0.6, 0.7, 0.9, *map(float, POLICY_THRESHOLD_NAMES)}))
RAW_FIELDS = (
    "trial", "trial_seed", "scenario", "sample", "anomaly_score",
    "model_available", "model_version", "flagged_at_thresholds",
)


def _normal_context(rng: random.Random) -> tuple[float, float, float]:
    hour = min(18.0, max(6.0, rng.gauss(10.0, 2.0)))
    frequency = rng.betavariate(1.5, 8.0) * 0.7
    sensitivity = rng.betavariate(2.0, 6.0) * 0.8
    return hour, frequency, sensitivity


def _sample_context(rng: random.Random, scenario: str) -> tuple[float, float, float]:
    if scenario in {"BENIGN_HOLDOUT", "BURST_FREQUENCY_SHIFT", "HIGH_SENSITIVITY_SHIFT"}:
        hour, frequency, sensitivity = _normal_context(rng)
    else:
        hour = rng.choice((rng.uniform(0.0, 4.5), rng.uniform(22.0, 24.0)))
        _, frequency, sensitivity = _normal_context(rng)
    if scenario == "BURST_FREQUENCY_SHIFT":
        frequency = rng.uniform(0.75, 1.0)
    elif scenario == "HIGH_SENSITIVITY_SHIFT":
        sensitivity = rng.uniform(0.9, 1.0)
    return hour, frequency, sensitivity


def _event(index: int, hour: float, frequency: float, sensitivity: float):
    from types import SimpleNamespace

    timestamp = datetime(2026, 1, 1) + timedelta(days=index, hours=hour)
    return SimpleNamespace(
        event_id=index,
        timestamp=timestamp,
        response_mode="ORIGINAL",
        risk_level="LOW",
        feedback_types=(),
        feature_snapshot={
            "scores": {"access_frequency": frequency, "file_sensitivity": sensitivity},
            "availability": {"access_frequency": True, "file_sensitivity": True},
            "context": {"local_hour": hour},
        },
    )


def _auc(positive: list[float], negative: list[float]) -> float | None:
    if not positive or not negative:
        return None
    wins = sum(
        1.0 if positive_score > negative_score else 0.5 if positive_score == negative_score else 0.0
        for positive_score in positive
        for negative_score in negative
    )
    return wins / (len(positive) * len(negative))


def _rate(values: list[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def _aggregate(values: list[float]) -> dict[str, float | int | None]:
    return {
        "trials": len(values),
        "mean": round(statistics.fmean(values), 4) if values else None,
        "trial_stddev": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0 if values else None,
    }


def evaluate_trial(trial: int, seed: int, train_size: int, holdout_size: int):
    rng = random.Random(seed)
    detector = AnomalyDetector()
    baseline = [
        _event(index + 1, *_normal_context(rng))
        for index in range(train_size)
    ]
    score, available = detector.calculate_anomaly_result(
        "synthetic-user", baseline, "registered-device", 10.0, 0.1, 0.2
    )
    metadata = detector.get_model_metadata("synthetic-user", baseline)
    if not available or metadata["status"] != "TRAINED":
        raise RuntimeError("The anomaly detector could not fit the synthetic training baseline.")

    rows = []
    scores_by_scenario: dict[str, list[float]] = {scenario: [] for scenario in SCENARIOS}
    for scenario in SCENARIOS:
        for sample in range(holdout_size):
            hour, frequency, sensitivity = _sample_context(rng, scenario)
            anomaly_score, model_available = detector.calculate_anomaly_result(
                "synthetic-user", baseline, "registered-device", hour, frequency, sensitivity
            )
            if not model_available or not math.isfinite(anomaly_score):
                raise RuntimeError(f"Unavailable/non-finite model result in {scenario}.")
            scores_by_scenario[scenario].append(anomaly_score)
            rows.append({
                "trial": trial,
                "trial_seed": seed,
                "scenario": scenario,
                "sample": sample + 1,
                "anomaly_score": anomaly_score,
                "model_available": model_available,
                "model_version": metadata["model_version"],
                "flagged_at_thresholds": json.dumps({
                    str(threshold): anomaly_score >= threshold for threshold in THRESHOLDS
                }, sort_keys=True),
            })

    benign = scores_by_scenario["BENIGN_HOLDOUT"]
    trial_metrics = {}
    for scenario in SCENARIOS[1:]:
        shifted = scores_by_scenario[scenario]
        trial_metrics[scenario] = {
            "auc_vs_benign": _auc(shifted, benign),
            "flag_rate_at_thresholds": {
                str(threshold): _rate([score >= threshold for score in shifted])
                for threshold in THRESHOLDS
            },
        }
    trial_metrics["BENIGN_HOLDOUT"] = {
        "false_positive_rate_at_thresholds": {
            str(threshold): _rate([score >= threshold for score in benign])
            for threshold in THRESHOLDS
        },
    }
    return rows, trial_metrics, metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--train-size", type=int, default=40)
    parser.add_argument("--holdout-size", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261020)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "experiments" / "results")
    args = parser.parse_args()
    if args.trials < 1 or args.train_size < AnomalyDetector.MINIMUM_BASELINE_EVENTS or args.holdout_size < 1:
        parser.error("trials and holdout-size must be positive; train-size must meet the detector minimum baseline.")

    all_rows = []
    trial_results = []
    model_versions = []
    for trial in range(args.trials):
        trial_seed = args.seed + trial
        rows, metrics, metadata = evaluate_trial(trial + 1, trial_seed, args.train_size, args.holdout_size)
        all_rows.extend(rows)
        trial_results.append(metrics)
        model_versions.append(metadata["model_version"])

    scenario_summary = {}
    for scenario in SCENARIOS:
        if scenario == "BENIGN_HOLDOUT":
            scenario_summary[scenario] = {
                "false_positive_rate_at_thresholds": {
                    str(threshold): _aggregate([
                        result[scenario]["false_positive_rate_at_thresholds"][str(threshold)]
                        for result in trial_results
                    ]) for threshold in THRESHOLDS
                }
            }
        else:
            scenario_summary[scenario] = {
                "auc_vs_benign": _aggregate([result[scenario]["auc_vs_benign"] for result in trial_results]),
                "flag_rate_at_thresholds": {
                    str(threshold): _aggregate([
                        result[scenario]["flag_rate_at_thresholds"][str(threshold)]
                        for result in trial_results
                    ]) for threshold in THRESHOLDS
                },
            }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stem = f"adcs_anomaly_holdout_seed{args.seed}_{args.trials}trials_{stamp}"
    raw_path = args.output_dir / f"{stem}.csv"
    summary_path = args.output_dir / f"{stem}.json"
    with raw_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=RAW_FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    summary = {
        "evaluation": "synthetic_independent_holdout",
        "generated_at_utc": stamp,
        "seed": args.seed,
        "trials": args.trials,
        "training_events_per_trial": args.train_size,
        "holdout_samples_per_scenario_per_trial": args.holdout_size,
        "training_eligibility": "All training rows are synthetic LOW/ORIGINAL events; holdout rows are generated independently.",
        "model": {
            "algorithm": "IsolationForest",
            "configuration": AnomalyDetector.MODEL_CONFIGURATION,
            "feature_schema": list(AnomalyDetector.FEATURE_SCHEMA),
            "unique_model_versions": len(set(model_versions)),
        },
        "policy_anomaly_operating_points": {
            threshold: policy_name
            for threshold, policy_name in POLICY_THRESHOLD_NAMES.items()
        },
        "interpretation": (
            "Anomaly-score flag rates at these cutoffs are not overall policy response rates. "
            "The live policy also gates anomaly decisions on resource sensitivity and combines other features."
        ),
        "scenarios": scenario_summary,
        "limitations": [
            "All users, features, labels, and behavior distributions are synthetic and hand-specified.",
            "The shift classes are feature-distribution changes, not validated attacker behavior.",
            "Results are not production false-positive rates, threat detection rates, or model calibration evidence.",
            "The reported thresholds are diagnostic operating points; they are not trained or selected from holdout data.",
            "No project database or real access history is opened by this script.",
        ],
        "raw_samples_file": raw_path.name,
    }
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({
        "summary_file": str(summary_path),
        "raw_samples_file": str(raw_path),
        "sample_count": len(all_rows),
        "scenarios": scenario_summary,
        "unique_model_versions": len(set(model_versions)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
