# Inputs of the first Cahaba main-stem TRITON runs (superseded)

HMS gauge flows are applied at the gauge locations to model flooding on the main stem from Mountain Brook to Centreville,
with the river split into six reaches D1–D6. Results: `../triton_outputs/<case>/`.

## setup/
| File | Contents | Script |
|---|---|---|
| `domains_proposal.csv/.png`, `domains_threshold_sensitivity.csv` | reaches D1–D6 (stretch, downstream extension, size) | `build_triton_gauge_inflow_mainstem_setup.py` (first-run version) |

## hpc_inputs/
- `input/cahaba_ms_D1..D6/`: per reach DEM, Manning, source, observation and boundary files, plus a hydrograph and a cfg for each case.
  - `*_<case>.cfg`: depth output only (`print_option=h`); used for RP100_all.
  - `*_<case>_huv.cfg`: the same run with flow (QX/QY) output; used for the other cases (`make_triton_gauge_inflow_mainstem_huv_cfgs.py`).
- `run_cahaba_ms.sbatch`, `submit_cahaba_ms.sh`: job scripts; the run name is `<case>` or `<case>_huv`.
- `sources.csv`, `sections.csv`, `domain_inputs.csv`, `flows_summary.csv`, `domain_checks.png`: input descriptions and checks.
