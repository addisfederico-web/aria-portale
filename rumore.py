"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai dati pubblicati dall'Agenzia
europea dell'ambiente (EEA): curve di livello Lden e Lnight di strade principali, ferrovie, aeroporti e agglomerati.

Fase attuale: cerca nel catalogo geografico dell'EEA i dataset delle curve di rumore e ne stampa i link.
"""
import json

import requests

CATALOGO = "https://sdi.eea.europa.eu/catalogue/srv/api/search/records/_search"
s = requests.Session()
s.headers.update({"User-Agent": "aria-portale (GitHub Actions)", "Accept": "application/json",
                  "Content-Type": "application/json"})


def main():
    q = {"size": 30, "query": {"query_string": {"query": "\"noise contours\" OR \"noise exposure\" OR \"quiet areas\""}},
         "_source": ["resourceTitleObject", "uuid", "link", "resourceDate", "createDate"]}
    r = s.post(CATALOGO, data=json.dumps(q), timeout=120)
    print(r.status_code)
    for h in r.json().get("hits", {}).get("hits", []):
        src = h["_source"]
        titolo = (src.get("resourceTitleObject") or {}).get("default", "")
        print(f"\n== {titolo} [{src.get('uuid')}]")
        for l in src.get("link", []) or []:
            url = l.get("urlObject", {}).get("default") or l.get("url")
            print(f"   {l.get('protocol')}: {url}")


if __name__ == "__main__":
    main()
