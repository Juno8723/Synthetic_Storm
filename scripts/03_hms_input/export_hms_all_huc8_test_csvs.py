"""
Export per-HUC8 HEC-HMS rainfall input CSVs.

Test scenario set (one scenario per HUC8, 59 files):
  return period 100 yr, duration 24 hr, NOAA All Cases, 50th percentile
  (Product A temporal_case_final = all_cases_p50).

Time step:
  - Volume 9 HUC8s (58): NOAA's native 0.5-hour cumulative curve is sampled
    at whole hours (0, 1, ..., 24) and differenced to hourly increments.
    This is exact - no interpolation, since every whole hour is a native
    NOAA time step.
  - HUC8 06020004 (Sequatchie, Volume 2): kept at NOAA's native time axis
    (13 points, percent-of-duration 0, 8.3, 16.7, ... 100 -> ~2-hour steps).
    No interpolation to 1 hour is performed. Because
    NOAA rounds the percent axis to 1 decimal (8.3 instead of 8.333...),
    time steps are slightly irregular (1.992, 4.008, 6.0, ... hours).

Units: millimetres (inches * 25.4). incremental_rainfall_mm at a row is the
rainfall that fell during the interval ending at that row's time (HEC-HMS
end-of-period convention); the first row (time 0) is always 0.

No date/time column is written: a design storm has no calendar date, and
the HEC-HMS team assigns its own start time when building the gage.

Outputs:
  data/02_hms_inputs/00_alabama_all_huc8/test_100yr_24hr_all_cases_p50/<huc8_id>_<name>.csv
  data/02_hms_inputs/00_alabama_all_huc8/test_100yr_24hr_all_cases_p50/test_manifest.csv

Usage:
  python scripts/03_hms_input/export_hms_all_huc8_test_csvs.py
"""

import argparse
import os
import re

import numpy as np
import pandas as pd

# --- Section: project defaults (documented, not hidden) ---
HYETOGRAPH_TABLE_DEFAULT = (
    "data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv"
)
OUTPUT_DIR_DEFAULT = "data/02_hms_inputs/00_alabama_all_huc8/test_100yr_24hr_all_cases_p50"
MANIFEST_NAME = "test_manifest.csv"

RETURN_PERIOD_DEFAULT = 100
DURATION_DEFAULT = 24
TEMPORAL_CASE_DEFAULT = "all_cases_p50"

MM_PER_INCH = 25.4
DECIMALS = 3
MASS_BALANCE_TOL_MM = 0.01


def safe_name(name):
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hyetograph-table", default=HYETOGRAPH_TABLE_DEFAULT)
    parser.add_argument("--output-dir", default=OUTPUT_DIR_DEFAULT)
    parser.add_argument("--return-period", type=int, default=RETURN_PERIOD_DEFAULT)
    parser.add_argument("--duration", type=int, default=DURATION_DEFAULT)
    parser.add_argument("--temporal-case", default=TEMPORAL_CASE_DEFAULT)
    args = parser.parse_args()

    if not os.path.exists(args.hyetograph_table):
        raise FileNotFoundError(f"Required input not found: {args.hyetograph_table}")
    os.makedirs(args.output_dir, exist_ok=True)

    df = pd.read_csv(args.hyetograph_table, dtype={"huc8_id": str}, low_memory=False)
    df["huc8_id"] = df["huc8_id"].str.zfill(8)
    sel = df[
        (df["return_period_year"] == args.return_period)
        & (df["duration_hour"] == args.duration)
        & (df["temporal_case_final"] == args.temporal_case)
    ]
    if sel.empty:
        raise ValueError("No rows match the requested scenario.")

    manifest = []

    for huc8_id, g in sel.groupby("huc8_id", sort=True):
        g = g.sort_values("time_hour")
        depth_in = g["rainfall_depth"].iloc[0]
        depth_mm = depth_in * MM_PER_INCH
        volume = int(g["atlas14_volume_temporal_distribution"].iloc[0])

        if volume == 9:
            # Whole hours are native NOAA steps on the 0.5-hour axis.
            g = g[np.isclose(g["time_hour"] % 1.0, 0.0)]
            expected = np.arange(0, args.duration + 1, dtype=float)
            if not np.allclose(g["time_hour"].to_numpy(), expected):
                raise ValueError(f"{huc8_id}: whole-hour NOAA steps missing")
            time_step_note = "1-hour (exact subset of NOAA native 0.5-hour axis)"
        else:
            time_step_note = (
                "NOAA native percent-of-duration axis (~2-hour, slightly "
                "irregular; not interpolated)"
            )

        cum_mm = (g["cumulative_fraction"].to_numpy() * depth_mm).round(DECIMALS)
        inc_mm = np.diff(cum_mm, prepend=0.0).round(DECIMALS)
        time_hour = g["time_hour"].to_numpy()

        out = pd.DataFrame({
            "time_hour": time_hour,
            "incremental_rainfall_mm": inc_mm,
            "cumulative_rainfall_mm": cum_mm,
        })

        mass_err = abs(inc_mm.sum() - depth_mm)
        if mass_err > MASS_BALANCE_TOL_MM:
            raise ValueError(f"{huc8_id}: mass balance error {mass_err:.4f} mm")
        if (inc_mm < 0).any():
            raise ValueError(f"{huc8_id}: negative incremental rainfall")

        huc8_name = g["huc8_name"].iloc[0]
        file_name = f"{huc8_id}_{safe_name(huc8_name)}.csv"
        out.to_csv(os.path.join(args.output_dir, file_name), index=False)

        manifest.append({
            "file_name": file_name,
            "huc8_id": huc8_id,
            "huc8_name": huc8_name,
            "scenario_id": g["scenario_id"].iloc[0],
            "return_period_year": args.return_period,
            "duration_hour": args.duration,
            "noaa_temporal_case": g["noaa_temporal_case"].iloc[0],
            "noaa_percentile": g["noaa_percentile_or_curve"].iloc[0],
            "rainfall_depth_in": depth_in,
            "rainfall_depth_mm": round(depth_mm, DECIMALS),
            "sum_incremental_mm": round(inc_mm.sum(), DECIMALS),
            "max_incremental_mm": inc_mm.max(),
            "time_of_max_incremental_hour": time_hour[inc_mm.argmax()],
            "n_rows": len(out),
            "time_step": time_step_note,
            "atlas14_volume_rainfall_depth": int(g["atlas14_volume_rainfall_depth"].iloc[0]),
            "atlas14_volume_temporal_distribution": volume,
            "temporal_distribution_region_name": g["temporal_distribution_region_name"].iloc[0],
            "geometry_scope": g["geometry_scope"].iloc[0],
        })

    manifest_df = pd.DataFrame(manifest)
    manifest_df.to_csv(os.path.join(args.output_dir, MANIFEST_NAME), index=False)
    print(f"Wrote {len(manifest_df)} HUC8 CSVs + manifest to {args.output_dir}")
    print(manifest_df.groupby("time_step").size().to_string())


if __name__ == "__main__":
    main()
