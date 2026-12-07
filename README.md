# aria-portale

Qualità dell'aria in Italia per stazione di monitoraggio, con il codice Istat del comune: PM10, PM2,5, biossido di azoto (NO2) e ozono (O3). Dati della rete SNPA (ISPRA e agenzie regionali per l'ambiente).

## File

| Cartella | Contenuto |
|---|---|
| `dati/serie_storiche/<inquinante>.csv` | Statistiche annuali per stazione (media annua, superamenti, percentili, classe di concentrazione, tipo di zona e di stazione, coordinate) dal 2001-2004 al 2022 |
| `dati/annuario/<inquinante>_<anno>.csv` | Ultimo anno consolidato dall'Annuario dei dati ambientali ISPRA (Tabella 1, stazioni di monitoraggio) |
| `dati/preliminari/<inquinante>_<anno>.csv` | Tabelle preliminari SNPA degli anni successivi |
| `dati/stato.json` | File elaborati con link alla fonte |

Inquinanti: `pm10`, `pm25`, `no2` (serie, annuario e preliminari) e `o3` (solo serie storiche). Limiti di legge sulla media annua: PM10 40 µg/m³, PM2,5 25 µg/m³, NO2 40 µg/m³. Le stazioni sono circa 600; per i comuni senza stazione si usa la più vicina.

## Aggiornamento

Il workflow gira ogni mese il giorno 20 e riscrive un file solo se è cambiato. Fonte: ISPRA - SNPA, licenza CC-BY 4.0.

## Acque di balneazione

| File | Contenuto |
|---|---|
| `dati/balneazione/acque_balneazione.csv` | Ogni area di balneazione italiana (mare, laghi, fiumi) con comune, coordinate e classificazione di qualità per stagione (eccellente, buona, sufficiente, scarsa) dal 1990 |

Fonte: Agenzia Europea dell'Ambiente (EEA), banca dati WISE della direttiva 2006/7/CE (dati trasmessi dall'Italia), CC BY 4.0. Aggiornamento mensile insieme alla qualità dell'aria (`balneazione.py`).

## Previsioni della qualità dell'aria e dei pollini (CAMS)

Ogni giorno, previsioni orarie per 4 giorni per ogni comune dal servizio europeo Copernicus CAMS (insieme di 11 modelli, griglia di 0,1° ≈ 10 km), nel punto del centro abitato (da `meteo-portale`). I file stanno nel branch **`previsioni`**, che contiene solo l'ultima previsione:

| File | Contenuto |
|---|---|
| `previsioni_aria_giornaliere.csv` | Per comune e giorno: PM10, PM2,5 e NO2 (media e massimo), O3 (massimo orario e massima media mobile su 8 ore), SO2 (massimo), pollini di ontano, betulla, graminacee, artemisia, olivo e ambrosia (media e massimo) |
| `previsioni_aria_orarie.csv.gz` | Gli stessi valori ora per ora (ora italiana) |
| `stato_previsioni.json` | Giorno della corsa, intervallo coperto, avvisi |

Unità: inquinanti in µg/m³, pollini in granuli/m³. I pollini sono calcolati solo nella loro stagione: fuori stagione i valori sono zero o assenti.

Indirizzo diretto: `https://raw.githubusercontent.com/addisfederico-web/aria-portale/previsioni/previsioni_aria_giornaliere.csv` (il repository deve essere pubblico perché l'indirizzo funzioni senza token).

Il workflow `previsioni_aria.yml` gira ogni giorno alle 09:20 e alle 12:20 UTC e richiede il secret `ADS_API_KEY`: il Personal Access Token del profilo su ads.atmosphere.copernicus.eu, con la licenza CAMS accettata.

Fonte: Copernicus Atmosphere Monitoring Service (CAMS), European air quality forecasts. Contiene informazioni modificate del Copernicus Atmosphere Monitoring Service.

