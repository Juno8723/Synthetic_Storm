"""Download FEMA/ORNL USA Structures (building footprints, attributes only: centroid lon/lat, occupancy, area) around the Cahaba main stem.
  Source: FEMA Geospatial Resource Center, USA Structures feature service
          https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0
  Area: the flood-map frame (main-stem centreline bbox + 2.5 km, EPSG:26916), 8 x 8 tiles, no geometry (LONGITUDE/LATITUDE fields).
  Writes (refuses to overwrite) data/raw/usa_structures/usa_structures_cahaba_frame.csv, README.md"""
import os, sys, json, time, urllib.parse, urllib.request
import numpy as np, pandas as pd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = "data/raw/usa_structures"
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
URL = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0/query"
F = "BUILD_ID,OCC_CLS,PRIM_OCC,OUTBLDG,SQMETERS,LONGITUDE,LATITUDE,PROP_ST,SOURCE,IMAGE_DATE,PROD_DATE"
cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)]
X0, X1, Y0, Y1 = cl.x.min() - 2.5e3, cl.x.max() + 2.5e3, cl.y.min() - 2.5e3, cl.y.max() + 2.5e3
rows = []
NT = 8; xs, ys = np.linspace(X0, X1, NT + 1), np.linspace(Y0, Y1, NT + 1)
for i in range(NT):
    for j in range(NT):
        off = 0
        while True:
            p = dict(where="1=1", geometry=json.dumps(dict(xmin=xs[i], ymin=ys[j], xmax=xs[i + 1], ymax=ys[j + 1])),
                     geometryType="esriGeometryEnvelope", inSR=26916, spatialRel="esriSpatialRelIntersects", outFields=F,
                     returnGeometry="false", f="json", resultOffset=off, resultRecordCount=2000, orderByFields="OBJECTID")
            for k in range(8):
                try:
                    with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(p), timeout=300) as r: d = json.load(r)
                    if "error" in d: raise RuntimeError(d["error"])
                    break
                except Exception as e:
                    print("retry", i, j, off, e); time.sleep(10 * (k + 1))
            else: raise SystemExit("failed")
            f = [x["attributes"] for x in d.get("features", [])]; rows += f
            if not d.get("exceededTransferLimit") and len(f) < 2000: break
            off += len(f)
        print(i, j, len(rows), flush=True)
df = pd.DataFrame(rows).drop_duplicates("BUILD_ID")
df.to_csv(f"{OUT}/usa_structures_cahaba_frame.csv", index=False)
print(len(df), df.OCC_CLS.value_counts().to_dict(), df.PROP_ST.value_counts().to_dict())
open(f"{OUT}/README.md", "w").write(f"""# FEMA USA Structures around the Cahaba main stem
Source: FEMA Geospatial Resource Center / ORNL, USA Structures feature service: {URL.rsplit('/query', 1)[0]}
Downloaded {time.strftime('%Y-%m-%d')} by scripts/01_download/download_usa_structures.py; attributes only (centroid LONGITUDE/LATITUDE, occupancy, area).
Query box EPSG:26916 x {X0:.0f}-{X1:.0f}, y {Y0:.0f}-{Y1:.0f}; {len(df)} structures (deduplicated by BUILD_ID).
""")
