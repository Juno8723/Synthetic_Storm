"""GIS layers of the 100yr 24hr flood map (map frame + zoom boxes), all EPSG:26916 (NAD83 / UTM 16N).
argv[1] = output folder (must be empty).
  max_flood_depth_100yr24hr_median_10m.tif   TRITON max flood depth [m], 10 m, dry = nodata (copy of the model map)
  max_flood_depth_100yr24hr_median_50m.tif   display version: max of each 5x5 block of 10 m cells
  hillshade_10m.tif                         hillshade of the TRITON input DEM inside the basin (az 315, alt 45, z x5), 0-255
  floodmap_layers.gpkg                      layers: map_frame, zoom_boxes, gauges, main_stem, basin
Flood extent polygons per case already exist: gauge_inflow_mainstem/<case>/maps/cahaba_ss_<case>_extent.gpkg."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, rasterio as rio
from rasterio.features import geometry_mask
from affine import Affine
from shapely.geometry import Point, LineString, box
from matplotlib.colors import LightSource
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
DEMF = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/hpc_inputs/input/cahaba_ss/cahaba_ss.dem"
CRS = "EPSG:26916"
hu = gpd.read_file("data/raw/usgs_wbd_huc8/AlabamaHUC8.shp"); cah = hu[hu.HUC8 == "03150202"].to_crs(CRS)

with rio.open(f"{R}/RP100_all/maps/cahaba_ss_RP100_all_max_depth.tif") as d:
    dep = d.read(1).astype("float32"); T = d.transform; prof = d.profile
dep[dep < 0.01] = np.nan                                       # dry / below 1 cm
prof.update(driver="GTiff", dtype="float32", nodata=-9999, compress="deflate", tiled=True, crs=CRS, count=1)
with rio.open(f"{OUT}/max_flood_depth_100yr24hr_median_10m.tif", "w", **prof) as o:
    o.write(np.nan_to_num(dep, nan=-9999), 1); o.set_band_description(1, "max flood depth [m], TRITON, 100yr 24hr all-storm median")

F = 5
def block(a, fun):
    a = a[: a.shape[0] // F * F, : a.shape[1] // F * F].reshape(a.shape[0] // F, F, a.shape[1] // F, F)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning); return fun(a, axis=(1, 3))
d50 = block(dep, np.nanmax); d50[~(d50 >= 0.1)] = np.nan
p50 = prof.copy(); p50.update(width=d50.shape[1], height=d50.shape[0], transform=Affine(T.a * F, 0, T.c, 0, T.e * F, T.f))
with rio.open(f"{OUT}/max_flood_depth_100yr24hr_median_50m.tif", "w", **p50) as o:
    o.write(np.nan_to_num(d50, nan=-9999), 1); o.set_band_description(1, "max of 5x5 10 m cells, flood depth >= 0.1 m (display)")

with rio.open(DEMF) as d: dem = d.read(1).astype("float32")
dem[(dem < -9000) | (dem == dem[0, 0])] = np.nan              # nodata and the constant pad outside the HUC8 DEM
inside = ~geometry_mask(cah.geometry, out_shape=dem.shape, transform=T) & ~np.isnan(dem)
hs = LightSource(azdeg=315, altdeg=45).hillshade(np.nan_to_num(dem, nan=float(np.nanmean(dem))), vert_exag=5, dx=10, dy=10)
hs8 = np.where(inside, np.clip(hs * 254 + 1, 1, 255), 0).astype("uint8")
ph = prof.copy(); ph.update(dtype="uint8", nodata=0)
with rio.open(f"{OUT}/hillshade_10m.tif", "w", **ph) as o:
    o.write(hs8, 1); o.set_band_description(1, "hillshade of TRITON input DEM, az 315 alt 45, vertical exaggeration 5")

cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)]
gs = pd.read_csv(C.SETUP + "/gauges_snapped.csv", dtype={"gage_id": str})
frame = box(cl.x.min() - 2.5e3, cl.y.min() - 2.5e3, cl.x.max() + 2.5e3, cl.y.max() + 2.5e3)
zb = []
for sk, place in ((39, "Helena"), (77, "3 km from Pea Ridge"), (105, "6 km from West Blocton")):
    p = cl.iloc[(cl.s_km - sk).abs().argmin()]
    zb.append(dict(river_km=f"{sk - 1}-{sk + 1}", place=place, geometry=box(p.x - 2200, p.y - 2200, p.x + 2200, p.y + 2200)))
G = f"{OUT}/floodmap_layers.gpkg"
gpd.GeoDataFrame(dict(name=["flood map frame"]), geometry=[frame], crs=CRS).to_file(G, layer="map_frame")
gpd.GeoDataFrame(zb, crs=CRS).to_file(G, layer="zoom_boxes")
gpd.GeoDataFrame(gs[["name", "gage_id", "s_km"]], geometry=[Point(x, y) for x, y in zip(gs.x_snap, gs.y_snap)], crs=CRS).to_file(G, layer="gauges")
gpd.GeoDataFrame(dict(name=["Cahaba River main stem, Mountain Brook to Centreville"]), geometry=[LineString(cl[["x", "y"]].values)], crs=CRS).to_file(G, layer="main_stem")
cah[["HUC8", "geometry"]].to_file(G, layer="basin")
for f in sorted(os.listdir(OUT)): print(f, os.path.getsize(f"{OUT}/{f}") // 1024, "KB")
