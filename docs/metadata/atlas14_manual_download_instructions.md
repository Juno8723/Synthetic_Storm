# NOAA Atlas 14 GIS Grid - Manual Download Instructions
This file documents how to manually obtain the official NOAA Atlas 14 precipitation-frequency GIS grids for Volume 9 (Southeastern States, covers Alabama) in case the automated download in `scripts/01_download/download_or_register_atlas14_grids.py` cannot reach the network in a given environment.
## Official source
- Directory: https://hdsc.nws.noaa.gov/pub/hdsc/data/se/
- Landing page describing the dataset: https://hdsc.nws.noaa.gov/pfds/pfds_gis.html
- Region metadata (CRS, units, methodology): https://hdsc.nws.noaa.gov/pub/hdsc/docs/metadata/se_metadata.xml
## Naming convention
`se<return_period>yr<duration_code><bound>.zip`, where `<duration_code>` is `06h`, `12h`, `24h`, or `04d` (4 days = 96 hours), and `<bound>` is `a` (estimate), `al` (lower 90% CI), or `au` (upper 90% CI). Example: `se100yr24ha.zip` = 100-year, 24-hour estimate.
## Manual steps
1. Open the directory URL above in a browser.
2. Locate the file matching the naming convention for the needed return period / duration / confidence bound.
3. Download it into `data/raw/atlas14/` in this project, unmodified.
4. Unzip its contents into `data/raw/atlas14/extracted/` (contains .asc, .prj, .xml).
5. Re-run `scripts/02_atlas14_storms/extract_atlas14_huc8_depths.py` to (re)compute zonal statistics.

## Status of last automated run
All required grid files were downloaded successfully by `scripts/01_download/download_or_register_atlas14_grids.py`. This instructions file is kept as a fallback reference only.
