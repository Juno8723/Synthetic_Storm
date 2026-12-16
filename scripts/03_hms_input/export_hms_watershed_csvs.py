"""
Export HEC-HMS rainfall input CSVs for one HUC8 watershed (Product A hyetographs,
NOAA Atlas 14 native curves, uniform over the full HUC8).

Sets (--set), each written to its own folder data/02_hms_inputs/<HUC8>_<Name>/<set>/:

  comparison_24hr  baseline (100 yr, 24 hr, NOAA All Cases p50) and four one-factor changes:
                     return period 10 yr and 500 yr (24 hr, All Cases p50);
                     temporal pattern First-Quartile p50 and Fourth-Quartile p50 (100 yr, 24 hr)
  duration         100 yr, All Cases p50, duration 6 hr and 96 hr
  interaction      temporal pattern at 6 hr and 96 hr, return period at 6 hr and 96 hr (8 files)
  all              the three sets above

comparison_24hr + duration are the seven cases run for Cahaba (03150202).

Time step: 1 hour. Volume 9 curves are on a native 0.5-hour (6-24 hr) or 1-hour (96 hr)
axis, so whole hours are native NOAA steps and no interpolation is done. A HUC8 whose
temporal curve is from another Atlas 14 volume (06020004 Sequatchie, Volume 2) is
refused, because its curve is not on whole hours.

Format: time_hour, incremental_rainfall_mm, cumulative_rainfall_mm; the increment at a
row is the rain in the interval ending at that row (first row 0); no calendar date.
Each set also gets <set>_manifest.csv (comparison_manifest.csv for comparison_24hr).
Existing files are never overwritten.

Usage:
  python scripts/03_hms_input/export_hms_watershed_csvs.py --list
  python scripts/03_hms_input/export_hms_watershed_csvs.py --huc8 03160205 --set all
  python scripts/03_hms_input/export_hms_watershed_csvs.py --huc8 03150202 --set duration
"""

import argparse
import os
import re

import numpy as np
import pandas as pd

HYETOGRAPH_TABLE_DEFAULT = (
    "data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv"
)
OUTPUT_ROOT = "data/02_hms_inputs"
MANIFEST_NAME = "comparison_manifest.csv"

# (role, comparison_group, return_period_year, duration_hour, temporal_case_final)
CASES = [
    ("baseline", "baseline", 100, 24, "all_cases_p50"),
    ("comparison", "return_period", 10, 24, "all_cases_p50"),
    ("comparison", "return_period", 500, 24, "all_cases_p50"),
    ("comparison", "temporal_pattern", 100, 24, "first_quartile_peak_p50"),
    ("comparison", "temporal_pattern", 100, 24, "fourth_quartile_peak_p50"),
]

CASES_DURATION = [
    ("comparison", "duration", 100, 6, "all_cases_p50"),
    ("comparison", "duration", 100, 96, "all_cases_p50"),
]

# Interaction set (--set interaction, added 2026-12-04): fills the 3 x 3 groups
#   temporal pattern at 6 hr and 96 hr (100 yr), return period at 6 hr and 96 hr (All Cases p50).
CASES_INTERACTION = [
    ("comparison", "temporal_pattern_6h", 100, 6, "first_quartile_peak_p50"),
    ("comparison", "temporal_pattern_6h", 100, 6, "fourth_quartile_peak_p50"),
    ("comparison", "temporal_pattern_96h", 100, 96, "first_quartile_peak_p50"),
    ("comparison", "temporal_pattern_96h", 100, 96, "fourth_quartile_peak_p50"),
    ("comparison", "return_period_6h", 10, 6, "all_cases_p50"),
    ("comparison", "return_period_6h", 500, 6, "all_cases_p50"),
    ("comparison", "return_period_96h", 10, 96, "all_cases_p50"),
    ("comparison", "return_period_96h", 500, 96, "all_cases_p50"),
]
MANIFEST_NAME_INTERACTION = "interaction_manifest.csv"
MANIFEST_NAME_DURATION = "duration_manifest.csv"

MM_PER_INCH = 25.4
DECIMALS = 3
MASS_BALANCE_TOL_MM = 0.01


def safe_name(name):
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hyetograph-table", default=HYETOGRAPH_TABLE_DEFAULT)
    parser.add_argument("--huc8", help="8-digit HUC8 id")
    parser.add_argument("--set", choices=["comparison_24hr", "duration", "interaction", "all"], default="all")
    parser.add_argument("--output-root", default=OUTPUT_ROOT,
                        help="files go to <output-root>/<HUC8>_<Name>/<set>/ (default data/02_hms_inputs)")
    parser.add_argument("--list", action="store_true", help="list the HUC8 ids, names and folder names, then stop")
    args = parser.parse_args()

    if not os.path.exists(args.hyetograph_table):
        raise FileNotFoundError(f"Required input not found: {args.hyetograph_table}")
    cols = ["huc8_id", "huc8_name", "return_period_year", "duration_hour", "temporal_case_final", "time_hour",
            "rainfall_depth", "cumulative_fraction", "atlas14_volume_temporal_distribution", "scenario_id",
            "noaa_temporal_case", "noaa_percentile_or_curve", "atlas14_volume_rainfall_depth",
            "temporal_distribution_region_name", "geometry_scope"]
    df = pd.read_csv(args.hyetograph_table, dtype={"huc8_id": str}, usecols=cols, low_memory=False)
    df["huc8_id"] = df["huc8_id"].str.zfill(8)

    if args.list:
        h = (df.drop_duplicates("huc8_id")[["huc8_id", "huc8_name", "atlas14_volume_temporal_distribution"]]
             .sort_values("huc8_id").rename(columns={"atlas14_volume_temporal_distribution": "temporal_volume"}))
        h["folder"] = h.huc8_id + "_" + h.huc8_name.map(safe_name)
        print(h.to_string(index=False))
        return
    if not args.huc8:
        parser.error("--huc8 is required (use --list to see the ids)")
    huc8 = args.huc8.zfill(8)
    df = df[df["huc8_id"] == huc8]
    if df.empty:
        raise ValueError(f"No rows for HUC8 {huc8}")
    folder = os.path.join(args.output_root, f"{huc8}_{safe_name(df['huc8_name'].iloc[0])}")
    sets = ["comparison_24hr", "duration", "interaction"] if args.set == "all" else [args.set]
    for set_name in sets:
        export_set(df, huc8, set_name, os.path.join(folder, set_name))


def export_set(df, huc8, set_name, output_dir):
    cases, manifest_name = {
        "comparison_24hr": (CASES, MANIFEST_NAME),
        "duration": (CASES_DURATION, MANIFEST_NAME_DURATION),
        "interaction": (CASES_INTERACTION, MANIFEST_NAME_INTERACTION)}[set_name]
    os.makedirs(output_dir, exist_ok=True)
    if os.path.exists(os.path.join(output_dir, manifest_name)):
        raise SystemExit(f"{output_dir}/{manifest_name} already exists; not overwriting")

    manifest = []
    for role, group, rp, dur, case in cases:
        g = df[
            (df["return_period_year"] == rp)
            & (df["duration_hour"] == dur)
            & (df["temporal_case_final"] == case)
        ].sort_values("time_hour")
        if g.empty:
            raise ValueError(f"No rows for RP{rp} D{dur}h {case}")

        volume = int(g["atlas14_volume_temporal_distribution"].iloc[0])
        if volume != 9:
            raise ValueError(
                f"HUC8 {huc8} uses Volume {volume}; 1-hour export without "
                "interpolation is only valid for Volume 9."
            )

        depth_in = g["rainfall_depth"].iloc[0]
        depth_mm = depth_in * MM_PER_INCH

        g = g[np.isclose(g["time_hour"] % 1.0, 0.0)]
        expected = np.arange(0, dur + 1, dtype=float)
        if not np.allclose(g["time_hour"].to_numpy(), expected):
            raise ValueError(f"RP{rp} D{dur}h {case}: whole-hour NOAA steps missing")

        cum_mm = (g["cumulative_fraction"].to_numpy() * depth_mm).round(DECIMALS)
        inc_mm = np.diff(cum_mm, prepend=0.0).round(DECIMALS)
        time_hour = g["time_hour"].to_numpy()

        mass_err = abs(inc_mm.sum() - depth_mm)
        if mass_err > MASS_BALANCE_TOL_MM:
            raise ValueError(f"RP{rp} {case}: mass balance error {mass_err:.4f} mm")
        if (inc_mm < 0).any():
            raise ValueError(f"RP{rp} {case}: negative incremental rainfall")

        out = pd.DataFrame({
            "time_hour": time_hour,
            "incremental_rainfall_mm": inc_mm,
            "cumulative_rainfall_mm": cum_mm,
        })

        huc8_name = g["huc8_name"].iloc[0]
        file_name = f"{huc8}_{safe_name(huc8_name)}_RP{rp:03d}_D{dur}h_{case}.csv"
        if os.path.exists(os.path.join(output_dir, file_name)):
            raise SystemExit(f"{file_name} already exists; not overwriting")
        out.to_csv(os.path.join(output_dir, file_name), index=False)
        native_step = float(np.diff(np.sort(df[(df["return_period_year"] == rp) & (df["duration_hour"] == dur)
                                               & (df["temporal_case_final"] == case)]["time_hour"].unique()))[0])

        manifest.append({
            "file_name": file_name,
            "role": role,
            "comparison_group": group,
            "huc8_id": huc8,
            "huc8_name": huc8_name,
            "scenario_id": g["scenario_id"].iloc[0],
            "return_period_year": rp,
            "duration_hour": dur,
            "noaa_temporal_case": g["noaa_temporal_case"].iloc[0],
            "noaa_percentile": g["noaa_percentile_or_curve"].iloc[0],
            "rainfall_depth_in": depth_in,
            "rainfall_depth_mm": round(depth_mm, DECIMALS),
            "sum_incremental_mm": round(inc_mm.sum(), DECIMALS),
            "max_incremental_mm": inc_mm.max(),
            "time_of_max_incremental_hour": time_hour[inc_mm.argmax()],
            "n_rows": len(out),
            "time_step": ("1-hour (exact subset of NOAA native 0.5-hour axis)" if native_step == 0.5
                          else "1-hour (NOAA native 1-hour axis)"),
            "atlas14_volume_rainfall_depth": int(g["atlas14_volume_rainfall_depth"].iloc[0]),
            "atlas14_volume_temporal_distribution": volume,
            "temporal_distribution_region_name": g["temporal_distribution_region_name"].iloc[0],
            "geometry_scope": g["geometry_scope"].iloc[0],
        })

    manifest_df = pd.DataFrame(manifest)
    manifest_df.to_csv(os.path.join(output_dir, manifest_name), index=False)
    print(f"Wrote {len(manifest_df)} CSVs + manifest to {output_dir}")
    print(manifest_df[["file_name", "rainfall_depth_mm", "max_incremental_mm",
                       "time_of_max_incremental_hour"]].to_string(index=False))


if __name__ == "__main__":
    main()
