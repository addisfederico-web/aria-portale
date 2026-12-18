"""Rumore: esplora i layer di Noise_exposure_2025 per l'Italia."""
import json

import requests

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"
URL = "https://noise.discomap.eea.europa.eu/arcgis/rest/services/noiseStoryMap/Noise_exposure_2025/MapServer"


def j(url, **p):
    try:
        return s.get(url, params={"f": "json", **p}, timeout=180).json()
    except Exception as e:
        return {"errore": str(e)}


d = j(URL)
print("copyright:", d.get("copyrightText"), "| descrizione:", (d.get("description") or "")[:500])
for l in d.get("layers") or []:
    if l.get("subLayerIds"):
        print(f"GRUPPO {l['id']} {l['name']}")
        continue
    info = j(f"{URL}/{l['id']}")
    campi = [f["name"] for f in info.get("fields") or []]
    q = j(f"{URL}/{l['id']}/query", where="CTRYID='IT'", outFields="*", returnGeometry="false")
    feats = q.get("features") or []
    print(f"layer {l['id']} {l['name']!r} (padre {l.get('parentLayerId')}) IT={len(feats)} {q.get('errore') or q.get('error', '')}")
    if feats and l["id"] < 200:
        print("   campi:", campi)
        for f in feats[:3]:
            print("   ", json.dumps(f["attributes"], ensure_ascii=False)[:900])
