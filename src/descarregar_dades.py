"""
Descàrrega de les dades crues de crims de Chicago (2015-2025).

Font: City of Chicago Data Portal, conjunt "Crimes - 2001 to Present" (ijzp-q8t2),
que és la mateixa taula que Kaggle publica com a dataset de BigQuery
(https://www.kaggle.com/datasets/chicago/chicago-crime, taula
`bigquery-public-data.chicago_crime.crime`).

No es descarreguen els ~2,8 milions d'incidents un per un: l'agregació es fa al
servidor amb SoQL (l'equivalent SQL de l'API Socrata). Totes les consultes estan
definides a `CONSULTES` i són exactament les que es van fer servir per generar
els fitxers de `data/raw/`.

Ús:
    python src/descarregar_dades.py            # prepara data/raw/
    python src/descarregar_dades.py --forca    # torna a descarregar-ho tot de l'API

Si existeix `data/raw/dades_chicago_raw.zip` (inclòs al repositori, 9 MB), només el
descomprimeix. Si no, ho descarrega de l'API (uns minuts; el servidor agrega ~2,8 M de files).
"""
from __future__ import annotations

import argparse
import time
import zipfile
from pathlib import Path
from urllib.parse import urlencode

import requests

API = "https://data.cityofchicago.org/resource/ijzp-q8t2.csv"
API_AREES = "https://data.cityofchicago.org/resource/igwz-8jzy.geojson"
ANYS = range(2015, 2026)  # 2015..2025 (anys complets)
BASE = "date >= '2015-01-01T00:00:00' AND date < '2026-01-01T00:00:00'"
COLS_PERDUTS = ["case_number", "block", "iucr", "description", "location_description",
                "beat", "district", "ward", "community_area", "fbi_code",
                "x_coordinate", "y_coordinate", "latitude", "longitude"]

ARREL = Path(__file__).resolve().parents[1]
DIR_RAW = ARREL / "data" / "raw"
ZIP = DIR_RAW / "dades_chicago_raw.zip"


def consultes() -> list[tuple[str, str, dict]]:
    """Llista de (nom_fitxer, url, paràmetres SoQL)."""
    c = []
    for y in ANYS:
        w = f"date >= '{y}-01-01T00:00:00' AND date < '{y + 1}-01-01T00:00:00'"
        # Comptes diaris per àrea i tipus de crim: base de tot el projecte
        c.append((f"crims_dia_area_tipus_{y}.csv", API, {
            "$select": "date_trunc_ymd(date) AS dia, community_area, primary_type, count(*) AS n",
            "$where": w, "$group": "dia, community_area, primary_type", "$limit": "10000000"}))
        # Comptes per any, dia de la setmana, hora i tipus (només per a l'exploració)
        c.append((f"hora_dia_tipus_{y}.csv", API, {
            "$select": "date_extract_y(date) AS any, date_extract_dow(date) AS dia_setmana, "
                       "date_extract_hh(date) AS hora, primary_type, count(*) AS n",
            "$where": w, "$group": "any, dia_setmana, hora, primary_type", "$limit": "10000000"}))
    c.append(("arrestos_tipus_any.csv", API, {
        "$select": "year, primary_type, arrest, domestic, count(*) AS n",
        "$where": BASE, "$group": "year, primary_type, arrest, domestic", "$limit": "10000000"}))
    c.append(("lloc_any.csv", API, {
        "$select": "year, location_description, count(*) AS n",
        "$where": BASE, "$group": "year, location_description", "$limit": "10000000"}))
    c.append(("valors_perduts.csv", API, {
        "$select": "year, count(*) AS total, " + ", ".join(f"count({x}) AS nn_{x}" for x in COLS_PERDUTS),
        "$where": BASE, "$group": "year", "$order": "year"}))
    # Mostra d'incidents individuals (una setmana) per descriure els atributs originals
    c.append(("mostra_crims_setmana_2024.csv", API, {
        "$where": "date >= '2024-06-03T00:00:00' AND date < '2024-06-10T00:00:00'",
        "$order": "date", "$limit": "20000"}))
    # Límits de les 77 community areas (per als mapes)
    c.append(("community_areas.geojson", API_AREES, {"$limit": "100"}))
    return c


def descarrega(url: str, params: dict, intents: int = 4) -> str:
    for k in range(intents):
        try:
            r = requests.get(url + "?" + urlencode(params), timeout=600)
            if r.status_code == 200:
                return r.text
            print(f"   estat {r.status_code}, reintentant...")
        except requests.RequestException as e:
            print(f"   error {e}, reintentant...")
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"No s'ha pogut descarregar {url}")


def assegura_dades(forca: bool = False) -> None:
    """Deixa a data/raw/ tots els fitxers de CONSULTES (descomprimint el zip o descarregant)."""
    DIR_RAW.mkdir(parents=True, exist_ok=True)
    falten = [nom for nom, _, _ in consultes() if not (DIR_RAW / nom).exists()]
    if not falten and not forca:
        return
    if ZIP.exists() and not forca:
        with zipfile.ZipFile(ZIP) as z:
            z.extractall(DIR_RAW)
        print(f"Descomprimit {ZIP.name} ({len(falten)} fitxers)")
        return
    for nom, url, params in consultes():
        desti = DIR_RAW / nom
        if desti.exists() and not forca:
            print(f"[ja hi és] {nom}")
            continue
        t0 = time.time()
        text = descarrega(url, params)
        desti.write_text(text, encoding="utf-8")
        print(f"[ok] {nom}: {len(text) / 1e6:.1f} MB en {time.time() - t0:.0f} s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--forca", action="store_true", help="tornar a descarregar de l'API")
    args = ap.parse_args()
    assegura_dades(args.forca)


if __name__ == "__main__":
    main()
