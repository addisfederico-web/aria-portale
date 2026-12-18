"""Rumore: esposizione della popolazione al rumore secondo le mappe acustiche strategiche (direttiva
2002/49/CE, END), round 2022 (dati 2021), dai servizi dell'Agenzia europea dell'ambiente (EEA).

Scrive in dati/rumore/:
  agglomerati.csv          per agglomerato e sorgente (strade, ferrovie, aeroporti, industria): abitanti e
                           persone esposte per fascia di Lden (giorno-sera-notte) e Lnight (notte)
  comuni_agglomerati.csv   comuni il cui centro abitato cade nell'area dell'agglomerato
  aeroporti.csv            grandi aeroporti: persone esposte per fascia
  stato.json               fonte e disponibilità delle curve di rumore

Le curve di rumore vettoriali del round 2022 (sdi.eea.europa.eu) servono per il livello del singolo
indirizzo: finché il download dell'EEA non risponde, stato.json lo segnala e lo script non le usa.
"""
import csv
import io
import json
import os
from datetime import datetime, timezone

import requests
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

SERVIZIO = "https://noise.discomap.eea.europa.eu/arcgis/rest/services/noiseStoryMap/Noise_exposure_2025/MapServer"
LAYER_AGGLOMERATI = 76
# un layer "City Area" per gruppo: serve solo a leggere il codice NoiseSource di ogni sorgente
LAYER_SORGENTI = {"industria": 14, "strade": 31, "ferrovie": 48, "aeroporti": 65}
CURVE_2022 = "https://sdi.eea.europa.eu/data/853e72e4-4642-47d1-8556-2cc231bd43e0"
PUNTI_URL = os.environ.get(
    "PUNTI_URL", "https://raw.githubusercontent.com/addisfederico-web/meteo-portale/main/dati/punti_comuni.csv")
CARTELLA = os.path.join("dati", "rumore")

FASCE_LDEN = [("NLD5559", "lden_55_59"), ("NLD6064", "lden_60_64"), ("NLD6569", "lden_65_69"),
              ("NLD7074", "lden_70_74"), ("NLD75", "lden_75_oltre")]
FASCE_LNIGHT = [("NLN5054", "lnight_50_54"), ("NLN5559", "lnight_55_59"), ("NLN6064", "lnight_60_64"),
                ("NLN6569", "lnight_65_69"), ("NLN70", "lnight_70_oltre")]
FASCE_AEROPORTI = [("NLDEN5559", "lden_55_59"), ("NLDEN6064", "lden_60_64"), ("NLDEN6569", "lden_65_69"),
                   ("NLDEN7074", "lden_70_74"), ("NLDEN75", "lden_75_oltre"), ("NLNight5054", "lnight_50_54"),
                   ("NLNight5559", "lnight_55_59"), ("NLNight6064", "lnight_60_64"),
                   ("NLNight6569", "lnight_65_69"), ("NLNight70", "lnight_70_oltre")]

s = requests.Session()
s.headers["User-Agent"] = "aria-portale (GitHub Actions)"


def interroga(layer, **p):
    r = s.get(f"{SERVIZIO}/{layer}/query", params={"f": "json", "where": "CTRYID='IT'", "outFields": "*", **p},
              timeout=300)
    r.raise_for_status()
    d = r.json()
    if "error" in d:
        raise RuntimeError(f"layer {layer}: {d['error']}")
    return d.get("features") or []


def nome_pulito(n):
    """'Reggio nell''Emilia' (nome con apici SQL nel servizio EEA) -> Reggio nell'Emilia"""
    n = (n or "").strip()
    if len(n) > 1 and n[0] == n[-1] == "'":
        n = n[1:-1].replace("''", "'")
    return n


def valore(v):
    """-1 e -2 nel servizio EEA indicano dato non comunicato o non disponibile."""
    return "" if v is None or (isinstance(v, (int, float)) and v < 0) else int(round(v))


def percentuale(esposti, abitanti):
    if esposti is None or esposti < 0 or not abitanti or abitanti <= 0:
        return ""
    return round(100 * esposti / abitanti, 1)


def scrivi(nome, righe, campi):
    percorso = os.path.join(CARTELLA, nome)
    testo = io.StringIO()
    w = csv.DictWriter(testo, fieldnames=campi, delimiter=";", lineterminator="\n")
    w.writeheader()
    w.writerows(righe)
    vecchio = open(percorso, encoding="utf-8").read() if os.path.exists(percorso) else None
    if vecchio != testo.getvalue():
        with open(percorso, "w", encoding="utf-8") as f:
            f.write(testo.getvalue())
    print(f"{percorso}: {len(righe)} righe ({'aggiornato' if vecchio != testo.getvalue() else 'invariato'})")


def area_esri(g):
    """Poligono ESRI (anelli esterni in senso orario, buchi in senso antiorario) -> geometria shapely."""
    if not g or not g.get("rings"):
        return None
    poligoni = [Polygon(r) for r in g["rings"] if len(r) >= 4]
    esterni = [p.buffer(0) for p in poligoni if not p.exterior.is_ccw]
    buchi = [p.buffer(0) for p in poligoni if p.exterior.is_ccw]
    area = unary_union(esterni or [p.buffer(0) for p in poligoni])
    return area.difference(unary_union(buchi)) if buchi and esterni else area


def main():
    os.makedirs(CARTELLA, exist_ok=True)

    codici = {}
    for nome, layer in LAYER_SORGENTI.items():
        f = interroga(layer, returnGeometry="false", resultRecordCount=1)
        if f:
            codici[f[0]["attributes"]["NoiseSource"]] = nome
    print("sorgenti:", codici)

    righe, aree = [], {}
    for f in interroga(LAYER_AGGLOMERATI, returnGeometry="true", outSR=4326, maxAllowableOffset=0.0005):
        a = f["attributes"]
        riga = {"id_agglomerato": a["RLID"], "agglomerato": nome_pulito(a["AGGLOMERAT"]),
                "sorgente": codici.get(a.get("NoiseSource"), f"sorgente_{a.get('NoiseSource')}"),
                "abitanti": valore(a.get("N_INHAB"))}
        for campo, col in FASCE_LDEN + FASCE_LNIGHT:
            riga[col] = valore(a.get(campo))
        riga["lden_55_oltre"] = valore(a.get("SNLD55"))
        riga["perc_lden_55_oltre"] = percentuale(a.get("SNLD55"), a.get("N_INHAB"))
        riga["lnight_50_oltre"] = valore(a.get("SNLN50"))
        riga["perc_lnight_50_oltre"] = percentuale(a.get("SNLN50"), a.get("N_INHAB"))
        righe.append(riga)
        if a["RLID"] not in aree:
            g = area_esri(f.get("geometry"))
            if g is not None and not g.is_empty:
                aree[a["RLID"]] = (nome_pulito(a["AGGLOMERAT"]), g)
    righe.sort(key=lambda r: (r["agglomerato"], r["sorgente"]))
    scrivi("agglomerati.csv", righe,
           ["id_agglomerato", "agglomerato", "sorgente", "abitanti"] + [c for _, c in FASCE_LDEN]
           + ["lden_55_oltre", "perc_lden_55_oltre"] + [c for _, c in FASCE_LNIGHT]
           + ["lnight_50_oltre", "perc_lnight_50_oltre"])

    # comuni nell'area dell'agglomerato (dal punto del centro abitato)
    r = s.get(PUNTI_URL, timeout=120)
    r.raise_for_status()
    punti = list(csv.DictReader(io.StringIO(r.text)))
    preparate = {k: (n, prep(g)) for k, (n, g) in aree.items()}
    comuni = []
    for p in punti:
        pt = Point(float(p["lon"]), float(p["lat"]))
        for rlid, (nome, g) in preparate.items():
            if g.contains(pt):
                comuni.append({"codice_istat": p["codice_istat"], "comune": p["comune"],
                               "id_agglomerato": rlid, "agglomerato": nome})
    comuni.sort(key=lambda c: (c["agglomerato"], c["codice_istat"]))
    scrivi("comuni_agglomerati.csv", comuni, ["codice_istat", "comune", "id_agglomerato", "agglomerato"])
    senza = sorted({n for n, _ in aree.values()} - {c["agglomerato"] for c in comuni})
    print(f"agglomerati con area: {len(aree)}; senza comuni assegnati: {senza}")

    # grandi aeroporti: i layer del gruppo aviazione con il nome dell'aeroporto
    aeroporti = {}
    for layer in range(52, 76):
        try:
            feats = interroga(layer, returnGeometry="true", outSR=4326)
        except Exception as e:
            print(f"layer {layer}: {e}")
            continue
        for f in feats:
            a = f["attributes"]
            if not a.get("AIRPORT_NAME"):
                break
            g = f.get("geometry") or {}
            riga = {"aeroporto": a["AIRPORT_NAME"], "movimenti_annui": valore(a.get("ANNUALTRAF")),
                    "lat": round(g["y"], 5) if "y" in g else "", "lon": round(g["x"], 5) if "x" in g else ""}
            for campo, col in FASCE_AEROPORTI:
                riga[col] = valore(a.get(campo))
            riga["lden_55_oltre"] = valore(a.get("SNLD55"))
            riga["lnight_50_oltre"] = valore(a.get("SNLN50"))
            aeroporti.setdefault(riga["aeroporto"], riga)
    scrivi("aeroporti.csv", sorted(aeroporti.values(), key=lambda r: r["aeroporto"]),
           ["aeroporto", "movimenti_annui", "lat", "lon"] + [c for _, c in FASCE_AEROPORTI]
           + ["lden_55_oltre", "lnight_50_oltre"])

    # curve di rumore 2022: solo verifica di disponibilità
    try:
        http = s.get(CURVE_2022, timeout=60).status_code
    except Exception as e:
        http = f"errore: {type(e).__name__}"
    print("curve di rumore 2022 (sdi.eea.europa.eu):", http)
    stato = {
        "fonte": "Agenzia europea dell'ambiente (EEA), dati comunicati dall'Italia ai sensi della direttiva "
                 "2002/49/CE (END), round 2022 (anno 2021), CC BY 4.0",
        "servizio": SERVIZIO,
        "agglomerati": len({r["id_agglomerato"] for r in righe}),
        "comuni_in_agglomerati": len(comuni),
        "aeroporti": len(aeroporti),
        "curve_rumore_2022": {"url": CURVE_2022, "disponibili": http == 200},
    }
    percorso = os.path.join(CARTELLA, "stato.json")
    vecchio = json.load(open(percorso, encoding="utf-8")) if os.path.exists(percorso) else {}
    if {k: v for k, v in vecchio.items() if k != "verificato"} != stato:
        stato["verificato"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with open(percorso, "w", encoding="utf-8") as f:
            json.dump(stato, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
