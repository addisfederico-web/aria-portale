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


for nome in ("roads_day", "roads_night", "rails_day", "mosaic_air_day", "industrial_night"):
    d = j(f"{BASE}/{nome}/ImageServer/legend")
    print(nome, "legenda:", [l["label"] for l in d["layers"][0]["legend"]])
    it = j(f"{BASE}/{nome}/ImageServer/query", where="Name LIKE '%Ital%' OR Name LIKE '%Roma%' OR Name LIKE '%Milano%' OR Name LIKE '%Bologna%' OR Name LIKE 'IT%'",
           outFields="Name,MinPS,MaxPS", returnGeometry="false")
    nomi = [f["attributes"]["Name"] for f in it.get("features") or []]
    print("   elementi italiani:", len(nomi), nomi[:40])
    tutti = j(f"{BASE}/{nome}/ImageServer/query", where="1=1", returnCountOnly="true")
    print("   elementi totali:", tutti.get("count"))

import numpy as np  # noqa: E402
import tifffile  # noqa: E402
from PIL import Image  # noqa: E402

for nome in ("roads_day", "mosaic_air_day"):
    url = f"{BASE}/{nome}/ImageServer/exportImage"
    for fmt, extra in (("tiff", {}), ("png", {}), ("tiff", {"pixelType": "U8"}), ("tiff", {"compression": "LZW"})):
        p = {"bbox": "4424000,2377000,4429000,2382000", "bboxSR": 3035, "imageSR": 3035, "size": "500,500",
             "format": fmt, "interpolation": "RSP_NearestNeighbor", "f": "image", **extra}
        r = s.get(url, params=p, timeout=180)
        try:
            a = tifffile.imread(io.BytesIO(r.content)) if fmt == "tiff" else np.array(Image.open(io.BytesIO(r.content)))
            v = collections.Counter(a.ravel().tolist()) if a.ndim == 2 else collections.Counter(map(tuple, a.reshape(-1, a.shape[-1]).tolist()))
            print(f"{nome} {fmt} {extra}: {a.shape} {a.dtype} {sorted(v.items())[:15]}")
            if a.ndim == 2:
                print("   riga 250:", a[250, ::25].tolist())
        except Exception as e:
            print(f"{nome} {fmt} {extra}: errore {e} {r.content[:120]}")
    for x in range(4424000, 4429000, 500):
        p = j(f"{BASE}/{nome}/ImageServer/identify", geometry=json.dumps({"x": x, "y": 2379500, "spatialReference": {"wkid": 3035}}),
              geometryType="esriGeometryPoint", returnGeometry="false", returnCatalogItems="true", returnPixelValues="true")
        print(f"   identify {x}: {p.get('value')} | {[c['attributes'].get('Name') for c in (p.get('catalogItems') or {}).get('features', [])][:3]}")
