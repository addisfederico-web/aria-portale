"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai servizi dell'Agenzia
europea dell'ambiente (EEA). Fase attuale: esplora in dettaglio i servizi ArcGIS REST dell'EEA sul rumore."""
import json

import requests

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"
BASE = "https://noise.discomap.eea.europa.eu/arcgis/rest/services"
# punto di prova vicino all'A1 a Bologna (EPSG:4326) e centro di Milano
PUNTI = [(11.3245, 44.5195), (9.19, 45.4642), (12.4964, 41.9028)]


def j(url, **p):
    try:
        r = s.get(url, params={"f": "json", **p}, timeout=180)
        return r.json()
    except Exception as e:
        print(f"  ERRORE {url}: {e}")
        return {}


def breve(d, n=600):
    return json.dumps(d, ensure_ascii=False)[:n]


print("=== ImageServer")
for nome in ("roads_day", "roads_night", "rails_day", "rails_night", "mosaic_air_day", "mosaic_air_night",
             "mosaic_ind_day", "mosaic_roads_day", "ind_day", "industrial_night"):
    url = f"{BASE}/Noise/{nome}/ImageServer"
    d = j(url)
    print(f"\n## {nome}: {d.get('description', '')[:300]!r}")
    print("   copyright:", (d.get("copyrightText") or "")[:200])
    print("   extent:", breve(d.get("extent"), 300), "| cella:", d.get("pixelSizeX"), d.get("pixelSizeY"),
          "| tipo:", d.get("pixelType"), "| bande:", d.get("bandCount"), "| min/max:", d.get("minValues"), d.get("maxValues"),
          "| maxImage:", d.get("maxImageWidth"), d.get("maxImageHeight"), "| capacità:", d.get("capabilities"),
          "| tempo:", breve(d.get("timeInfo"), 200), "| rat:", d.get("hasRasterAttributeTable"))
    rat = j(f"{url}/rasterAttributeTable")
    if rat.get("features"):
        print("   RAT:", [f["attributes"] for f in rat["features"]][:12])
    for x, y in PUNTI:
        p = j(f"{url}/identify", geometry=json.dumps({"x": x, "y": y, "spatialReference": {"wkid": 4326}}),
              geometryType="esriGeometryPoint", returnGeometry="false", returnCatalogItems="false")
        print(f"   identify {x},{y}: {breve(p, 250)}")

print("\n=== MapServer recenti")
for nome in ("noiseStoryMap/Noise_exposure_2025", "Noise/Noise_Dyna_LAEA", "Noise/NoiseGrid_Dyna_LAEA",
             "Noise/UrbanNoise_Dyna_WM", "noiseStoryMap/Land_Use_Noise"):
    url = f"{BASE}/{nome}/MapServer"
    d = j(url)
    print(f"\n## {nome}: {d.get('serviceDescription', '')[:300]!r} | sr {breve(d.get('spatialReference'), 80)}")
    for l in (d.get("layers") or [])[:40]:
        info = j(f"{url}/{l['id']}")
        campi = [f["name"] for f in info.get("fields") or []]
        n = j(f"{url}/{l['id']}/query", where="1=1", returnCountOnly="true")
        it = j(f"{url}/{l['id']}/query", where="country_code='IT' OR CountryCode='IT' OR cntr_code='IT'", returnCountOnly="true") if campi else {}
        print(f"   layer {l['id']} {l['name']!r} tipo {info.get('type')} geom {info.get('geometryType')} "
              f"n={n.get('count')} IT={it.get('count')} campi={campi[:25]} maxRecord={info.get('maxRecordCount')}")
        if campi and n.get("count"):
            es = j(f"{url}/{l['id']}/query", where="1=1", outFields="*", returnGeometry="false", resultRecordCount=2)
            print("      esempio:", breve([f.get("attributes") for f in es.get("features") or []], 500))
