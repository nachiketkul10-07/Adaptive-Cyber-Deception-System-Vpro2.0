# ADCS scenario evaluation

`run_scenario_evaluation.py` runs the roadmap scenarios through the real FastAPI `/files/access` route using synthetic users and resources. It sets `ADCS_DB_PATH` and `ADCS_ORIGINALS_PATH` before importing the application, and writes generated decoys and the SQLite database under a disposable temporary directory. It does not open or modify `data/adcs.db` or `data/adcs_backup.db`.

Run from the repository root with the project's audit virtual environment:

```powershell
& '.\.venv-adcs-audit\Scripts\python.exe' experiments\run_scenario_evaluation.py --trials 20 --seed 20261020
```

The evaluator saves raw per-trial CSV and a summary JSON under `experiments/results/`. Each trial uses deterministic bounded variations and a seeded decision draw. The harness aligns its injected feature clock with persisted event timestamps and correlates each response to the newly persisted event ID, including when several deterministic requests share one timestamp. Scenario 3 uses an injected server-side CIDR map and a synthetic TestClient peer address; the conflicting client body location is ignored. A separate authenticated API test exercises forwarding-chain resolution through an explicitly configured synthetic proxy. This demonstrates configured network-label handling, not a real geolocation service. Scenario 6 records risk-history escalation and automatic trust feedback separately. The results are engineering checks of synthetic fixtures and in-process API execution, not real-user detection efficacy, deployment performance, a penetration test, or statistical evidence about production. TXT decoy timing does not represent other formats.

## Synthetic anomaly holdout

`evaluate_anomaly_detector.py` trains the actual per-user `AnomalyDetector` on independently generated LOW/ORIGINAL events, then evaluates separate holdout cohorts for ordinary behavior and off-hours, burst-frequency, and high-sensitivity shifts. It reports ROC AUC against the benign holdout and flag rates at several fixed score thresholds, including benign false-positive rates. The input distributions are explicit in the script, and each raw sample includes the trial seed and model-version fingerprint.

```powershell
& '.\.venv-adcs-audit\Scripts\python.exe' experiments\evaluate_anomaly_detector.py --trials 20 --train-size 40 --holdout-size 100 --seed 20261020
```

This is a synthetic separability experiment only. Shift classes are not validated attacker behavior; its operating points are diagnostic and are not calibrated or selected against the holdout. Do not present these rates as production efficacy or as a substitute for representative held-out data.

## Audit append scaling

`benchmark_audit_chain.py` measures audit append and full verification time against a disposable SQLite database. An optional `--temp-root` keeps temporary DB files under a caller-selected writable location; `--output` writes a new JSON result file and refuses to overwrite an existing file.

```powershell
& '.\.venv-adcs-audit\Scripts\python.exe' experiments\benchmark_audit_chain.py `
  --rows 2000 --checkpoints 500,1000,2000 `
  --temp-root .adcs-audit-benchmark-tmp `
  --output experiments\results\adcs_audit_append_benchmark_RUN_TIMESTAMP.json
```

The 2026-10-20 local run is recorded in `results/adcs_audit_append_benchmark_20261020T121423Z.json`. On this Windows 11 / Python 3.12.10 workspace, 2,000 synthetic appends took 24.73 seconds (80.87 average appends/second); the timed append loop includes a full audit-chain scan before every write. One full verification after 2,000 rows took 25.3 ms. Cumulative throughput fell from 158.92 appends/second at 500 rows to 80.87 at 2,000, consistent with linear work per append and quadratic total append cost. This single-process measurement is diagnostic only and does not predict production or concurrent performance. Do not remove integrity checks based on this benchmark; a faster design must preserve tested tamper detection and failure-closed behavior.
