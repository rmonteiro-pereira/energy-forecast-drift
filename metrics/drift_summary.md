# M4 — drift report

- generated: `2026-12-18T12:53:58+00:00`
- source: `eia_api_v2`
- reference: `2026-07-19T00:00:00+00:00` → `2026-08-02T00:00:00+00:00` (1,344 rows)
- current: `2026-08-02T00:00:00+00:00` → `2026-12-18T12:00:00+00:00` (13,252 rows)


## Verdict: 🟡 **WATCH** (`R3b_distribution_without_measured_harm`)

3 distribution signals are alerting (feature, target, prediction), but the frozen model's error was measured over the same windows and did not degrade. Inputs moved and the model tracked them: that is drift worth watching, not proof the champion needs refitting.

Worst signal severity: `alert`. Retrain now? **no**.


| Drift type | Severity | Summary |
|---|---|---|
| feature | 🔴 alert | 18/21 feature(s) above PSI 0.2; worst is demand_roll_max_24h at PSI 23.058 |
| target | 🔴 alert | actual demand PSI 0.593, mean moved -10,160 MWh between the reference and current windows |
| prediction | 🔴 alert | forecast PSI 0.809, mean moved -12,615 MWh (label-free signal: available before the actuals arrive) |
| performance | 🟢 ok | MAE 2,840 -> 2,799 MWh (-1.4%), MAPE +0.20 pp |

### Worst features by PSI

| Feature | PSI | KS p | Severity |
|---|---:|---:|---|
| `demand_roll_max_24h` | 23.0575 | 0.00e+00 | alert |
| `demand_roll_mean_168h` | 5.6784 | 0.00e+00 | alert |
| `temp_roll_mean_24h` | 2.1010 | 0.00e+00 | alert |
| `demand_roll_std_24h` | 2.0163 | 0.00e+00 | alert |
| `demand_roll_min_24h` | 1.7921 | 0.00e+00 | alert |
| `demand_roll_mean_24h` | 1.7423 | 0.00e+00 | alert |
| `temp_lag_168h` | 1.6251 | 0.00e+00 | alert |
| `temp_last_1h` | 1.6172 | 0.00e+00 | alert |
