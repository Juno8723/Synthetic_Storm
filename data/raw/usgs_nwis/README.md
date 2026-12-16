# USGS NWIS daily discharge and site data (Cahaba gauges)

Sites: 02423380 (Mountain Brook), 02423425 (Cahaba Heights), 02423496 (Hoover), 02423500 (Acton),
02423555 (Helena), 02424000 (Centreville). All files are unmodified downloads.

| File | Content | Source | Retrieved |
|---|---|---|---|
| `<site>_dv_00060.rdb` | daily mean discharge, ft³/s (parameter 00060, statistic 00003) | `https://waterservices.usgs.gov/nwis/dv/?format=rdb&sites=<site>&parameterCd=00060&statCd=00003&startDT=1900-01-01` | 02423380: 2026-11-16; others: 2026-11-18 |
| `cahaba_sites_expanded.rdb` | site data: drainage area (`drain_area_va`, mi²), gauge datum (`alt_va`, ft NAVD88) | `https://waterservices.usgs.gov/nwis/site/?format=rdb&sites=02423380,02423425,02423496,02423500,02423555,02424000&siteOutput=expanded` | 2026-11-18 |

02423380 record: 1980-10-01 to 2026-11-15, 15,872 days (1982 and 1983 missing); 15,437 approved (A),
157 approved estimated (A:e), 278 provisional (P).

Used by:
- `scripts/06_analysis/analyze_observed_extremes.py`: observed 7-day volumes (daily discharge).
- `scripts/06_analysis/analyze_rain_and_hms.py`, `scripts/04_triton_input/build_triton_gauge_inflow_mainstem_tributaries.py`: drainage areas (site data).
