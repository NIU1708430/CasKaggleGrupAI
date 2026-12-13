"""
Variables (features) per predir el nombre de crims d'una àrea en una setmana.

Regla de disseny: la predicció es fa el diumenge al vespre per a la setmana que
comença l'endemà. Per tant, cada variable de la fila (àrea a, setmana t) només pot
fer servir informació fins a la setmana t-1. Tots els retards (lags) i les mitjanes
mòbils fan shift(1) ABANS de calcular res: així cap fila veu el seu propi target.

Calcular aquestes variables abans de partir train/test és correcte, perquè cada fila
només mira cap al passat i no s'ajusta cap paràmetre amb les dades. El que sí s'ha
d'ajustar només amb train (escalat, codificació) va dins del Pipeline.
"""
from __future__ import annotations

import pandas as pd

GRUPS = ["violents", "propietat", "policials", "altres"]
LAGS = [1, 2, 3, 4, 52]
FINESTRES = [4, 12, 52]


def _festius(setmanes: pd.Series) -> pd.Series:
    """1 si la setmana (dl-dg) conté un festiu federal important dels EUA.
    És informació de calendari, coneguda per endavant (no és cap fuga)."""
    def te_festiu(dilluns: pd.Timestamp) -> int:
        dies = pd.date_range(dilluns, periods=7)
        for d in dies:
            if (d.month, d.day) in [(1, 1), (7, 4), (12, 25)]:
                return 1
            if d.month == 11 and d.weekday() == 3 and 22 <= d.day <= 28:   # Thanksgiving
                return 1
            if d.month == 5 and d.weekday() == 0 and d.day >= 25:           # Memorial Day
                return 1
            if d.month == 9 and d.weekday() == 0 and d.day <= 7:            # Labor Day
                return 1
        return 0
    uniques = {s: te_festiu(s) for s in setmanes.unique()}
    return setmanes.map(uniques)


def afegeix_features(df: pd.DataFrame) -> pd.DataFrame:
    """Rep la taula setmanal completa (àrea x setmana) i hi afegeix les variables."""
    df = df.sort_values(["community_area", "setmana"]).reset_index(drop=True).copy()
    g = df.groupby("community_area")["n_total"]

    for k in LAGS:
        df[f"lag_{k}"] = g.shift(k)
    for w in FINESTRES:
        df[f"mitjana_{w}"] = g.transform(lambda s, w=w: s.shift(1).rolling(w).mean())
    # Mitjanes mòbils exponencials: donen més pes a les setmanes més recents
    for hl in [1, 3, 8]:
        df[f"ewm_{hl}"] = g.transform(lambda s, hl=hl: s.shift(1).ewm(halflife=hl).mean())
    df["desv_12"] = g.transform(lambda s: s.shift(1).rolling(12).std())
    # Tendència recent: mitjana de les últimes 4 setmanes respecte de les últimes 52
    df["tendencia_4_52"] = df["mitjana_4"] / (df["mitjana_52"] + 1)

    for grup in GRUPS:
        df[f"{grup}_lag_1"] = df.groupby("community_area")[f"n_{grup}"].shift(1)
        df[f"{grup}_mitjana_4"] = df.groupby("community_area")[f"n_{grup}"].transform(
            lambda s: s.shift(1).rolling(4).mean())

    # Total de la ciutat la setmana anterior (situació general)
    ciutat = df.groupby("setmana")["n_total"].sum().sort_index()
    df["ciutat_lag_1"] = df["setmana"].map(ciutat.shift(1))
    df["ciutat_lag_52"] = df["setmana"].map(ciutat.shift(52))
    tend_ciutat = ciutat.shift(1).rolling(4).mean() / ciutat.shift(1).rolling(52).mean()
    df["ciutat_tendencia"] = df["setmana"].map(tend_ciutat)

    # Calendari (conegut per endavant)
    df["setmana_any"] = df["setmana"].dt.isocalendar().week.astype(int)
    df["mes"] = df["setmana"].dt.month
    df["festiu"] = _festius(df["setmana"])
    return df


NUMERIQUES = ([f"lag_{k}" for k in LAGS] + [f"mitjana_{w}" for w in FINESTRES]
              + ["ewm_1", "ewm_3", "ewm_8", "desv_12", "tendencia_4_52"]
              + [f"{g}_lag_1" for g in GRUPS] + [f"{g}_mitjana_4" for g in GRUPS]
              + ["ciutat_lag_1", "ciutat_lag_52", "ciutat_tendencia", "setmana_any", "mes", "festiu"])
PRIMERA_SETMANA_MODEL = "2016-01-04"   # 2015 només serveix per calcular retards de 52 setmanes
INICI_TEST = "2025-01-01"
CATEGORIQUES = ["community_area"]
TARGET = "n_total"
