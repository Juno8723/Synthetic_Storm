# USGS rating curves, field measurements, annual peaks (Cahaba gauges)

Retrieved 2026-11-19 from official USGS services (legacy NWIS rating URLs returned 403):

| File | Source |
|---|---|
| `<site>_rating_exsa.rdb` | `https://api.waterdata.usgs.gov/stac-files/ratings/USGS.<site>.exsa.rdb` (expanded, shift-adjusted current rating) |
| `<site>_field_measurements.csv` | `https://api.waterdata.usgs.gov/ogcapi/v0/collections/field-measurements/items?monitoring_location_id=USGS-<site>&f=csv&limit=50000` |
| `<site>_peaks.rdb` | `https://nwis.waterdata.usgs.gov/nwis/peak?site_no=<site>&agency_cd=USGS&format=rdb` |

Sites: 02423380 (Mountain Brook), 02423425 (Cahaba Heights), 02423496 (Hoover), 02423500 (Acton), 02423555 (Helena), 02424000 (Centreville).
Gage heights are in ft above the gauge datum (`alt_va`, ft NAVD88, in `data/raw/usgs_nwis/cahaba_sites_expanded.rdb`).
`<site>_peaks.rdb` is used by `scripts/06_analysis/` (observed flood frequency); rating and field-measurement files are not used by the current scripts. Files are unchanged downloads.
