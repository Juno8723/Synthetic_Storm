# Cahaba TRITON flood maps: cases, structures, FEMA comparison

Newest version first.

## 2026-12-03

Inputs: TRITON maps of the 7 cases (`data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem/<case>/maps/`),
USA Structures, FEMA NFHL. Scripts are in `scripts/06_analysis/`; shared paths and the case list are in
`settings_03150202_cahaba.py`.

| Files | Contents | Script |
|---|---|---|
| `case_table.csv`, `depth_classes.csv`, `recurrence.csv`, `observed_return_period.csv`, `observed_peaks_ranked.csv` | flooded area and depth classes by case, number of cases flooding each cell, observed peaks and their return periods | `analyze_flood_cases.py` |
| `structures/` | flooded structures by case, by 2 km, by zone and occupancy | `structure_exposure.py` |
| `structures_grouped/` | structures in nested zones by case group | `structure_exposure_grouped.py` |
| `fema/` | TRITON extent vs FEMA 1 % and 0.2 % zones (whole main stem and by 2 km) | `compare_fema_nfhl.py` |

GIS layers of these results: `export_floodmap_gis.py`, `export_exposure_gis.py`, `export_fema_gis.py`.

Note: rerunning `structure_exposure.py` with the current inputs gives 128 flooded structures for `RP500_all`
instead of the stored 126. The stored tables are kept; the difference has not been traced.
