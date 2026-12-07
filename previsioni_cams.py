"""Previsioni della qualità dell'aria e dei pollini per ogni comune italiano (CAMS, Copernicus).

Usa le previsioni europee CAMS (insieme di 11 modelli, griglia di 0,1° ≈ 10 km, passo orario, 4 giorni)
dall'Atmosphere Data Store. Per ogni comune prende il punto di griglia più vicino al centro abitato e scrive:
  previsioni_aria_orarie.csv.gz     valori orari (ora italiana)
  previsioni_aria_giornaliere.csv   medie e massimi giornalieri per comune
  stato_previsioni.json             corsa, fonte, avvisi

Uso: python previsioni_cams.py --uscita CARTELLA [--stato-precedente stato_previsioni.json] [--forza]
Richiede la chiave dell'Atmosphere Data Store in ADS_API_KEY (o CDS_API_KEY se è la stessa).
"""

import argparse
import csv
import gzip
import io
import json
import math
import os
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import requests
from scipy.spatial import cKDTree

import eccodes

ADS_URL = "https://ads.atmosphere.copernicus.eu/api"
DATASET = "cams-europe-air-quality-forecasts"
PUNTI_URL = os.environ.get(
    "PUNTI_URL",
    "https://raw.githubusercontent.com/addisfederico-web/meteo-portale/main/dati/punti_comuni.csv",
)
AREA = [47.2, 6.5, 35.4, 18.6]
ROMA = ZoneInfo("Europe/Rome")
# variabile della richiesta -> nome della colonna
VARIABILI = {
    "particulate_matter_10um": "pm10",
    "particulate_matter_2.5um": "pm25",
    "nitrogen_dioxide": "no2",
    "ozone": "o3",
    "sulphur_dioxide": "so2",
    "alder_pollen": "polline_ontano",
    "birch_pollen": "polline_betulla",
    "grass_pollen": "polline_graminacee",
    "mugwort_pollen": "polline_artemisia",
    "olive_pollen": "polline_olivo",
    "ragweed_pollen": "polline_ambrosia",
}
# parole del nome della variabile NetCDF (nome breve + long_name) -> colonna
RICONOSCI = [
    ("pm2p5", "pm25"), ("2.5", "pm25"), ("pm10", "pm10"), ("10 um", "pm10"), ("10um", "pm10"),
    ("no2", "no2"), ("nitrogen dioxide", "no2"), ("o3_", "o3"), ("ozone", "o3"),
    ("so2", "so2"), ("sulphur dioxide", "so2"),
    ("apg", "polline_ontano"), ("alder", "polline_ontano"), ("bpg", "polline_betulla"), ("birch", "polline_betulla"),
    ("gpg", "polline_graminacee"), ("grass", "polline_graminacee"), ("mpg", "polline_artemisia"),
    ("mugwort", "polline_artemisia"), ("opg", "polline_olivo"), ("olive", "polline_olivo"),
    ("rwpg", "polline_ambrosia"), ("ragweed", "polline_ambrosia"),
]
INQUINANTI = ["pm10", "pm25", "no2", "o3", "so2"]
POLLINI = [c for c in VARIABILI.values() if c.startswith("polline_")]
ORE = 96


def chiave():
    k = (os.environ.get("ADS_API_KEY") or os.environ.get("CDS_API_KEY") or "").strip().strip('"').strip("'")
    if ":" in k:
        k = k.split(":", 1)[1].strip()
    if not k:
        sys.exit("Manca la chiave dell'Atmosphere Data Store (ADS_API_KEY)")
    return k


def scarica(data, destinazione):
    import cdsapi
    c = cdsapi.Client(url=ADS_URL, key=chiave(), quiet=False, progress=False)
    richiesta = {
        "variable": list(VARIABILI),
        "model": ["ensemble"],
        "level": ["0"],
        "date": [f"{data}/{data}"],
        "type": ["forecast"],
        "time": ["00:00"],
        "leadtime_hour": [str(h) for h in range(ORE + 1)],
        "area": AREA,
    }
    # il formato accettato dal dataset è cambiato nel tempo: si prova in ordine
    errore = None
    for formato in ({"data_format": "netcdf"}, {"data_format": "netcdf_zip"}, {"format": "netcdf"}):
        print(f"Richiesta {DATASET} del {data}, {formato}")
        try:
            c.retrieve(DATASET, {**richiesta, **formato}, destinazione)
            break
        except Exception as e:  # richiesta rifiutata: prova il formato successivo
            print(f"  rifiutata: {e}")
            errore = e
    else:
        raise errore
    print(f"  scaricato {os.path.getsize(destinazione) / 1e6:.1f} MB")


def riconosci(nome, short):
    testo = f"{nome} {short}".lower()
    for parola, colonna in RICONOSCI:
        if parola in testo:
            return colonna
    return None


def leggi(percorso, punti):
    """{colonna: {istante UTC: valori nei comuni}} dal file NetCDF di CAMS."""
    import zipfile
    import netCDF4
    if zipfile.is_zipfile(percorso):
        cartella = os.path.dirname(percorso)
        with zipfile.ZipFile(percorso) as z:
            nomi = [n for n in z.namelist() if n.endswith(".nc")]
            z.extractall(cartella)
        file = [os.path.join(cartella, n) for n in nomi]
    else:
        file = [percorso]
    dati = defaultdict(dict)
    for nome_file in file:
        with netCDF4.Dataset(nome_file) as nc:
            lat = np.asarray(nc.variables["latitude"][:], dtype=float)
            lon = np.asarray(nc.variables["longitude"][:], dtype=float)
            lon = np.where(lon > 180, lon - 360, lon)
            LA, LO = np.meshgrid(lat, lon, indexing="ij")
            indici = vicini(punti, LA.ravel(), LO.ravel())
            tvar = next(v for v in ("time", "valid_time", "forecast_period") if v in nc.variables)
            tv = nc.variables[tvar]
            unita_t = getattr(tv, "units", "")
            print(f"Tempo: {tvar} units={unita_t!r} long_name={getattr(tv, 'long_name', '')!r}")
            if "since" in unita_t:
                istanti = netCDF4.num2date(tv[:], unita_t, only_use_cftime_datetimes=False,
                                           only_use_python_datetimes=True)
                istanti = [datetime(t.year, t.month, t.day, t.hour, tzinfo=timezone.utc) for t in istanti]
            else:
                # CAMS Europa: units "hours", long_name "FORECAST time from AAAAMMGG"
                import re
                m = re.search(r"(\d{8})", getattr(tv, "long_name", "")) or re.search(r"(\d{8})", os.path.basename(nome_file))
                base_t = datetime.strptime(m.group(1), "%Y%m%d").replace(tzinfo=timezone.utc) if m else \
                    datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
                istanti = [base_t + timedelta(hours=float(h)) for h in np.asarray(tv[:], dtype=float)]
            if tvar == "forecast_period":
                print("Attenzione: tempo espresso come anticipo di previsione")
            print(f"{os.path.basename(nome_file)}: dimensioni {dict((k, len(d)) for k, d in nc.dimensions.items())}")
            for nome, var in nc.variables.items():
                if var.ndim < 3:
                    continue
                testo = f"{nome} {getattr(var, 'long_name', '')} {getattr(var, 'species', '')}"
                colonna = riconosci(testo, "")
                unita = getattr(var, "units", "")
                print(f"  {nome:12} {testo[:60]:60} [{unita}] -> {colonna}")
                if colonna is None:
                    continue
                arr = np.ma.filled(np.asarray(var[:], dtype=float), np.nan) if np.ma.isMaskedArray(var[:]) \
                    else np.asarray(var[:], dtype=float)
                # dimensioni attese: tempo, (livello), lat, lon
                arr = arr.reshape(arr.shape[0], -1, arr.shape[-2] * arr.shape[-1])[:, 0, :]
                if colonna in INQUINANTI and unita.replace(" ", "") in ("kgm**-3", "kgm-3", "kg/m3"):
                    arr = arr * 1e9
                for k, t in enumerate(istanti):
                    dati[colonna][t] = arr[k, indici]
    return dati


def vicini(punti, lat, lon):
    def xyz(la, lo):
        la, lo = np.radians(la), np.radians(lo)
        return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
    d, i = cKDTree(xyz(lat, lon)).query(xyz(np.array([p["lat"] for p in punti]), np.array([p["lon"] for p in punti])))
    km = d * 6371
    print(f"Distanza dal punto di griglia: media {km.mean():.1f} km, massima {km.max():.1f} km")
    return i


def r1(x):
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 1)


def media(xs):
    a = np.array(xs, dtype=float)
    return float(np.nanmean(a)) if np.any(~np.isnan(a)) else float("nan")


def massimo(xs):
    a = np.array(xs, dtype=float)
    return float(np.nanmax(a)) if np.any(~np.isnan(a)) else float("nan")


def max_media_mobile(xs, finestra=8):
    a = np.array(xs, dtype=float)
    if len(a) < finestra or np.all(np.isnan(a)):
        return float("nan")
    m = [np.nanmean(a[k:k + finestra]) for k in range(len(a) - finestra + 1)]
    return float(np.nanmax(m))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uscita", required=True)
    ap.add_argument("--stato-precedente")
    ap.add_argument("--forza", action="store_true")
    args = ap.parse_args()

    oggi = datetime.now(timezone.utc).date().isoformat()
    precedente = None
    if args.stato_precedente and os.path.exists(args.stato_precedente):
        try:
            with open(args.stato_precedente, encoding="utf-8") as f:
                precedente = json.load(f).get("corsa")
        except (json.JSONDecodeError, OSError):
            precedente = None
    if precedente == oggi and not args.forza:
        print(f"Corsa del {oggi} già elaborata")
        return False

    r = requests.get(PUNTI_URL, timeout=120)
    r.raise_for_status()
    r.encoding = "utf-8"
    punti = list(csv.DictReader(io.StringIO(r.text)))
    for p in punti:
        p["lat"], p["lon"] = float(p["lat"]), float(p["lon"])
    print(f"{len(punti)} comuni")

    lavoro = tempfile.mkdtemp(prefix="cams_")
    try:
        percorso = os.path.join(lavoro, "cams.grib")
        scarica(oggi, percorso)
        dati = leggi(percorso, punti)
    finally:
        shutil.rmtree(lavoro, ignore_errors=True)

    mancanti = [c for c in VARIABILI.values() if c not in dati]
    avvisi = [f"campo assente: {c}" for c in mancanti]
    if any(c in mancanti for c in ("pm10", "pm25", "no2", "o3")):
        sys.exit(f"Inquinanti principali mancanti: {mancanti}")
    colonne = [c for c in VARIABILI.values() if c in dati]
    istanti = sorted(set().union(*[set(v) for v in dati.values()]))
    nan = np.full(len(punti), np.nan)

    os.makedirs(args.uscita, exist_ok=True)
    per_giorno = defaultdict(lambda: defaultdict(list))  # (i, data) -> colonna -> valori orari
    with gzip.open(os.path.join(args.uscita, "previsioni_aria_orarie.csv.gz"), "wt", encoding="utf-8",
                   newline="") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "data_ora"] + colonne)
        for t in istanti:
            locale = t.astimezone(ROMA)
            valori = {c: dati[c].get(t, nan) for c in colonne}
            for i, p in enumerate(punti):
                w.writerow([p["codice_istat"], locale.isoformat(timespec="minutes")]
                           + [r1(valori[c][i]) for c in colonne])
                for c in colonne:
                    per_giorno[(i, locale.date())][c].append(float(valori[c][i]))

    campi = ["codice_istat", "comune", "sigla_provincia", "data", "ore_previste",
             "pm10_media", "pm10_max", "pm25_media", "pm25_max", "no2_media", "no2_max",
             "o3_max", "o3_max_media_8h", "so2_max"] + [f"{p}_media" for p in POLLINI] + [f"{p}_max" for p in POLLINI]
    giorni = Counter()
    with open(os.path.join(args.uscita, "previsioni_aria_giornaliere.csv"), "w", encoding="utf-8",
              newline="") as f:
        w = csv.DictWriter(f, fieldnames=campi)
        w.writeheader()
        for (i, data), v in sorted(per_giorno.items(), key=lambda x: (punti[x[0][0]]["codice_istat"], x[0][1])):
            ore = max(len(x) for x in v.values())
            if ore < 12:
                continue
            giorni[data.isoformat()] += 1
            riga = {"codice_istat": punti[i]["codice_istat"], "comune": punti[i]["comune"],
                    "sigla_provincia": punti[i]["sigla_provincia"], "data": data.isoformat(), "ore_previste": ore}
            for c in ("pm10", "pm25", "no2"):
                riga[f"{c}_media"] = r1(media(v.get(c, [])))
                riga[f"{c}_max"] = r1(massimo(v.get(c, [])))
            riga["o3_max"] = r1(massimo(v.get("o3", [])))
            riga["o3_max_media_8h"] = r1(max_media_mobile(v.get("o3", [])))
            riga["so2_max"] = r1(massimo(v.get("so2", [])))
            for p in POLLINI:
                riga[f"{p}_media"] = r1(media(v.get(p, [])))
                riga[f"{p}_max"] = r1(massimo(v.get(p, [])))
            w.writerow(riga)

    stato = {
        "corsa": oggi,
        "fonte": "Copernicus Atmosphere Monitoring Service (CAMS), European air quality forecasts, ensemble",
        "elaborato_il": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "comuni": len(punti),
        "prima_ora": istanti[0].astimezone(ROMA).isoformat(timespec="minutes"),
        "ultima_ora": istanti[-1].astimezone(ROMA).isoformat(timespec="minutes"),
        "giorni": dict(sorted(giorni.items())),
        "avvisi": avvisi,
    }
    with open(os.path.join(args.uscita, "stato_previsioni.json"), "w", encoding="utf-8") as f:
        json.dump(stato, f, ensure_ascii=False, indent=2)
    print(json.dumps(stato, ensure_ascii=False, indent=2))
    return True


if __name__ == "__main__":
    nuovo = main()
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"aggiornato={'true' if nuovo else 'false'}\n")
