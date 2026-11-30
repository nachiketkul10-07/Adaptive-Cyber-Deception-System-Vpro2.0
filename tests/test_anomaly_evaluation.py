import json

import pytest

from experiments.evaluate_anomaly_detector import THRESHOLDS, _auc, evaluate_trial


def test_auc_handles_ordering_and_tied_scores():
    assert _auc([0.8, 0.9], [0.1, 0.2]) == 1.0
    assert _auc([0.1, 0.2], [0.8, 0.9]) == 0.0
    assert _auc([0.5], [0.5]) == 0.5
    assert _auc([], [0.5]) is None


def test_synthetic_holdout_trial_is_reproducible_and_uses_actual_detector():
    pytest.importorskip("numpy")
    pytest.importorskip("sklearn")

    first_rows, first_metrics, first_model = evaluate_trial(1, 20261020, 10, 4)
    second_rows, second_metrics, second_model = evaluate_trial(1, 20261020, 10, 4)
    _, _, changed_model = evaluate_trial(1, 20261021, 10, 4)

    assert first_rows == second_rows
    assert first_metrics == second_metrics
    assert first_model["model_version"] == second_model["model_version"]
    assert first_model["model_version"] != changed_model["model_version"]
    assert len(first_rows) == 4 * 4
    assert all(row["model_available"] for row in first_rows)
    assert set(row["scenario"] for row in first_rows) == {
        "BENIGN_HOLDOUT", "OFF_HOURS_SHIFT", "BURST_FREQUENCY_SHIFT", "HIGH_SENSITIVITY_SHIFT"
    }
    live_cutoffs = {"0.95", "0.99"}
    assert live_cutoffs.issubset({str(threshold) for threshold in THRESHOLDS})
    assert all(live_cutoffs.issubset(json.loads(row["flagged_at_thresholds"])) for row in first_rows)
