# M4 — drift report

- generated: `2026-12-09T21:11:05+00:00`
- source: `eia_api_v2`
- reference: `2026-07-19T00:00:00+00:00` → `2026-08-02T00:00:00+00:00` (1,344 rows)
- current: `2026-08-02T00:00:00+00:00` → `2026-12-09T20:00:00+00:00` (12,412 rows)


## Verdict: 🟡 **WATCH** (`R3b_distribution_without_measured_harm`)

3 distribution signals are alerting (feature, target, prediction), but the frozen model's error was measured over the same windows and did not degrade. Inputs moved and the model tracked them: that is drift worth watching, not proof the champion needs refitting.

Worst signal severity: `alert`. Retrain now? **no**.


| Drift type | Severity | Summary |
|---|---|---|
| feature | 🔴 alert | 17/21 feature(s) above PSI 0.2; worst is demand_roll_max_24h at PSI 23.029 |
| target | 🔴 alert | actual demand PSI 0.629, mean moved -10,351 MWh between the reference and current windows |
| prediction | 🔴 alert | forecast PSI 0.823, mean moved -12,709 MWh (label-free signal: available before the actuals arrive) |
| performance | 🟢 ok | MAE 2,840 -> 2,745 MWh (-3.3%), MAPE +0.15 pp |

### Worst features by PSI

| Feature | PSI | KS p | Severity |
|---|---:|---:|---|
| `demand_roll_max_24h` | 23.0292 | 0.00e+00 | alert |
| `demand_roll_mean_168h` | 5.5988 | 0.00e+00 | alert |
| `temp_roll_mean_24h` | 1.9832 | 0.00e+00 | alert |
| `demand_roll_min_24h` | 1.9223 | 0.00e+00 | alert |
| `demand_roll_std_24h` | 1.8972 | 0.00e+00 | alert |
| `demand_roll_mean_24h` | 1.7975 | 0.00e+00 | alert |
| `temp_lag_168h` | 1.5051 | 0.00e+00 | alert |
| `temp_last_1h` | 1.4933 | 0.00e+00 | alert |
