"""Rumore: mappe acustiche strategiche (direttiva 2002/49/CE, END) per l'Italia, dai dati dell'Agenzia
europea dell'ambiente (EEA). Fase attuale: verifica dei download dell'EEA Datahub (round 2022)."""
import re

import requests

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"
# Noise data reported under END: curve di rumore 2022 (vettoriale), esposizione 2022, mappe strategiche
for uid in ("853e72e4-4642-47d1-8556-2cc231bd43e0", "1c483f43-1227-4068-a365-ecae6c293f87",
            "6390fc31-0c20-45bf-b866-417a1755098b"):
    url = f"https://sdi.eea.europa.eu/data/{uid}"
    try:
        r = s.get(url, timeout=120, allow_redirects=True)
        print(f"\n== {url}: HTTP {r.status_code} {r.headers.get('content-type')} -> {r.url}")
        link = sorted(set(re.findall(r'href="([^"?#]+)"', r.text)))
        print("   link:", link[:80])
        dim = re.findall(r'>([^<]+\.(?:zip|gpkg|gdb\.zip|xlsx?))</a>\s*</td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)', r.text)
        print("   file:", dim[:40])
        if r.status_code != 200 or "html" not in (r.headers.get("content-type") or ""):
            print("   corpo:", r.text[:400])
    except Exception as e:
        print(f"== {url}: ERRORE {e}")
