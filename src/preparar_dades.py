"""
Construeix la taula de modelització a partir de les dades crues de data/raw/.

Sortides (a data/processed/):
  - crims_setmanals_area.csv : una fila per (community area, setmana), amb el nombre
    de crims total i per grups de tipus. La graella àrea x setmana és COMPLETA:
    una setmana sense cap crim registrat en una àrea no apareix a les dades crues,
    i aquí val 0 (no és un valor desconegut).
  - arees.csv : número, nom, centroide i superfície de les 77 community areas.

Ús:  python src/preparar_dades.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ARREL = Path(__file__).resolve().parents[1]
DIR_RAW = ARREL / "data" / "raw"
DIR_PROC = ARREL / "data" / "processed"

# Setmanes de dilluns a diumenge. Només setmanes completes dins de 2015-2025.
PRIMERA_SETMANA = pd.Timestamp("2015-01-05")   # primer dilluns de 2015
ULTIMA_SETMANA = pd.Timestamp("2025-12-22")    # última setmana completa de 2025
N_AREES = 77

# Agrupació dels tipus de crim (primary_type) en famílies
GRUPS = {
    "violents": ["HOMICIDE", "BATTERY", "ASSAULT", "ROBBERY", "CRIMINAL SEXUAL ASSAULT",
                 "CRIM SEXUAL ASSAULT", "KIDNAPPING", "HUMAN TRAFFICKING"],
    "propietat": ["THEFT", "BURGLARY", "MOTOR VEHICLE THEFT", "CRIMINAL DAMAGE", "ARSON"],
    # Delictes que es detecten sobretot per iniciativa de la policia (no per denúncia)
    "policials": ["NARCOTICS", "OTHER NARCOTIC VIOLATION", "WEAPONS VIOLATION",
                  "CONCEALED CARRY LICENSE VIOLATION", "PROSTITUTION", "GAMBLING",
                  "LIQUOR LAW VIOLATION", "INTERFERENCE WITH PUBLIC OFFICER", "PUBLIC INDECENCY"],
}


def grup_de(tipus: str) -> str:
    for g, llista in GRUPS.items():
        if tipus in llista:
            return g
    return "altres"


def carrega_diari() -> pd.DataFrame:
    """Comptes diaris per àrea i tipus, 2015-2025."""
    fitxers = sorted(DIR_RAW.glob("crims_dia_area_tipus_*.csv"))
    if not fitxers:
        raise FileNotFoundError("No hi ha dades a data/raw/. Executa src/descarregar_dades.py")
    df = pd.concat((pd.read_csv(f) for f in fitxers), ignore_index=True)
    df["dia"] = pd.to_datetime(df["dia"].str.slice(0, 10))
    df["community_area"] = pd.to_numeric(df["community_area"], errors="coerce")
    return df


def setmanal(diari: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    info = {"crims_totals": int(diari["n"].sum())}
    valida = diari["community_area"].between(1, N_AREES)
    info["crims_sense_area_valida"] = int(diari.loc[~valida, "n"].sum())
    d = diari[valida].copy()
    d["community_area"] = d["community_area"].astype(int)
    d["setmana"] = d["dia"] - pd.to_timedelta(d["dia"].dt.dayofweek, unit="D")
    d = d[(d["setmana"] >= PRIMERA_SETMANA) & (d["setmana"] <= ULTIMA_SETMANA)]
    info["crims_fora_setmanes_completes"] = int(diari.loc[valida, "n"].sum() - d["n"].sum())
    d["grup"] = d["primary_type"].map(grup_de)

    taula = (d.pivot_table(index=["community_area", "setmana"], columns="grup", values="n",
                           aggfunc="sum", fill_value=0)
               .add_prefix("n_"))
    # Graella completa: 77 àrees x totes les setmanes (els buits són 0 crims)
    setmanes = pd.date_range(PRIMERA_SETMANA, ULTIMA_SETMANA, freq="7D")
    idx = pd.MultiIndex.from_product([range(1, N_AREES + 1), setmanes],
                                     names=["community_area", "setmana"])
    info["parells_area_setmana_sense_crims"] = int(len(idx) - len(taula))
    taula = taula.reindex(idx, fill_value=0)
    for g in list(GRUPS) + ["altres"]:
        if f"n_{g}" not in taula:
            taula[f"n_{g}"] = 0
    cols = [f"n_{g}" for g in list(GRUPS) + ["altres"]]
    taula = taula[cols].astype(int)
    taula.insert(0, "n_total", taula[cols].sum(axis=1))
    return taula.reset_index(), info


def arees() -> pd.DataFrame:
    gj = json.loads((DIR_RAW / "community_areas.geojson").read_text(encoding="utf-8"))
    files = []
    for f in gj["features"]:
        p = f["properties"]
        punts = np.array([pt for poli in f["geometry"]["coordinates"] for anell in poli for pt in anell])
        files.append({"community_area": int(p["area_numbe"]),
                      "nom": p["community"].title(),
                      "lon": punts[:, 0].mean(), "lat": punts[:, 1].mean(),
                      "superficie_km2": float(p["shape_area"]) * 0.092903 / 1e6})  # peus² -> km²
    return pd.DataFrame(files).sort_values("community_area").reset_index(drop=True)


def main() -> None:
    DIR_PROC.mkdir(parents=True, exist_ok=True)
    taula, info = setmanal(carrega_diari())
    taula.to_csv(DIR_PROC / "crims_setmanals_area.csv", index=False)
    arees().to_csv(DIR_PROC / "arees.csv", index=False)
    print(f"Taula setmanal: {taula.shape[0]} files ({taula['community_area'].nunique()} àrees x "
          f"{taula['setmana'].nunique()} setmanes)")
    for k, v in info.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
