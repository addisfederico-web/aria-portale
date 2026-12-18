"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai servizi dell'Agenzia
europea dell'ambiente (EEA). Fase attuale: legenda e formato dei raster a 10 m."""
import collections
import io
import json

import requests

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"
BASE = "https://noise.discomap.eea.europa.eu/arcgis/rest/services/Noise"
STRATI = ("roads_day", "roads_night", "rails_day", "rails_night", "mosaic_air_day", "mosaic_air_night",
          "ind_day", "industrial_night", "mosaic_roads_day", "mosaic_rails_day", "mosaic_ind_night")


def j(url, **p):
    try:
        return s.get(url, params={"f": "json", **p}, timeout=180).json()
    except Exception as e:
        print(f"  ERRORE {url}: {e}")
        return {}


for nome in STRATI:
    url = f"{BASE}/{nome}/ImageServer"
    print(f"\n## {nome}")
    for parte in ("legend", "keyProperties", "info/iteminfo", "info/metadata"):
        d = j(f"{url}/{parte}")
        print(f"   {parte}: {json.dumps(d, ensure_ascii=False)[:700]}")
    d = j(url)
    print("   renderingRules:", [r.get("name") for r in d.get("rasterFunctionInfos") or []],
          "| interpolazione:", d.get("defaultResamplingMethod"), "| campi:", [f["name"] for f in d.get("fields") or []])
    cat = j(f"{url}/query", where="1=1", outFields="*", returnGeometry="false", resultRecordCount=5)
    print("   catalogo:", json.dumps([f.get("attributes") for f in cat.get("features") or []], ensure_ascii=False)[:700])

# riquadro di 5 x 5 km a Bologna (A1/A14), raster grezzo in TIFF
import numpy as np  # noqa: E402
import tifffile  # noqa: E402

for nome in ("roads_day", "roads_night", "rails_day", "mosaic_air_day"):
    url = f"{BASE}/{nome}/ImageServer/exportImage"
    p = {"bbox": "4424000,2377000,4429000,2382000", "bboxSR": 3035, "imageSR": 3035, "size": "500,500",
         "format": "tiff", "pixelType": "U8", "noData": 0, "interpolation": "RSP_NearestNeighbor", "f": "image"}
    r = s.get(url, params=p, timeout=180)
    print(f"\n## exportImage {nome}: HTTP {r.status_code} {r.headers.get('content-type')} {len(r.content)} byte")
    try:
        a = tifffile.imread(io.BytesIO(r.content))
        print("   forma", a.shape, a.dtype, "valori", sorted(collections.Counter(a.ravel().tolist()).items()))
    except Exception as e:
        print("   non leggibile:", e, r.content[:200])
