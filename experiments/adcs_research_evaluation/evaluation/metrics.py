"""Comprehensive Evaluation Metrics for ADCS Research Experiments.

Computes Confusion Matrix, Accuracy, Precision, Recall, Specificity, F1-Score,
False Positive Rate (FPR), False Negative Rate (FNR), Balanced Accuracy,
ROC-AUC, PR-AUC, McNemar's Test for Paired Classifiers, and Bootstrap 95% Confidence Intervals.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import scipy.stats as stats


def compute_confusion_matrix(y_true: List[int], y_pred: List[int]) -> Dict[str, int]:
    """Calculate TP, FP, TN, FN from binary ground truth and predictions."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have identical length")

    tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 1)
    fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 1)
    tn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 0)
    fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 0)

    return {"TP": tp, "FP": fp, "TN": tn, "FN": fn}


def compute_classification_metrics(
    y_true: List[int],
    y_pred: List[int],
    y_scores: Optional[List[float]] = None
) -> Dict[str, Any]:
    """Compute complete suite of classification and diagnostic metrics."""
    cm = compute_confusion_matrix(y_true, y_pred)
    tp, fp, tn, fn = cm["TP"], cm["FP"], cm["TN"], cm["FN"]
    total = len(y_true)

    accuracy = (tp + tn) / total if total > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = (2.0 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0
    balanced_accuracy = (recall + specificity) / 2.0

    roc_auc = 0.5
    pr_auc = 0.0
    if y_scores and len(y_scores) == total:
        roc_auc = compute_roc_auc(y_true, y_scores)
        pr_auc = compute_pr_auc(y_true, y_scores)

    return {
        "TP": tp,
        "FP": fp,
        "TN": tn,
        "FN": fn,
        "Total": total,
        "Accuracy": round(accuracy, 4),
        "Precision": round(precision, 4),
        "Recall": round(recall, 4),
        "Specificity": round(specificity, 4),
        "F1_Score": round(f1, 4),
        "FPR": round(fpr, 4),
        "FNR": round(fnr, 4),
        "Balanced_Accuracy": round(balanced_accuracy, 4),
        "ROC_AUC": round(roc_auc, 4),
        "PR_AUC": round(pr_auc, 4),
    }


def compute_roc_auc(y_true: List[int], y_scores: List[float]) -> float:
    """Compute Area Under Receiver Operating Characteristic Curve (ROC-AUC) via Mann-Whitney U."""
    pos_scores = [s for yt, s in zip(y_true, y_scores) if yt == 1]
    neg_scores = [s for yt, s in zip(y_true, y_scores) if yt == 0]

    n_pos = len(pos_scores)
    n_neg = len(neg_scores)
    if n_pos == 0 or n_neg == 0:
        return 0.5

    all_pairs = sorted([(s, yt) for s, yt in zip(y_scores, y_true)], key=lambda x: x[0])
    rank_sum_pos = 0.0
    i = 0
    n = len(all_pairs)
    while i < n:
        j = i
        while j < n and all_pairs[j][0] == all_pairs[i][0]:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            if all_pairs[k][1] == 1:
                rank_sum_pos += avg_rank
        i = j

    u_stat = rank_sum_pos - (n_pos * (n_pos + 1)) / 2.0
    auc = u_stat / (n_pos * n_neg)
    return max(0.0, min(1.0, auc))


def compute_pr_auc(y_true: List[int], y_scores: List[float]) -> float:
    """Compute Area Under Precision-Recall Curve via trapezoidal integration."""
    thresholds = sorted(set(y_scores), reverse=True)
    if not thresholds:
        return 0.0

    precisions = []
    recalls = []

    for t in thresholds:
        y_pred = [1 if s >= t else 0 for s in y_scores]
        cm = compute_confusion_matrix(y_true, y_pred)
        tp, fp, fn = cm["TP"], cm["FP"], cm["FN"]
        p = tp / (tp + fp) if (tp + fp) > 0 else 1.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        precisions.append(p)
        recalls.append(r)

    recalls = [0.0] + recalls + [1.0]
    precisions = [1.0] + precisions + [precisions[-1] if precisions else 0.0]

    pr_pairs = sorted(zip(recalls, precisions), key=lambda x: x[0])
    area = 0.0
    for i in range(1, len(pr_pairs)):
        dr = pr_pairs[i][0] - pr_pairs[i-1][0]
        avg_p = (pr_pairs[i][1] + pr_pairs[i-1][1]) / 2.0
        area += dr * avg_p

    return max(0.0, min(1.0, area))


def compute_mcnemar_test(
    y_true: List[int],
    y_pred_target: List[int],
    y_pred_reference: List[int],
) -> Dict[str, Any]:
    """Perform McNemar's test for paired binary classification on identical samples.

    Constructs the 2x2 contingency table:
      - n00: both incorrect
      - n01: reference correct, target incorrect (b)
      - n10: target correct, reference incorrect (c)
      - n11: both correct
    Applies Edwards continuity correction: chi2 = (|b - c| - 1)^2 / (b + c).
    """
    if len(y_true) != len(y_pred_target) or len(y_true) != len(y_pred_reference):
        raise ValueError("All input arrays must have identical length")

    n = len(y_true)
    target_correct = [yt == yp for yt, yp in zip(y_true, y_pred_target)]
    ref_correct = [yt == yp for yt, yp in zip(y_true, y_pred_reference)]

    b = sum(1 for tc, rc in zip(target_correct, ref_correct) if not tc and rc)  # Ref correct, Target incorrect
    c = sum(1 for tc, rc in zip(target_correct, ref_correct) if tc and not rc)  # Target correct, Ref incorrect
    both_correct = sum(1 for tc, rc in zip(target_correct, ref_correct) if tc and rc)
    both_incorrect = sum(1 for tc, rc in zip(target_correct, ref_correct) if not tc and not rc)

    discordant = b + c
    if discordant == 0:
        return {
            "statistic": 0.0,
            "p_value": 1.0,
            "b": b,
            "c": c,
            "both_correct": both_correct,
            "both_incorrect": both_incorrect,
            "test_type": "Exact (No discordant pairs)",
            "statistically_significant_005": False,
        }

    if discordant < 25:
        # Exact two-tailed binomial test
        k = min(b, c)
        p_val = 2.0 * stats.binom.cdf(k, discordant, 0.5)
        p_val = min(1.0, p_val)
        stat = float(abs(b - c))
        test_type = "Exact Binomial"
    else:
        # Asymptotic Chi-Squared with Edwards continuity correction
        stat = ((abs(b - c) - 1.0) ** 2) / float(discordant)
        p_val = float(stats.chi2.sf(stat, df=1))
        test_type = "McNemar Chi-Square (Edwards corrected)"

    return {
        "statistic": round(stat, 4),
        "p_value": max(1e-16, p_val),
        "b": b,
        "c": c,
        "both_correct": both_correct,
        "both_incorrect": both_incorrect,
        "test_type": test_type,
        "statistically_significant_005": bool(p_val < 0.05),
        "statistically_significant_001": bool(p_val < 0.01),
    }


def compute_bootstrap_ci(
    y_true: List[int],
    y_pred: List[int],
    n_bootstraps: int = 1000,
    seed: int = 42,
    alpha: float = 0.05,
) -> Dict[str, Tuple[float, float]]:
    """Compute empirical 95% bootstrap confidence intervals for key metrics."""
    rng = np.random.RandomState(seed)
    n = len(y_true)
    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)

    f1_list = []
    acc_list = []
    fpr_list = []
    rec_list = []

    for _ in range(n_bootstraps):
        idx = rng.randint(0, n, size=n)
        yt_b = y_true_arr[idx]
        yp_b = y_pred_arr[idx]

        tp = np.sum((yt_b == 1) & (yp_b == 1))
        fp = np.sum((yt_b == 0) & (yp_b == 1))
        tn = np.sum((yt_b == 0) & (yp_b == 0))
        fn = np.sum((yt_b == 1) & (yp_b == 0))

        acc = (tp + tn) / n if n > 0 else 0.0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2.0 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

        f1_list.append(f1)
        acc_list.append(acc)
        fpr_list.append(fpr)
        rec_list.append(rec)

    lower_p = 100.0 * (alpha / 2.0)
    upper_p = 100.0 * (1.0 - alpha / 2.0)

    return {
        "F1_Score_CI": (round(float(np.percentile(f1_list, lower_p)), 4), round(float(np.percentile(f1_list, upper_p)), 4)),
        "Accuracy_CI": (round(float(np.percentile(acc_list, lower_p)), 4), round(float(np.percentile(acc_list, upper_p)), 4)),
        "Recall_CI": (round(float(np.percentile(rec_list, lower_p)), 4), round(float(np.percentile(rec_list, upper_p)), 4)),
        "FPR_CI": (round(float(np.percentile(fpr_list, lower_p)), 4), round(float(np.percentile(fpr_list, upper_p)), 4)),
    }
