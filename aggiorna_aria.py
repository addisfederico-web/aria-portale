"""Qualità dell'aria per stazione di monitoraggio e comune (ISPRA / SNPA).

Fonti:
  1. Serie storiche ISPRA (CSV) per PM10, PM2.5, NO2, O3: statistiche annuali per stazione dal 2001-2004
     al 2022 (pagina "Qualità dell'aria" della banca dati ISPRA).
  2. Annuario dei dati ambientali ISPRA, "Tabella 1 - Stazioni di monitoraggio": ultimo anno consolidato.
  3. Tabelle preliminari SNPA "<inquinante>: la situazione nel <anno>", pubblicate a marzo-aprile dell'anno dopo.
Ogni file viene salvato in UTF-8 con separatore virgola e una colonna codice_istat (dal campo id_comune
ISPRA, che ha la forma <regione><provincia a 3 cifre><comune a 3 cifre>).

Uscita:
  dati/serie_storiche/<inquinante>.csv
  dati/annuario/<inquinante>_<anno>.csv
  dati/preliminari/<inquinante>_<anno>.csv
  dati/stato.json
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

import openpyxl
import requests

ISPRA = "https://www.isprambiente.gov.it/it/banche-dati/banche-dati-folder/aria/qualita-dellaria"
ANNUARIO = "https://indicatoriambientali.isprambiente.it"
PAGINE_ANNUARIO = {"pm10": ("/it/qualita-dellaria/qualita-dell-aria-ambiente-particolato-pm10", "PM10"),
                   "pm25": ("/it/qualita-dellaria/qualita-dellaria-ambiente-particolato-pm25", "PM25"),
                   "no2": ("/it/qualita-dellaria/qualita-dellaria-ambiente-biossido-di-azoto-no2", "NO2")}
SNPA = "https://www.snpambiente.it"
PAGINE_SNPA = {"pm10": ["pm10-la-situazione-nel-{anno}"], "pm25": ["pm25-la-situazione-nel-{anno}"],
               "no2": ["no2-la-situazione-nel-{anno}", "biossido-di-azoto-la-situazione-nel-{anno}"]}
DATI = Path("dati")
STATO = DATI / "stato.json"
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) dati-aria/1.0"


def norm(h) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h or "").strip().lower()).strip("_")


def istat(v) -> str:
    try:
        n = int(float(str(v).replace(",", ".")))
    except ValueError:
        return ""
    return str(n).zfill(7)[-6:] if n > 0 else ""


def salva(path: Path, head: list[str], righe: list[list], stato: dict, chiave: str, fonte: str) -> None:
    if "id_comune" in head:
        i = head.index("id_comune")
        head = head + ["codice_istat"]
        righe = [r + [istat(r[i])] for r in righe]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerows(righe)
    impronta = hashlib.sha256(buf.getvalue().encode()).hexdigest()
    if path.exists() and stato.get(chiave, {}).get("sha256") == impronta:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(buf.getvalue(), encoding="utf-8")
    stato[chiave] = {"sha256": impronta, "righe": len(righe), "fonte": fonte, "aggiornato": str(date.today())}
    print(f"  {chiave}: {len(righe)} righe")


def tabella_xlsx(contenuto: bytes) -> tuple[list[str], list[list]]:
    ws = openpyxl.load_workbook(io.BytesIO(contenuto), read_only=True, data_only=True).worksheets[0]
    tutte = [list(r) for r in ws.iter_rows(values_only=True)]
    ih = next(k for k, r in enumerate(tutte) if any(norm(c) == "station_eu_code" for c in r))
    head = [norm(c) or f"col{j}" for j, c in enumerate(tutte[ih])]
    corpo = [["" if c is None else c for c in r] for r in tutte[ih + 1:] if any(c not in (None, "") for c in r)]
    return head, corpo


def main() -> int:
    DATI.mkdir(exist_ok=True)
    stato = json.loads(STATO.read_text(encoding="utf-8")) if STATO.exists() else {}
    # 1. serie storiche CSV
    pagina = S.get(ISPRA, timeout=60).text
    link = sorted(set(re.findall(r'href="([^"]+_statistiche(?:-\d)?\.csv)"', pagina)))
    ultimo_serie = 0
    for inq in ("pm10", "pm25", "no2", "o3"):
        cand = [l for l in link if f"_{inq}_" in l.lower() or f"-{inq}-" in l.lower()]
        if not cand:
            print(f"serie {inq}: nessun file")
            continue
        url = cand[-1] if cand[-1].startswith("http") else "https://www.isprambiente.gov.it" + cand[-1]
        anni = re.findall(r"(\d{4})_(\d{4})", url)
        if anni:
            ultimo_serie = max(ultimo_serie, int(anni[0][1]))
        testo = S.get(url, timeout=300).content.decode("cp1252", errors="replace")
        righe = list(csv.reader(io.StringIO(testo), delimiter=";"))
        head = [norm(h) for h in righe[0]]
        salva(DATI / "serie_storiche" / f"{inq}.csv", head, [r for r in righe[1:] if any(c.strip() for c in r)],
              stato, f"serie_storiche/{inq}", url)
    # 2. annuario (ultimo anno consolidato)
    for inq, (pag, sigla) in PAGINE_ANNUARIO.items():
        try:
            t = S.get(ANNUARIO + pag, timeout=60).text
            m = re.search(r'href="([^"]*TABELLA(?:_|%20| )*1_' + sigla + r'_(\d{4})[^"]*\.xlsx)"', t, re.I)
            if not m:
                print(f"annuario {inq}: tabella non trovata")
                continue
            url = m.group(1) if m.group(1).startswith("http") else ANNUARIO + m.group(1)
            head, corpo = tabella_xlsx(S.get(url, timeout=120).content)
            salva(DATI / "annuario" / f"{inq}_{m.group(2)}.csv", head, corpo, stato, f"annuario/{inq}_{m.group(2)}", url)
        except Exception as e:
            print(f"annuario {inq}: errore {str(e)[:120]}")
    # 3. tabelle preliminari SNPA per gli anni dopo le serie storiche
    for inq, modelli in PAGINE_SNPA.items():
        sigla = PAGINE_ANNUARIO[inq][1]
        for anno in range(max(ultimo_serie, 2022) + 1, date.today().year):
            for mod in modelli:
                try:
                    r = S.get(f"{SNPA}/{mod.format(anno=anno)}/", timeout=60)
                    if r.status_code != 200:
                        continue
                    m = re.search(r'href="([^"]*_' + str(anno) + "_" + sigla + r'_TABELLA[^"]*\.xlsx)"', r.text, re.I)
                    if not m:
                        continue
                    head, corpo = tabella_xlsx(S.get(m.group(1), timeout=120).content)
                    salva(DATI / "preliminari" / f"{inq}_{anno}.csv", head, corpo, stato, f"preliminari/{inq}_{anno}", m.group(1))
                    break
                except Exception as e:
                    print(f"preliminari {inq} {anno}: errore {str(e)[:120]}")
    STATO.write_text(json.dumps(stato, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
