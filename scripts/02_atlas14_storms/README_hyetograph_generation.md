# Synthetic Hyetograph Generation

How the NOAA Atlas 14 rainfall depths are turned into synthetic hyetographs with the official NOAA Atlas 14
temporal distributions. Newest version first.

- 2026-07-10 — NOAA-native database (Product A and B), current
- 2026-07-09 — First version (v1), archived

---

## 2026-07-10 — NOAA-native database (Product A and B)

### Method
- Each Atlas 14 depth (one value per HUC8 / return period / duration) is distributed in time with a NOAA
  cumulative-percentage curve: `cumulative_rainfall(t) = rainfall_depth x cumulative_fraction(t)`,
  `incremental_rainfall(t) = cumulative_rainfall(t) - cumulative_rainfall(t-1)`. Units: inches.
- NOAA publishes five cases per duration: First-, Second-, Third-, Fourth-Quartile Case (quarter of the storm
  with the largest rainfall) and All Cases, each with nine percentile curves (10 %–90 %).
- Case labels used: `first_quartile_peak`, `second_quartile_peak`, `third_quartile_peak`,
  `fourth_quartile_peak`, `all_cases`. Each maps to exactly one NOAA case.
- Curves are used as published: Volume 9 on its 0.5-hour axis; Volume 2 on its 13-point percent-of-duration
  axis, rescaled to hours (`time_hour = percent_of_duration / 100 x duration_hour`). No interpolation or smoothing.

### Temporal distribution areas
- Volume 9 Area 1 = Mississippi Valley region (centroid ~-89.4°), Area 2 = Southeast region (~-81.7°).
- Each HUC8 is assigned to the area with the largest overlap (EPSG:5070 equal-area). All 58 Volume 9 HUC8s fall
  in Area 1.
- HUC8 06020004 (Sequatchie) uses Volume 2 ("general" area), the same volume as its rainfall depth.
- Four Tennessee-basin HUC8s (Upper Elk, Lower Elk, Middle Tennessee-Chickamauga, Lower Tennessee-Beech) lie
  mostly outside the Volume 9 temporal-area shapefile and are flagged `low_confidence_overlap_assignment`.

### Products
| Product | Curves | Scenarios | Use |
|---|---|---|---|
| A `*_main_noaa_native_*` | 50th percentile of the 5 cases | 7,080 (59 HUC8 x 6 RP x 4 durations x 5 cases) | HEC-HMS input |
| B `*_full_temporal_sensitivity_*` | all 45 curves (5 cases x 9 percentiles) | 63,720 | temporal-shape sensitivity |

### Inputs
- `data/01_atlas14_storms/atlas14_depth_tables/alabama_intersecting_full_huc8_atlas14_depths.csv`
- `data/01_atlas14_storms/storm_scenarios/atlas14_controlled_storm_scenarios_with_depths.csv`
- `data/raw/usgs_wbd_huc8/AlabamaHUC8.shp`
- `data/raw/atlas14_temporal_distributions/` (NOAA curve files and the Volume 9 temporal-area shapefile)

### Outputs
| Type | Files |
|---|---|
| Metadata (`docs/metadata/`) | `temporal_file_inventory.csv` (549 rows), `huc8_temporal_distribution_assignment.csv` (59), `main_noaa_native_temporal_curve_mapping.csv` (5), `full_sensitivity_temporal_curve_inventory.csv` (540), validation reports |
| Templates | `data/01_atlas14_storms/hyetograph_templates/atlas14_temporal_distribution_templates.csv` (19,440 rows) |
| Scenarios | `..._scenarios_main_noaa_native.csv` (7,080), `..._scenarios_full_temporal_sensitivity.csv` (63,720) |
| Hyetographs | `..._main_noaa_native_long.csv` (322,080), `_summary.csv` (7,080); `..._full_temporal_sensitivity_long.csv` (2,898,720, ~1.1 GB), `_summary.csv` (63,720) |
| GIS | `hyetograph_summary_main_noaa_native.gpkg` (1.6 GB), `hyetograph_summary_full_temporal_sensitivity.gpkg` (12.9 GB), representative shapefiles; see `data/01_atlas14_storms/gis/README_hyetograph_gis_outputs.md` |
| Figures | `data/01_atlas14_storms/figures/main_noaa_native/`, `data/01_atlas14_storms/figures/full_temporal_sensitivity/` |

### Run order
```
python scripts/01_download/inspect_atlas14_temporal_distribution_files.py
python scripts/02_atlas14_storms/assign_huc8_temporal_regions.py
python scripts/02_atlas14_storms/build_atlas14_temporal_templates.py
python scripts/02_atlas14_storms/create_main_noaa_native_scenarios.py
python scripts/02_atlas14_storms/generate_atlas14_hyetographs_main_noaa_native.py
python scripts/02_atlas14_storms/create_full_sensitivity_scenarios.py
python scripts/02_atlas14_storms/generate_atlas14_hyetographs_full_temporal_sensitivity.py
python scripts/02_atlas14_storms/export_hyetograph_gis_layers.py
python scripts/02_atlas14_storms/plot_hyetographs.py
python scripts/02_atlas14_storms/validate_hyetographs.py
python scripts/02_atlas14_storms/validate_hyetograph_gis_outputs.py
```

### Validation
- `validate_hyetographs.py` (16 checks per product, all pass): scenario count, mass balance (tolerance 0.02 in),
  final cumulative percent = 100, monotonicity, duration, no duplicate steps, depth equals the Atlas 14 table,
  required fields, Sequatchie on Volume 2, every Product B curve traceable to a NOAA curve.
- NOAA's published percentages are rounded to 2 decimals and show small dips near some curve tails
  (e.g. 99.67 → 99.66 → 99.67 %, Volume 9 / Area 1 / 96 h / Third-Quartile / 80th percentile). Curves are not
  smoothed; monotonicity is checked in percentage points (tolerance 0.05).
- `validate_hyetograph_gis_outputs.py` (16 + 15 checks, all pass): layers, feature counts, geometry, CRS, fields,
  full HUC8 geometry, shapefile field mapping. The 63,720-feature Product B layer is checked with attribute-only reads.

### Limitations
1. The Product B `_all` GIS layer (12.9 GB) is too large for desktop GIS; use the 15 representative layers or the CSVs.
2. Four Tennessee-basin HUC8s have a low-confidence temporal-area assignment (see above).
3. Volume 9 Area 2 curves are parsed but not used (no HUC8 is assigned there).

---

## 2026-07-09 — First version (v1)

> Archived in `docs/archive/2026-07_hyetograph_v1/` (scripts, tables, GIS layers, figures, validation reports).
> Replaced by the 2026-07-10 version.

- Used four labels: `early_peak` (First-Quartile Case), `late_peak` (Fourth-Quartile Case), `balanced` (All Cases)
  and `middle_peak`, all at the 50th percentile.
- `middle_peak` has two NOAA candidates (Second- and Third-Quartile Case) and no documented rule to choose one.
  It was left unresolved (`mapping_review_required`): 1,416 of 5,664 scenarios had no hyetograph.
- The 2026-07-10 version removes the issue by using the five NOAA case labels directly.
- Validation of the resolved 4,248 scenarios: 14 tabular and 15 GIS checks, all pass.
- Scripts (archived): `create_temporal_pattern_mapping.py`, `generate_atlas14_hyetographs.py`,
  `export_hyetograph_v1_gis_layers.py`, `plot_hyetographs_v1.py`, `validate_hyetographs_v1.py`,
  `validate_hyetograph_v1_gis_outputs.py`.
