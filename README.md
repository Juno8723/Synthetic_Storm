# Synthetic Storm

Design-storm flood modelling for the HUC8 watersheds of Alabama:

1. **NOAA Atlas 14 synthetic storms** for all 59 Alabama-intersecting HUC8s (7,080 hyetographs).
2. **HEC-HMS** rainfall-runoff for one watershed at a time (HMS runs are made outside this repository).
3. **TRITON** 2-D flood model on the main stem, driven by the HEC-HMS gauge hydrographs, run on an HPC cluster.
4. Analysis of the flood maps (extent, depth, recurrence, structures, FEMA flood hazard zone comparison).

Current watershed: Cahaba River (HUC8 03150202), 7 cases: `RP010_all`, `RP100_all`, `RP500_all`, `RP100_Q1`, `RP100_Q4`, `RP100_D6h`, `RP100_D96h`.

## Layout

```
scripts/
  01_download/            official source data (Atlas 14 grids and temporal files, FEMA flood zones, USA Structures) and inventories
  02_atlas14_storms/      HUC8 summary -> Atlas 14 depths -> temporal templates -> hyetographs -> validation, GIS, plots
  03_hms_input/           HEC-HMS rainfall CSVs per watershed
  04_triton_input/        TRITON setup (centreline, gauges, tributaries) and HPC inputs
  05_triton_postprocess/  checks and maps of TRITON runs returned from the HPC
  06_analysis/            rainfall/HMS/observed-flow analysis, flood-map cases, structures, FEMA flood zones, GIS export
data/                     not versioned, except READMEs, the HUC8 boundary and the hyetograph figures
  raw/                    downloaded originals, never edited
  01_atlas14_storms/      statewide storm database: depth tables, templates, scenarios, hyetographs, GIS, figures
  02_hms_inputs/<HUC8>_<Name>/
  03_hms_outputs/<HUC8>_<Name>/
  04_triton_inputs/<HUC8>_<Name>/
  05_triton_outputs/<HUC8>_<Name>/
results/<HUC8>_<Name>/<YYYY-MM-DD>_<content>/   analysis tables, one README per folder
docs/metadata/            download manifests, inventories, validation reports
docs/archive/<YYYY-MM>_<what>/                  superseded versions (README and scripts versioned; data kept locally)
```

Conventions:
- Watershed folders are named `<8-digit HUC8>_<Name>` (e.g. `03150202_Cahaba`).
- Atlas 14 storms (`scripts/02_atlas14_storms`) cover all 59 HUC8s; later steps run one watershed at a time.
- Each watershed is modelled in TRITON as one area in one run.
- Final files carry no version suffix. A replaced version moves to `docs/archive/`; READMEs get a new dated section on top.
- `scripts/06_analysis/settings_<HUC8>_<name>.py` holds the paths and case list of a watershed.

## Setup

Python 3 with numpy, pandas, scipy, matplotlib, geopandas, shapely, pyproj, rasterio, affine, pyogrio.
Run every script from the repository root; paths in the scripts are relative to it.

Machine-specific paths are read from the environment variables `DEM_ROOT` and `TRITON_HPC_DIR`, or from `local_paths.json` (not versioned):

```
cp local_paths.example.json local_paths.json   # then edit
```

| Key | Used for |
|---|---|
| `dem_root` | folder with the USGS 3DEP 10 m DEMs masked to each HUC8 (`bil_<HUC8>/<HUC8>_Dem/<HUC8>_masked.tif`) |
| `triton_hpc_dir` | TRITON directory on the HPC, written into the job script |

## Workflow

### 1. Atlas 14 storms (statewide)
- Depths: zonal mean of the official NOAA Atlas 14 grids over each full HUC8 polygon (not clipped to Alabama).
  Volume 9 for 58 HUC8s; Volume 2 for 06020004 (Sequatchie).
  See `scripts/02_atlas14_storms/README_atlas14_depth_extraction.md`.
- Hyetographs: NOAA Atlas 14 temporal distributions, five NOAA cases (First- to Fourth-Quartile, All Cases).
  - Product A: 50th percentile, 7,080 storms, the HEC-HMS input.
  - Product B: all 45 percentile curves, 63,720 storms, for sensitivity.
  - See `scripts/02_atlas14_storms/README_hyetograph_generation.md`.
- Return periods 5, 10, 50, 100, 200, 500 yr; durations 6, 12, 24, 96 h.

### 2. HEC-HMS input
```
python scripts/03_hms_input/export_hms_watershed_csvs.py --list
python scripts/03_hms_input/export_hms_watershed_csvs.py --huc8 <HUC8> --set all
```
Writes `data/02_hms_inputs/<HUC8>_<Name>/<set>/` (sets: `comparison_24hr`, `duration`, `interaction`).
Each set has a manifest (depth, peak 1-hr rainfall, peak hour); units mm, 1-hour steps.

### 3. TRITON input (Cahaba main stem, Mountain Brook → Centreville, 123.9 km)
```
python scripts/04_triton_input/build_triton_gauge_inflow_mainstem_setup.py
python scripts/04_triton_input/build_triton_gauge_inflow_mainstem_tributaries.py
python scripts/04_triton_input/build_triton_gauge_inflow_mainstem_inputs.py
```
- Inflow: HEC-HMS hydrograph at the Mountain Brook gauge.
- Tributaries: point sources, with the HMS incremental flow between gauges split by drainage-area weights.
- Grid: one continuous 10 m grid (`setup/model_extent.csv`).
- The upload archive and job script are written to `data/04_triton_inputs/<HUC8>_<Name>/gauge_inflow_mainstem/hpc_inputs/`.

### 4. TRITON post-processing
```
bash scripts/05_triton_postprocess/postprocess_triton_gauge_inflow_mainstem.sh <results.tar.gz> <case> [<case> ...]
```
Per case it writes:
- `maps/`: maximum depth and water level, extent, area.
- `review/`: section flows, flow check against HMS, water-surface profile, edge check.

### 5. Analysis
Scripts in `scripts/06_analysis/`. Outputs and run order are listed in the README of each `results/` folder.

## Data sources

NOAA Atlas 14, USGS Watershed Boundary Dataset, USGS NWIS, FEMA National Flood Hazard Layer, FEMA/ORNL USA Structures, USGS 3DEP 10 m DEM. Download manifests: `docs/metadata/`; inventory: `docs/metadata/data_inventory.csv`.
