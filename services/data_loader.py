"""Chargement et mise en cache des donnees pre-traitees."""

import json
import functools
from pathlib import Path

import geopandas as gpd
import pandas as pd

from config import (
    COMMUNE_STATS_FILE,
    CRS_WGS84,
    DEPARTEMENTS,
    IRIS_CONTOURS_FILE,
    IRIS_STATS_FILE,
    MENAGES_FILE,
    PERSONNES_FILE,
    RUN_METADATA_FILE,
    VALIDATION_FILE,
    buildings_file,
)


@functools.lru_cache(maxsize=1)
def load_run_metadata() -> dict | None:
    """Charge run_metadata.json (date export Parquet pipeline)."""
    if not RUN_METADATA_FILE.is_file():
        return None
    with open(RUN_METADATA_FILE, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def load_iris_contours() -> dict:
    """Charge les contours IRIS en GeoJSON (dict) pour dash-leaflet."""
    with open(IRIS_CONTOURS_FILE, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def load_iris_contours_gdf() -> gpd.GeoDataFrame:
    """Charge les contours IRIS en GeoDataFrame."""
    return gpd.read_file(IRIS_CONTOURS_FILE)


@functools.lru_cache(maxsize=1)
def load_iris_stats() -> pd.DataFrame:
    """Charge les statistiques IRIS pre-agregees."""
    return pd.read_parquet(IRIS_STATS_FILE)


@functools.lru_cache(maxsize=1)
def load_commune_stats() -> pd.DataFrame:
    """Charge les statistiques par commune pre-agregees."""
    return pd.read_parquet(COMMUNE_STATS_FILE)


@functools.lru_cache(maxsize=1)
def load_validation() -> pd.DataFrame:
    """Charge les donnees de validation (synth vs INSEE)."""
    return pd.read_parquet(VALIDATION_FILE)


@functools.lru_cache(maxsize=1)
def load_personnes() -> pd.DataFrame:
    """Charge les personnes enrichies."""
    return pd.read_parquet(PERSONNES_FILE)


@functools.lru_cache(maxsize=1)
def load_menages() -> pd.DataFrame:
    """Charge les menages enrichis."""
    return pd.read_parquet(MENAGES_FILE)


@functools.lru_cache(maxsize=8)
def load_buildings(dept: str) -> gpd.GeoDataFrame:
    """Charge les batiments d'un departement (GeoParquet)."""
    path = buildings_file(dept)
    if not path.exists():
        return gpd.GeoDataFrame()
    return gpd.read_parquet(path)


def get_buildings_for_iris(iris_codes: list[str]) -> gpd.GeoDataFrame:
    """Charge et filtre les batiments pour une liste de codes IRIS.

    Determine les departements concernes, charge les GeoParquet correspondants,
    filtre par CODE_IRIS et convertit en WGS84 pour affichage Leaflet.
    """
    depts = set(code[:2] for code in iris_codes)
    frames = []
    for dept in depts:
        gdf = load_buildings(dept)
        if gdf.empty:
            continue
        sub = gdf[gdf["CODE_IRIS"].isin(iris_codes)].copy()
        if not sub.empty:
            frames.append(sub)

    if not frames:
        return gpd.GeoDataFrame()

    result = pd.concat(frames, ignore_index=True)
    if result.crs and result.crs != CRS_WGS84:
        result = result.to_crs(CRS_WGS84)
    return result


def get_iris_list() -> list[dict]:
    """Retourne la liste des IRIS avec leur code et commune."""
    stats = load_iris_stats()
    return (
        stats[["CODE_IRIS", "commune", "departement"]]
        .dropna(subset=["commune"])
        .to_dict("records")
    )
