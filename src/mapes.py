"""Mapes coroplètics de les 77 community areas amb matplotlib (sense geopandas)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon

GEOJSON = Path(__file__).resolve().parents[1] / "data" / "raw" / "community_areas.geojson"
_CACHE = None


def _poligons():
    global _CACHE
    if _CACHE is None:
        gj = json.loads(GEOJSON.read_text(encoding="utf-8"))
        _CACHE = [(int(f["properties"]["area_numbe"]), np.array(poli[0]))
                  for f in gj["features"] for poli in f["geometry"]["coordinates"]]
    return _CACHE


def mapa(ax, valors, titol="", cmap="Reds", etiqueta="", vmin=None, vmax=None,
         centre=None, etiquetes=None):
    """Pinta `valors` (Series indexada per número d'àrea) sobre el mapa de Chicago.
    `etiquetes`: dict {àrea: text} per escriure alguns noms al mapa."""
    pols = _poligons()
    patches = [Polygon(c, closed=True) for _, c in pols]
    vals = np.array([valors.get(a, np.nan) for a, _ in pols], dtype=float)
    pc = PatchCollection(patches, cmap=cmap, edgecolor="white", linewidth=0.4)
    pc.set_array(vals)
    if centre is not None:
        lim = np.nanmax(np.abs(vals - centre))
        pc.set_clim(centre - lim, centre + lim)
    elif vmin is not None or vmax is not None:
        pc.set_clim(vmin, vmax)
    ax.add_collection(pc)
    ax.autoscale_view()
    ax.set_aspect(1 / np.cos(np.deg2rad(41.84)))  # proporció correcta a la latitud de Chicago
    ax.axis("off")
    plt.colorbar(pc, ax=ax, shrink=0.75, label=etiqueta)
    ax.set_title(titol)
    if etiquetes:
        cent = {}
        for a, c in pols:
            if a in etiquetes and a not in cent:
                cent[a] = c.mean(axis=0)
        for a, txt in etiquetes.items():
            if a in cent:
                ax.annotate(txt, cent[a], fontsize=7, ha="center", va="center",
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.75, lw=0))
    return pc
