# GIS Outputs of the Synthetic Hyetographs

GIS layers (GeoPackage + shapefiles) of the synthetic hyetograph database. Each version or product is a dated section below, newest first; add a new section at the top for the next version.

Contents:
- 2026-07-10 — Product A: main NOAA-native 50th-percentile set (current)
- 2026-07-10 — Product B: full NOAA temporal sensitivity set (current)
- 2026-07-09 — First version (v1), archived

---

## 2026-07-10 — Product A: main NOAA-native 50th-percentile set

GIS layers of **Product A**, the HEC-HMS input set: the five NOAA Atlas 14
temporal cases (First/Second/Third/Fourth-Quartile Case, All Cases), each at
the 50th-percentile (median) curve.

**These are synthetic storm hyetograph summary maps, not flood inundation
maps.** They show design rainfall depth and its timing/shape by watershed;
they say nothing about flood extent, depth, or timing at any location.

**All HUC8 polygons are full Alabama-intersecting HUC8 watersheds, not
Alabama-clipped polygons**. CRS: `EPSG:26916` (NAD83 / UTM Zone 16N).

### GeoPackage: `hyetograph_summary_main_noaa_native.gpkg` (1.6 GB)

| Layer | Content | Features |
|---|---|---|
| `huc8_temporal_distribution_assignment` | Each HUC8's assigned NOAA temporal distribution area/volume | 59 |
| `hyetograph_summary_main_noaa_native_all` | One feature per scenario (all 5 cases x 6 RP x 4 dur x 59 HUC8) | 7,080 |
| `hyeto_100yr_24hr_first_quartile_peak_p50` | 100-yr/24-hr, First-Quartile Case, P50 | 59 |
| `hyeto_100yr_24hr_second_quartile_peak_p50` | 100-yr/24-hr, Second-Quartile Case, P50 | 59 |
| `hyeto_100yr_24hr_third_quartile_peak_p50` | 100-yr/24-hr, Third-Quartile Case, P50 | 59 |
| `hyeto_100yr_24hr_fourth_quartile_peak_p50` | 100-yr/24-hr, Fourth-Quartile Case, P50 | 59 |
| `hyeto_100yr_24hr_all_cases_p50` | 100-yr/24-hr, All Cases, P50 | 59 |
| `hyeto_100yr_6hr_second_quartile_peak_p50` | 100-yr/6-hr, Second-Quartile Case, P50 | 59 |
| `hyeto_100yr_6hr_third_quartile_peak_p50` | 100-yr/6-hr, Third-Quartile Case, P50 | 59 |
| `hyeto_100yr_12hr_second_quartile_peak_p50` | 100-yr/12-hr, Second-Quartile Case, P50 | 59 |
| `hyeto_100yr_12hr_third_quartile_peak_p50` | 100-yr/12-hr, Third-Quartile Case, P50 | 59 |
| `hyeto_100yr_96hr_all_cases_p50` | 100-yr/96-hr, All Cases, P50 | 59 |
| `hyeto_500yr_24hr_all_cases_p50` | 500-yr/24-hr, All Cases, P50 | 59 |

#### Fields

`huc8_id`, `huc8_name`, `return_period_year`, `duration_hour`,
`temporal_case_final`, `noaa_temporal_case`, `noaa_percentile_or_curve`,
`rainfall_depth`, `max_incremental_rainfall`,
`time_of_max_incremental_rainfall`, `number_of_time_steps`,
`time_step_hour`, `temporal_distribution_area`,
`temporal_distribution_region_name`, `status` (plus additional fields on
`huc8_temporal_distribution_assignment`).

### Shapefiles: `shapefiles_main_noaa_native/`

The assignment layer and the 11 representative scenario layers (the
7,080-feature `_all` layer is in the GeoPackage only).

#### Shapefile field-name mapping (10-character DBF limit)

**`huc8_temporal_distribution_assignment.shp`:**

| Full field name | Shapefile field |
|---|---|
| `huc8_id` | `huc8_id` |
| `huc8_name` | `huc8_name` |
| `atlas14_volume_rainfall_depth` | `a14v_rain` |
| `atlas14_volume_temporal_distribution` | `a14v_temp` |
| `temporal_distribution_area` | `tda_area` |
| `temporal_distribution_region_name` | `tda_name` |
| `temporal_region_assignment_method` | `tda_method` |
| `assigned_overlap_area` | `ovl_area` |
| `total_huc8_area` | `tot_area` |
| `assigned_overlap_fraction` | `ovl_frac` |
| `secondary_temporal_distribution_area` | `sec_area` |
| `secondary_overlap_fraction` | `sec_frac` |
| `geometry_scope` | `geom_scope` |
| `selection_rule` | `sel_rule` |
| `state_clipped` | `state_clip` |
| `status` | `status` |
| `notes` | `notes` |

**`hyeto_*.shp`** (representative scenario layers):

| Full field name | Shapefile field |
|---|---|
| `huc8_id` | `huc8_id` |
| `huc8_name` | `huc8_name` |
| `return_period_year` | `return_prd` |
| `duration_hour` | `duration_h` |
| `temporal_case_final` | `temp_case` |
| `noaa_temporal_case` | `noaa_case` |
| `noaa_percentile_or_curve` | `noaa_pctl` |
| `rainfall_depth` | `rain_depth` |
| `max_incremental_rainfall` | `max_incr` |
| `time_of_max_incremental_rainfall` | `t_max_incr` |
| `number_of_time_steps` | `n_tsteps` |
| `time_step_hour` | `tstep_hr` |
| `temporal_distribution_area` | `tda_area` |
| `temporal_distribution_region_name` | `tda_name` |
| `status` | `status` |

### Opening in QGIS

`Layer -> Add Layer -> Add Vector Layer...` -> browse to
`hyetograph_summary_main_noaa_native.gpkg` -> pick a layer. Start
with `hyeto_100yr_24hr_all_cases_p50`. `Properties -> Symbology ->
Graduated`, field = `rainfall_depth` or `max_incremental_rainfall`,
sequential color ramp.

### Opening in ArcGIS Pro

Catalog pane -> browse to the `.gpkg` -> expand -> drag layer to map.
Symbology pane -> Graduated Colors -> field = `rainfall_depth` or
`max_incremental_rainfall`.

### Recommended map variables

`rainfall_depth`, `max_incremental_rainfall`,
`time_of_max_incremental_rainfall`, `temporal_distribution_area`,
`noaa_temporal_case`, `noaa_percentile_or_curve`.

### Suggested figure captions

- `hyeto_100yr_24hr_all_cases_p50`: "100-year, 24-hour design storm, NOAA
  Atlas 14 All-Cases 50th-percentile temporal distribution, full HUC8
  watershed rainfall depth (inches). Full Alabama-intersecting HUC8
  polygons, not Alabama-clipped."
- `hyeto_100yr_24hr_first_quartile_peak_p50` (and second/third/fourth):
  "100-year, 24-hour design storm, NOAA Atlas 14 [First/Second/Third/
  Fourth]-Quartile Case, 50th-percentile curve."

### Not a flood inundation map

Every layer here describes design rainfall depth and its timing,
aggregated to full HUC8 watersheds - not flood inundation extent, depth,
or arrival time.

---

## 2026-07-10 — Product B: full NOAA temporal sensitivity set

GIS layers of **Product B**: every NOAA Atlas 14 temporal percentile curve
(5 cases x 9 percentiles = 45 curves per HUC8/return period/duration), for
temporal-shape sensitivity analysis. Product A is the HEC-HMS input.

**These are synthetic storm hyetograph summary maps, not flood inundation
maps.** **All HUC8 polygons are full Alabama-intersecting HUC8 watersheds,
not Alabama-clipped polygons.** CRS: `EPSG:26916` (NAD83 / UTM Zone 16N).

### Important: file size

**`hyetograph_summary_full_temporal_sensitivity.gpkg` is approximately
12.9 GB.** This is dominated by the `hyetograph_summary_full_temporal_sensitivity_all`
layer, which duplicates the full HUC8 polygon geometry across all 63,720
scenario features (59 HUC8 x 6 return periods x 4 durations x 45 curves).
**Loading the `_all` layer directly in
QGIS/ArcGIS Pro will be slow and is not recommended** for routine use -
prefer the 15 representative layers below for visualization, and use the
tabular CSVs
(`data/01_atlas14_storms/storm_scenarios/atlas14_controlled_storm_scenarios_full_temporal_sensitivity.csv`,
`data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_full_temporal_sensitivity_summary.csv`)
for bulk analysis instead of the spatial `_all` layer. If you need a
spatial view of a specific scenario subset, filter in GIS software by
attribute (e.g. `return_period_year = 100 AND duration_hour = 24`) rather
than rendering all 63,720 features at once.

### GeoPackage: `hyetograph_summary_full_temporal_sensitivity.gpkg` (~12.9 GB)

| Layer | Content | Features |
|---|---|---|
| `hyetograph_summary_full_temporal_sensitivity_all` | One feature per scenario (all 45 curves x 6 RP x 4 dur x 59 HUC8) | 63,720 |
| `hyeto_100yr_24hr_q1_p10` ... `q4_p90`, `all_cases_p10/p50/p90` | 100-yr/24-hr representative subset: 5 NOAA cases (q1=First-Quartile ... q4=Fourth-Quartile, all_cases=All Cases) x 3 percentiles (10%, 50%, 90%) | 59 each (15 layers) |

#### Fields

Same schema as Product A's representative layers: `huc8_id`, `huc8_name`,
`return_period_year`, `duration_hour`, `temporal_case_final`,
`noaa_temporal_case`, `noaa_percentile_or_curve`, `rainfall_depth`,
`max_incremental_rainfall`, `time_of_max_incremental_rainfall`,
`number_of_time_steps`, `time_step_hour`, `temporal_distribution_area`,
`temporal_distribution_region_name`, `status`.

### Shapefiles: `shapefiles_full_temporal_sensitivity/`

The 15 representative layers only (the 63,720-feature `_all` layer is in
the GeoPackage only).

#### Shapefile field-name mapping (10-character DBF limit)

Identical mapping to Product A's `hyeto_*.shp` layers:

| Full field name | Shapefile field |
|---|---|
| `huc8_id` | `huc8_id` |
| `huc8_name` | `huc8_name` |
| `return_period_year` | `return_prd` |
| `duration_hour` | `duration_h` |
| `temporal_case_final` | `temp_case` |
| `noaa_temporal_case` | `noaa_case` |
| `noaa_percentile_or_curve` | `noaa_pctl` |
| `rainfall_depth` | `rain_depth` |
| `max_incremental_rainfall` | `max_incr` |
| `time_of_max_incremental_rainfall` | `t_max_incr` |
| `number_of_time_steps` | `n_tsteps` |
| `time_step_hour` | `tstep_hr` |
| `temporal_distribution_area` | `tda_area` |
| `temporal_distribution_region_name` | `tda_name` |
| `status` | `status` |

`temporal_case_final` naming: `q1`/`q2`/`q3`/`q4` = NOAA
First/Second/Third/Fourth-Quartile Case; `all_cases` = NOAA All Cases;
`p10`/`p50`/`p90` = the 10th/50th/90th percentile curve.

### Opening in QGIS / ArcGIS Pro

Same procedure as Product A above, but **load one
representative layer at a time**, not `hyetograph_summary_full_temporal_sensitivity_all`.

### Recommended map variables

`rainfall_depth`, `max_incremental_rainfall`,
`time_of_max_incremental_rainfall`, `temporal_distribution_area`,
`noaa_temporal_case`, `noaa_percentile_or_curve` - use the last two to
facet/compare percentile sensitivity within a case.

### Suggested figure captions

- `hyeto_100yr_24hr_q2_p10` vs `hyeto_100yr_24hr_q2_p90`: "100-year,
  24-hour, NOAA Second-Quartile Case, 10th- vs. 90th-percentile temporal
  distribution curves - illustrates within-case timing uncertainty."
- `hyetograph_summary_full_temporal_sensitivity_all` (if filtered before
  display): "Full NOAA Atlas 14 temporal-curve sensitivity archive,
  [return period]-year/[duration]-hour subset."

### Not a flood inundation map

Every layer here describes design rainfall depth and its timing,
aggregated to full HUC8 watersheds - not flood inundation extent, depth,
or arrival time.

---

## 2026-07-09 — First version (v1)

> Archived in `docs/archive/2026-07_hyetograph_v1/` (`gis/hyetograph_summary_v1.gpkg`, `gis/shapefiles_hyetograph_v1/`).
> Replaced by the 2026-07-10 version.

- 10 layers: the temporal-area assignment, all 5,664 scenarios, and 8 representative layers labelled
  `early_peak`, `middle_peak`, `late_peak` and `balanced`.
- The four `middle_peak` layers have null `max_incremental_rainfall` and `time_of_max_incremental_rainfall`
  (mapping unresolved; see `scripts/02_atlas14_storms/README_hyetograph_generation.md`).
- Field names as in Product A, with `temporal_pattern` (shapefile `temp_ptrn`) instead of the NOAA case fields.
