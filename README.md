# aria-portale-immobiliare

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
