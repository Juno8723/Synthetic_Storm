"""Shared paths and case list for the Cahaba (HUC8 03150202) analysis scripts.

CASES: case -> (label, HMS rain file under data/02_hms_inputs/03150202_Cahaba/).
The order is the order used in every case table.
"""
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RAIN = "data/02_hms_inputs/03150202_Cahaba/{f}.csv"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
R24 = "comparison_24hr/03150202_Cahaba_"
RDU = "duration/03150202_Cahaba_"
CASES = {
    "RP010_all": ("10yr 24hr all-storm median", R24 + "RP010_D24h_all_cases_p50"),
    "RP100_all": ("100yr 24hr all-storm median (baseline)", R24 + "RP100_D24h_all_cases_p50"),
    "RP500_all": ("500yr 24hr all-storm median", R24 + "RP500_D24h_all_cases_p50"),
    "RP100_Q1": ("100yr 24hr Q1 (early peak)", R24 + "RP100_D24h_first_quartile_peak_p50"),
    "RP100_Q4": ("100yr 24hr Q4 (late peak)", R24 + "RP100_D24h_fourth_quartile_peak_p50"),
    "RP100_D6h": ("100yr 6hr all-storm median", RDU + "RP100_D6h_all_cases_p50"),
    "RP100_D96h": ("100yr 96hr all-storm median", RDU + "RP100_D96h_all_cases_p50"),
}
