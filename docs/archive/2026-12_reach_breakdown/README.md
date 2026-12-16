# Reach breakdown of the Cahaba TRITON results (moved here 2026-12-15)

The current model treats the main stem (Mountain Brook 0 km → Centreville 123.9 km) as one piece, and the
current outputs report the whole main stem only. These files are the earlier breakdown of the same results
into six stretches (labels D1–D6, inherited from the first runs) and their comparison with the first runs.
Kept for the record only; nothing in `scripts/` reads them.

| File | Contents |
|---|---|
| `<case>/cahaba_ss_<case>_area_by_reach.csv` | flooded area by stretch, with the first-run area |
| `<case>/cahaba_ss_<case>_reach.tif` (+ `.ovr` for RP100_all) | stretch number of each mapped cell |
| `<case>/wse_by_reach.csv` | max water level minus the first run, by stretch |
| `recurrence_by_reach.csv` | number of the 7 cases flooding each cell, by stretch (from `results/03150202_Cahaba/2026-12-03_flood_structures_fema/`) |
