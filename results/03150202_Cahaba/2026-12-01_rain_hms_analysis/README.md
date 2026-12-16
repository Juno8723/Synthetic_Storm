# Cahaba rainfall, HEC-HMS and observed-flow analysis

Newest version first.

## 2026-12-01

Inputs: the 7,080 Atlas 14 storms, HEC-HMS results for 7 cases at 6 USGS gauges, and USGS observed flow.
No TRITON results are used here. Scripts are in `scripts/06_analysis/`. Each takes the output folder as an argument.
Run them in the order of the table: later scripts read earlier outputs.

| Files | Contents | Script |
|---|---|---|
| `rain_scenarios.csv`, `rain_huc8_100yr.csv`, `hms_metrics.csv` | storm checks, 100-yr rainfall by HUC8, HMS peak flow, runoff depth and peak time (7 cases x 6 gauges) | `analyze_rain_and_hms.py` |
| `hms_structure_params.csv`, `hms_structure_loo.csv`, `ensemble120_flow_estimates.csv` | loss and response model fitted to the HMS results, leave-one-out check, flow estimates for the other 120 storms | `fit_hms_response.py` |
| `ensemble120_winners.csv`, `ensemble120_robustness_estimates.csv`, `hms_volume_loo.csv` | stability of the storm ranking among the 120 estimates | `check_storm_ranking_robustness.py` |
| `loss_sensitivity.csv` | sensitivity to the loss rate | `check_loss_rate_sensitivity.py` |
| `observed_exceedance.csv` | USGS annual peaks above the HMS peaks | `compare_hms_peaks_with_observed.py` |
| `observed_peak_frequency.csv`, `observed_peak_seasonality.csv`, `observed_empirical_return_period.csv`, `observed_7day_volume.csv`, `flood_frequency_check.csv` | observed flood frequency (LP3, GEV) and trend, seasonality, empirical return period, 7-day volume, HMS peaks vs LP3 | `analyze_observed_extremes.py` |
| `rain_cahaba_depth_duration.csv`, `rain_state_depth_duration.csv`, `hms_specific_discharge.csv` | rainfall depth-duration (Cahaba, statewide), specific discharge | `analyze_observed_extremes.py` |

### Key results
1. **HMS response:** initial loss 13.0 mm, constant loss 3.88 mm/h, linear response. Leave-one-out error: peak <= 1.9 %, peak time <= 1 h, NSE >= 0.997 (`hms_structure_loo.csv`). The same model reproduces the 6-hr and 96-hr cases. The parameters are fitted to the HMS output, not read from the HMS project.
2. **120 storms:** for return periods >= 50 yr the 24-hr Second-Quartile storm gives the highest peak at all six gauges (by 2.3–6.3 %) and the largest volume; unchanged in 48/48 leave-one-out refits. For 5–10 yr the 12-hr Second-Quartile storm ranks first.
3. **Loss rate:** the 24-hr Second-Quartile storm stays first for 2.5–5 mm/h (144/144). With zero loss, the 96-hr Third-Quartile storm ranks first at Centreville.
4. **Frequency:** HMS 10-yr peaks are 38–59 % of the observed LP3 10-yr flow; 100-yr 0.67–1.20 and 500-yr 0.92–1.74 times LP3. Rainfall and flood return periods differ.
