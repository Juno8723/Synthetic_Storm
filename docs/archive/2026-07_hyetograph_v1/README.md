# First synthetic hyetograph version (v1, 2026-07-09) — archived 2026-12-15

The first hyetograph run, replaced on 2026-07-10 by the final NOAA-native database (Product A
`..._main_noaa_native_*` and Product B `..._full_temporal_sensitivity_*` in `data/01_atlas14_storms/`).
Its method and validation are described in the "First version (v1)" sections of
`scripts/02_atlas14_storms/README_hyetograph_generation.md` and
`data/01_atlas14_storms/gis/README_hyetograph_gis_outputs.md`. Kept for the record only; the scripts here still
contain their original (pre-archive) paths and are not used by the current pipeline.

| Folder | Contents |
|---|---|
| `scripts/` | v1 generator, temporal-pattern mapping, plots, validation, GIS export |
| `hyetographs/` | v1 long and summary tables |
| `hyetograph_templates/` | v1 parsed NOAA curve table (has the extra `noaa_quartile_or_group` column) |
| `gis/` | v1 GeoPackage and shapefiles |
| `figures/hyetographs_v1/` | v1 diagnostic figures |
| `metadata/` | v1 temporal-pattern mapping, file inventory, validation reports, and the v1 copy of the HUC8 temporal-area assignment (identical to the current `docs/metadata/huc8_temporal_distribution_assignment.csv`) |
