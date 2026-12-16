# 2026-11 Cahaba TRITON first runs (superseded)

The first main-stem TRITON runs split the river into reaches D1–D6, each forced separately with HEC-HMS flow.
The flow was not continuous across the reach boundaries, so the runs were redone as one continuous model
(`data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/`). Everything here is kept for the record only.

| Folder | Contents |
|---|---|
| `triton_inputs/`, `triton_outputs/` | inputs and results of the first runs (HPC runs `cahaba_ms_D1`…`D6`) |
| `triton_inputs/setup/` | original reach file of the first runs (`domains_proposal.csv/.png`, `domains_threshold_sensitivity.csv`), read by the archived scripts |
| `scripts/` | scripts used only for these runs, incl. `compare_triton_gauge_inflow_mainstem_cases.py` (the current `scripts/` no longer import them) |
| `analysis_2026-12-01/` | TRITON tables from the 2026-12-01 analysis |
| `analysis_2026-12-03_comparison/` | flooded area of the final model vs. these runs, by reach |
| `reports_2026-11-20/` | figures made from these runs (2026-11-20) |
