"""Qualità delle acque di balneazione in Italia (mare, laghi, fiumi): ogni area di balneazione con
comune, coordinate e classificazione per stagione (eccellente, buona, sufficiente, scarsa) dal 1990.
Fonte: Agenzia Europea dell'Ambiente (EEA), banca dati WISE della direttiva 2006/7/CE, dati
trasmessi dall'Italia (Ministero della Salute). Licenza CC BY 4.0.

Uscita: dati/balneazione/acque_balneazione.csv (una riga per area di balneazione)
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path

import requests

SQL = "https://discodata.eea.europa.eu/sql"
TABELLA = "[WISE_BWD].[latest].[assessment_BathingWaterStatus]"
OUT = Path("dati/balneazione")
H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"}
PAGINA = 1000


def interroga(query: str, pagina: int) -> list[dict]:
    for i in range(4):
        try:
            r = requests.get(SQL, params={"query": query, "p": pagina, "nrOfHits": PAGINA}, headers=H, timeout=300)
            if r.status_code == 200:
                return r.json().get("results", [])
            print(f"  HTTP {r.status_code} (pagina {pagina}): {r.text[:300]!r}")
        except (requests.RequestException, ValueError) as e:
            print(f"  {e}")
        time.sleep(20 * (i + 1))
    raise RuntimeError("discodata non disponibile")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    righe, p = [], 1
    try:
        prova = interroga(f"SELECT TOP 1 * FROM {TABELLA}", 1)
        print(f"tabella raggiungibile, colonne: {list(prova[0].keys()) if prova else []}")
    except RuntimeError:
        print("servizio EEA non disponibile oggi: si riprova alla prossima esecuzione")
        return 0
    while True:
        blocco = interroga(f"SELECT * FROM {TABELLA} WHERE countryCode = 'IT'", p)
        righe += blocco
        if len(blocco) < PAGINA:
            break
        p += 1
    if not righe:
        print("nessun dato")
        return 1
    colonne = list(righe[0].keys())
    chiave = next((c for c in colonne if c.lower() in ("bathingwateridentifier", "bwid", "thematicididentifier")), colonne[0])
    righe.sort(key=lambda r: str(r.get(chiave)))
    testo = json.dumps(righe, sort_keys=True, default=str).encode()
    imp = hashlib.sha256(testo).hexdigest()
    stato_p = OUT / "stato.json"
    stato = json.loads(stato_p.read_text()) if stato_p.exists() else {}
    if stato.get("sha256") == imp:
        print(f"invariato ({len(righe)} aree)")
        return 0
    with (OUT / "acque_balneazione.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonne)
        w.writeheader()
        w.writerows(righe)
    stato_p.write_text(json.dumps({"sha256": imp, "aree": len(righe), "colonne": colonne,
                                   "aggiornato": str(date.today())}, indent=1))
    print(f"aree di balneazione: {len(righe)}, colonne: {colonne}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
