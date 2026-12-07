"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai dati pubblicati dall'Agenzia
europea dell'ambiente (EEA): curve di livello Lden e Lnight di strade principali, ferrovie, aeroporti e agglomerati.

Fase attuale: individua i file e i servizi pubblicati dall'EEA e ne stampa la struttura nel log.
"""
import re
import sys

import requests

PAGINE = [
    "https://www.eea.europa.eu/data-and-maps/data/data-on-noise-exposure-2",
    "https://www.eea.europa.eu/data-and-maps/data/quiet-areas-in-europe-2",
    "https://www.eea.europa.eu/en/datahub?query=noise%20contours",
]
s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"


def main():
    link = set()
    for p in PAGINE:
        try:
            r = s.get(p, timeout=120)
            print(f"{p}: {r.status_code}, {len(r.text)} caratteri")
        except requests.RequestException as e:
            print(f"{p}: {e}")
            continue
        for u in re.findall(r'href="([^"]+)"', r.text):
            if re.search(r"noise|contour|sdi\.eea|discomap|datashare|gpkg|\.zip|doi\.org", u, re.I):
                link.add(u if u.startswith("http") else requests.compat.urljoin(p, u))
    for u in sorted(link):
        print("LINK", u)
    # servizi ArcGIS REST dell'EEA sul rumore
    for base in ("https://discomap.eea.europa.eu/arcgis/rest/services/Noise",
                 "https://discomap.eea.europa.eu/arcgis/rest/services"):
        try:
            r = s.get(base, params={"f": "json"}, timeout=120)
            j = r.json()
        except Exception as e:
            print(f"{base}: {e}")
            continue
        print(f"{base}: cartelle {j.get('folders')} servizi {[x.get('name') for x in j.get('services', [])]}")


if __name__ == "__main__":
    main()
