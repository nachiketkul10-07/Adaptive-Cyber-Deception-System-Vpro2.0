"""Unit and Integration Tests for ADCS Research Evaluation Subsystem.

Verifies metric calculation accuracy, model execution, containment rate formulas,
CERT adapter mappings, and database isolation.
"""

from __future__ import annotations

import math
from pathlib import Path
import sys
import tempfile
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.adcs_research_evaluation.adapters.cert_adapter import CertAdapter
from experiments.adcs_research_evaluation.generators.access_request_generator import AccessRequestGenerator
from experiments.adcs_research_evaluation.models.fixed_threshold import FixedThresholdModel
from experiments.adcs_research_evaluation.models.adcs_without_isolation_forest import AdcsWithoutIsolationForestModel
from experiments.adcs_research_evaluation.models.full_adcs import FullAdcsModel
from experiments.adcs_research_evaluation.evaluation.metrics import (
    compute_classification_metrics,
    compute_confusion_matrix,
    compute_pr_auc,
    compute_roc_auc,
    compute_mcnemar_test,
    compute_bootstrap_ci,
)
from experiments.adcs_research_evaluation.evaluation.containment import calculate_containment_metrics


def test_metrics_hand_calculated_fixture():
    # 3 TP, 1 FP, 4 TN, 2 FN
    y_true = [1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
    y_pred = [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]
    y_scores = [0.9, 0.85, 0.8, 0.3, 0.2, 0.7, 0.1, 0.15, 0.2, 0.05]

    cm = compute_confusion_matrix(y_true, y_pred)
    assert cm == {"TP": 3, "FP": 1, "TN": 4, "FN": 2}

    metrics = compute_classification_metrics(y_true, y_pred, y_scores)
    assert metrics["Accuracy"] == 0.7000
    assert metrics["Precision"] == round(3.0 / 4.0, 4)  # 0.75
    assert metrics["Recall"] == round(3.0 / 5.0, 4)     # 0.60
    assert metrics["Specificity"] == round(4.0 / 5.0, 4) # 0.80
    assert metrics["FPR"] == round(1.0 / 5.0, 4)         # 0.20
    assert metrics["FNR"] == round(2.0 / 5.0, 4)         # 0.40
    assert metrics["Balanced_Accuracy"] == 0.7000
    assert metrics["ROC_AUC"] > 0.80


def test_containment_metrics_formula():
    records = [
        {"ground_truth_label": 1, "response_mode": "DECOY", "scenario": "S1", "auth_status": "AUTHORIZED"},
        {"ground_truth_label": 1, "response_mode": "MODIFIED", "scenario": "S1", "auth_status": "AUTHORIZED"},
        {"ground_truth_label": 1, "response_mode": "ORIGINAL", "scenario": "S2", "auth_status": "AUTHORIZED"},  # Exposure
        {"ground_truth_label": 1, "response_mode": "BLOCK", "scenario": "S2", "auth_status": "STATIC_DENIAL"},
        {"ground_truth_label": 0, "response_mode": "ORIGINAL", "scenario": "BENIGN", "auth_status": "AUTHORIZED"},
    ]
    res = calculate_containment_metrics(records, "TestModel")
    assert res["total_malicious_requests"] == 4
    assert res["contained_requests"] == 3
    assert res["exposed_requests"] == 1
    assert res["behavioral_contained_requests"] == 2
    assert res["static_authorization_denied_requests"] == 1
    assert res["safe_content_containment_rate_pct"] == 75.0
    assert res["original_content_exposure_rate_pct"] == 25.0
    assert res["scenario_breakdown"]["S1"]["containment_rate_pct"] == 100.0
    assert res["scenario_breakdown"]["S2"]["containment_rate_pct"] == 50.0


def test_mcnemar_statistical_test():
    # Target and reference binary outcomes on identical ground truth
    y_true = [1] * 100 + [0] * 100
    # Model target has 10 errors, Model ref has 30 errors, with discordant pairs
    y_target = [1] * 95 + [0] * 5 + [0] * 95 + [1] * 5
    y_ref = [1] * 70 + [0] * 30 + [0] * 90 + [1] * 10

    res = compute_mcnemar_test(y_true, y_target, y_ref)
    assert res["statistically_significant_005"] is True
    assert "statistic" in res
    assert "p_value" in res
    assert res["test_type"] == "McNemar Chi-Square (Edwards corrected)"


def test_access_request_generator_deterministic():
    gen1 = AccessRequestGenerator(seed=42)
    reqs1 = gen1.generate_test_requests(total_requests=50, malicious_ratio=0.3)

    gen2 = AccessRequestGenerator(seed=42)
    reqs2 = gen2.generate_test_requests(total_requests=50, malicious_ratio=0.3)

    assert len(reqs1) == 50
    assert [r["request_id"] for r in reqs1] == [r["request_id"] for r in reqs2]
    assert [r["ground_truth_label"] for r in reqs1] == [r["ground_truth_label"] for r in reqs2]
    assert sum(r["ground_truth_label"] for r in reqs1) == 15


def test_three_models_execution_and_schema():
    gen = AccessRequestGenerator(seed=123)
    baselines = gen.generate_baseline_history(events_per_user=10)
    reqs = gen.generate_test_requests(total_requests=20, malicious_ratio=0.25)

    mod_a = FixedThresholdModel()
    mod_b = AdcsWithoutIsolationForestModel()
    mod_c = FullAdcsModel(baseline_history=baselines)

    for r in reqs:
        out_a = mod_a.evaluate_request(r)
        out_b = mod_b.evaluate_request(r)
        out_c = mod_c.evaluate_request(r)

        assert out_a["model_name"] == "Model_A_Fixed_Threshold"
        assert out_b["model_name"] == "Model_B_ADCS_No_IF"
        assert out_c["model_name"] == "Model_C_Full_ADCS"

        assert out_a["predicted_label"] in (0, 1)
        assert out_b["predicted_label"] in (0, 1)
        assert out_c["predicted_label"] in (0, 1)

        assert out_a["response_mode"] in ("ALLOW", "BLOCK")
        assert out_b["response_mode"] in ("ORIGINAL", "MODIFIED", "DECOY")
        assert out_c["response_mode"] in ("ORIGINAL", "MODIFIED", "DECOY")


def test_cert_adapter_parsing_and_mapping():
    adapter = CertAdapter()
    insiders = adapter.load_insiders()
    assert len(insiders) > 0
    assert any(i["user"] == "CSF0929" for i in insiders)

    mapped_requests = adapter.generate_cert_evaluation_requests(max_requests=100, normal_ratio=0.7)
    assert len(mapped_requests) == 100
    assert any(r["ground_truth_label"] == 1 for r in mapped_requests)
    assert any(r["ground_truth_label"] == 0 for r in mapped_requests)


def test_preserved_databases_not_touched():
    import hashlib
    data_dir = Path(__file__).resolve().parents[1] / "data"
    db_path = data_dir / "adcs.db"
    backup_path = data_dir / "adcs_backup.db"

    assert db_path.exists(), "data/adcs.db must exist"
    assert backup_path.exists(), "data/adcs_backup.db must exist"

    # Known protected hashes
    expected_db_sha256 = "BDC3E4176B10038FABCC1CA72BD48917B3F8518C21BFCA4260E95A6AFE8C48F6"
    expected_backup_sha256 = "91B7B81FC1FFCE3F41113C2AA9F1FC8A9E2604AE7F4FB03623D10A7158FC5B66"

    actual_db_sha256 = hashlib.sha256(db_path.read_bytes()).hexdigest().upper()
    actual_backup_sha256 = hashlib.sha256(backup_path.read_bytes()).hexdigest().upper()

    assert actual_db_sha256 == expected_db_sha256, "data/adcs.db has been modified!"
    assert actual_backup_sha256 == expected_backup_sha256, "data/adcs_backup.db has been modified!"
