# M4 — drift report

- generated: `2026-12-06T15:44:25+00:00`
- source: `eia_api_v2`
- reference: `2026-07-19T00:00:00+00:00` → `2026-08-02T00:00:00+00:00` (1,344 rows)
- current: `2026-08-02T00:00:00+00:00` → `2026-12-06T14:00:00+00:00` (12,100 rows)


## Verdict: 🟡 **WATCH** (`R3b_distribution_without_measured_harm`)

3 distribution signals are alerting (feature, target, prediction), but the frozen model's error was measured over the same windows and did not degrade. Inputs moved and the model tracked them: that is drift worth watching, not proof the champion needs refitting.

Worst signal severity: `alert`. Retrain now? **no**.


| Drift type | Severity | Summary |
|---|---|---|
| feature | 🔴 alert | 17/21 feature(s) above PSI 0.2; worst is demand_roll_max_24h at PSI 23.018 |
| target | 🔴 alert | actual demand PSI 0.624, mean moved -10,270 MWh between the reference and current windows |
| prediction | 🔴 alert | forecast PSI 0.809, mean moved -12,595 MWh (label-free signal: available before the actuals arrive) |
| performance | 🟢 ok | MAE 2,840 -> 2,730 MWh (-3.9%), MAPE +0.13 pp |

### Worst features by PSI

| Feature | PSI | KS p | Severity |
|---|---:|---:|---|
| `demand_roll_max_24h` | 23.0179 | 0.00e+00 | alert |
| `demand_roll_mean_168h` | 5.5676 | 0.00e+00 | alert |
| `temp_roll_mean_24h` | 1.9369 | 0.00e+00 | alert |
| `demand_roll_min_24h` | 1.8772 | 0.00e+00 | alert |
| `demand_roll_std_24h` | 1.8505 | 0.00e+00 | alert |
| `demand_roll_mean_24h` | 1.7502 | 0.00e+00 | alert |
| `temp_lag_168h` | 1.4582 | 0.00e+00 | alert |
| `temp_last_1h` | 1.4449 | 0.00e+00 | alert |
