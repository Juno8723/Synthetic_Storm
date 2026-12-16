"""Download FEMA National Flood Hazard Layer (NFHL) polygons around the Cahaba main stem (official FEMA ArcGIS REST service).
  Source: https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer  layer 28 "Flood Hazard Zones" (S_FLD_HAZ_AR)
          and layer 3 "FIRM Panels" (effective dates).
  Area: the flood-map frame (main-stem centreline bbox + 2.5 km), EPSG:26916, queried in 8 x 8 tiles; only SFHA (1 % annual chance) and 0.2 % annual chance polygons.
  Writes (refuses to overwrite) data/raw/fema_nfhl/nfhl_flood_hazard_zones.gpkg, nfhl_firm_panels.gpkg, README.md"""
import os, sys, json, time, urllib.parse, urllib.request
import numpy as np, pandas as pd, geopandas as gpd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = "data/raw/fema_nfhl"
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
URL = "https://hazards.fema.gov/arcgis/rest/services/public/NFHL/MapServer"
cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)]
X0, X1, Y0, Y1 = cl.x.min() - 2.5e3, cl.x.max() + 2.5e3, cl.y.min() - 2.5e3, cl.y.max() + 2.5e3

def query(layer, env, fields, where="1=1"):
    feats, off = [], 0
    while True:
        p = dict(where=where, geometry=json.dumps(dict(xmin=env[0], ymin=env[1], xmax=env[2], ymax=env[3])), geometryType="esriGeometryEnvelope",
                 inSR=26916, outSR=26916, spatialRel="esriSpatialRelIntersects", outFields=fields, returnGeometry="true",
                 f="geojson", resultOffset=off, resultRecordCount=200)
        for k in range(8):
            try:
                with urllib.request.urlopen(f"{URL}/{layer}/query?" + urllib.parse.urlencode(p), timeout=300) as r:
                    d = json.load(r); break
            except Exception as e:
                print("retry", layer, env, e); time.sleep(10 * (k + 1))
        else: raise SystemExit("failed")
        f = d.get("features", []); feats += f
        if len(f) < 200: return feats
        off += 200

WHERE = "SFHA_TF = 'T' OR ZONE_SUBTY LIKE '0.2 PCT%'"   # 1 % zones (SFHA) and 0.2 % zones only; the large minimal-hazard X polygons are skipped
fz, fp = [], []
NT = 8
xs, ys = np.linspace(X0, X1, NT + 1), np.linspace(Y0, Y1, NT + 1)
for i in range(NT):
    for j in range(NT):
        env = (xs[i], ys[j], xs[i + 1], ys[j + 1])
        fz += query(28, env, "FLD_AR_ID,FLD_ZONE,ZONE_SUBTY,SFHA_TF,DFIRM_ID,SOURCE_CIT", WHERE); fp += query(3, env, "FIRM_PAN,EFF_DATE,DFIRM_ID")
        print(i, j, len(fz), len(fp))
z = gpd.GeoDataFrame.from_features(fz, crs="EPSG:26916").drop_duplicates("FLD_AR_ID")
p = gpd.GeoDataFrame.from_features(fp, crs="EPSG:26916").drop_duplicates("FIRM_PAN")
z.to_file(f"{OUT}/nfhl_flood_hazard_zones.gpkg"); p.to_file(f"{OUT}/nfhl_firm_panels.gpkg")
print(z.groupby(["FLD_ZONE", "ZONE_SUBTY"], dropna=False).size()); print(p.DFIRM_ID.value_counts())
open(f"{OUT}/README.md", "w").write(f"""# FEMA NFHL around the Cahaba main stem
Source: FEMA National Flood Hazard Layer, {URL} (layer 28 Flood Hazard Zones, layer 3 FIRM Panels).
Downloaded {time.strftime('%Y-%m-%d')} by scripts/01_download/download_fema_nfhl.py. Query box EPSG:26916 x {X0:.0f}-{X1:.0f}, y {Y0:.0f}-{Y1:.0f}.
Public domain (US Government).
""")
