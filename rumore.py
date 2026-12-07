"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai servizi dell'Agenzia
europea dell'ambiente (EEA). Fase attuale: esplora i servizi ArcGIS REST dell'EEA sul rumore."""
import requests

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"


def j(url, **p):
    try:
        r = s.get(url, params={"f": "json", **p}, timeout=120)
        return r.json()
    except Exception as e:
        print(f"  {url}: {e}")
        return {}


def esplora(base, cartella="", livello=0):
    d = j(f"{base}/{cartella}".rstrip("/"))
    for c in d.get("folders", []) or []:
        if livello < 2:
            esplora(base, c, livello + 1)
    for sv in d.get("services", []) or []:
        nome, tipo = sv.get("name"), sv.get("type")
        if "oise" not in nome and "Noise" not in cartella:
            continue
        info = j(f"{base}/{nome}/{tipo}")
        print(f"SERVIZIO {base}/{nome}/{tipo}: capacità {info.get('capabilities')}")
        for l in info.get("layers", []) or []:
            print(f"   layer {l.get('id')}: {l.get('name')}")


for base in ("https://noise.discomap.eea.europa.eu/arcgis/rest/services",
             "https://discomap.eea.europa.eu/arcgis/rest/services",
             "https://image.discomap.eea.europa.eu/arcgis/rest/services"):
    print(f"== {base}")
    esplora(base)
