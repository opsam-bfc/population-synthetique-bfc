"""Utilitaires geographiques pour le dashboard."""

import json

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import shape, box


def geojson_with_values(
    contours_gdf: gpd.GeoDataFrame,
    stats: pd.DataFrame,
    variable: str,
    join_col: str = "CODE_IRIS",
) -> dict:
    """Fusionne les contours avec les stats et produit un GeoJSON avec la variable."""
    merged = contours_gdf.merge(
        stats[[join_col, variable]].rename(columns={variable: "value"}),
        on=join_col,
        how="left",
    )
    merged["value"] = merged["value"].fillna(0)
    return json.loads(merged.to_json())


def compute_quantile_breaks(values: pd.Series, n_classes: int = 6) -> list:
    """Calcule des bornes par quantiles pour une serie."""
    clean = values.dropna()
    if clean.empty:
        return [0, 1]
    quantiles = np.linspace(0, 1, n_classes + 1)
    breaks = np.quantile(clean, quantiles).tolist()
    breaks = sorted(set(round(b, 2) for b in breaks))
    if len(breaks) < 2:
        breaks = [clean.min(), clean.max()]
    return breaks


def buildings_to_geojson(gdf: gpd.GeoDataFrame, max_features: int = 2000) -> dict:
    """Convertit un GeoDataFrame de batiments en GeoJSON simplifie."""
    if len(gdf) > max_features:
        gdf = gdf.nlargest(max_features, "nb_personnes")

    keep_cols = [
        "ID",
        "CODE_IRIS",
        "commune",
        "NB_LOGEMENTS",
        "nb_personnes",
        "nb_menages",
        "nb_vehicules",
        "age_moyen",
        "revenu_moyen",
        "geometry",
    ]
    available = [c for c in keep_cols if c in gdf.columns]
    subset = gdf[available].copy()

    for col in subset.select_dtypes(include="number").columns:
        subset[col] = subset[col].fillna(0)

    return json.loads(subset.to_json())


def filter_iris_by_bounds(
    contours_gdf: gpd.GeoDataFrame, bounds: dict
) -> list[str]:
    """Retourne les codes IRIS dont le centroide est dans les bounds."""
    if not bounds:
        return contours_gdf["CODE_IRIS"].tolist()

    bbox = box(
        bounds.get("_southWest", {}).get("lng", -180),
        bounds.get("_southWest", {}).get("lat", -90),
        bounds.get("_northEast", {}).get("lng", 180),
        bounds.get("_northEast", {}).get("lat", 90),
    )
    centroids = contours_gdf.geometry.centroid
    mask = centroids.within(bbox)
    return contours_gdf.loc[mask, "CODE_IRIS"].tolist()
