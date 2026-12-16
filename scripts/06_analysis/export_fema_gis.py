"""FEMA NFHL flood hazard areas as shapefiles next to the exposure GIS layers (EPSG:26916), clipped to the flood_zone_10m.tif extent.
  fema_zones.shp     original NFHL polygons (SFHA + 0.2% shaded X), fields FLD_ZONE, ZONE_SUBTY, SFHA_TF, DFIRM_ID, FLD_AR_ID
  fema_1pct.shp      1% annual chance area = SFHA_TF 'T' (A, AE, AE floodway, AH), dissolved
  fema_0p2pct.shp    0.2% annual chance area = 1% area + 0.2% shaded X, dissolved (same definition as compare_fema_nfhl.py)"""
import os, geopandas as gpd, rasterio as rio
from shapely.geometry import box
O = "results/03150202_Cahaba/gis_exposure"
for n in ("fema_zones", "fema_1pct", "fema_0p2pct"):
    if os.path.exists(f"{O}/{n}.shp"): raise SystemExit(f"{n}.shp exists")
with rio.open(f"{O}/flood_zone_10m.tif") as r: fr = box(*r.bounds)
g = gpd.read_file("data/raw/fema_nfhl/nfhl_flood_hazard_zones.gpkg")
g = gpd.clip(g, fr); g = g[~g.is_empty]
g[["FLD_AR_ID", "FLD_ZONE", "ZONE_SUBTY", "SFHA_TF", "DFIRM_ID", "geometry"]].to_file(f"{O}/fema_zones.shp")
one = gpd.GeoDataFrame(dict(zone=["1% annual chance (SFHA)"]), geometry=[g[g.SFHA_TF == "T"].union_all()], crs=g.crs).explode(index_parts=False)
two = gpd.GeoDataFrame(dict(zone=["0.2% annual chance (incl. 1%)"]), geometry=[g.union_all()], crs=g.crs).explode(index_parts=False)
one.to_file(f"{O}/fema_1pct.shp"); two.to_file(f"{O}/fema_0p2pct.shp")
for n, d in (("fema_zones", g), ("fema_1pct", one), ("fema_0p2pct", two)):
    print(n, len(d), "polygons", round(d.area.sum() / 1e6, 2), "km2", d.crs)
