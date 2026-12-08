"""Configuration du dashboard population synthetique BFC."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"

# ── Sources ─────────────────────────────────────────────────────────────────
GPKG_PATH = Path(
    "D:/python_work/population_synthetique_bfc/data/output/population_synthetique_bfc.gpkg"
)
PARQUET_DIR = Path("D:/python_work/population_synthetique_bfc/data/output")
IRIS_STAT_DIR = Path("D:/python_work/eqasim-bfc/data/raw/population_batiments")
BASES_CC_CACHE = Path("D:/python_work/population_synthetique_bfc/data/cache")

# ── Region ──────────────────────────────────────────────────────────────────
DEPARTEMENTS = ["21", "25", "39", "58", "70", "71", "89", "90"]
DEPARTEMENTS_NOMS = {
    "21": "Cote-d'Or",
    "25": "Doubs",
    "39": "Jura",
    "58": "Nievre",
    "70": "Haute-Saone",
    "71": "Saone-et-Loire",
    "89": "Yonne",
    "90": "Territoire de Belfort",
}

CRS_LAMBERT = "EPSG:2154"
CRS_WGS84 = "EPSG:4326"

# ── Fichiers pre-traites ────────────────────────────────────────────────────
IRIS_CONTOURS_FILE = PROCESSED_DIR / "iris_contours.geojson"
IRIS_STATS_FILE = PROCESSED_DIR / "iris_stats.parquet"
COMMUNE_STATS_FILE = PROCESSED_DIR / "commune_stats.parquet"
VALIDATION_FILE = PROCESSED_DIR / "validation_iris.parquet"
PERSONNES_FILE = PROCESSED_DIR / "personnes_enrichi.parquet"
MENAGES_FILE = PROCESSED_DIR / "menages_enrichi.parquet"
RUN_METADATA_FILE = PROCESSED_DIR / "run_metadata.json"
NO2_RASTER_FILE = Path(
    r"U:\6_MODELISATION\6.3_MODELISATION_REGIONALE"
    r"\6.3.6_HAUTE_DEFINITION\2025\TIFF_DATA"
    r"\MA_NO2_BFC_MODREGHD_2025.tiff"
)
NO2_CUBE_FILE = PROCESSED_DIR / "no2_exposition_cube.parquet"
NO2_META_FILE = PROCESSED_DIR / "no2_exposition_meta.json"
EPCI_CONTOURS_FILE = BASE_DIR / "assets" / "epci_bfc.geojson"
COMMUNE_EPCI_FILE = PROCESSED_DIR / "commune_epci.parquet"


def buildings_file(dept: str) -> Path:
    return PROCESSED_DIR / f"buildings_{dept}.parquet"


# ── Carte ───────────────────────────────────────────────────────────────────
MAP_CENTER = [47.0, 5.5]
MAP_ZOOM = 8

_CARTO_BASEMAPS_API_KEY = os.environ.get("CARTO_BASEMAPS_API_KEY", "").strip()
if _CARTO_BASEMAPS_API_KEY:
    MAP_TILES = (
        "https://{s}.basemaps.cartocdn.com/rastertiles/light_all/"
        f"{{z}}/{{x}}/{{y}}{{r}}.png?key={_CARTO_BASEMAPS_API_KEY}"
    )
    MAP_TILE_SUBDOMAINS = "abcd"
    MAP_ATTRIBUTION = (
        '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> '
        '&copy; <a href="https://carto.com/attribution/">CARTO</a>'
    )
else:
    MAP_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    MAP_TILE_SUBDOMAINS = ""
    MAP_ATTRIBUTION = (
        '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>'
    )


def map_tile_layer_props() -> dict:
    """Proprietes dash-leaflet pour le fond de carte (CARTO ou OSM)."""
    props = {"url": MAP_TILES, "attribution": MAP_ATTRIBUTION}
    if MAP_TILE_SUBDOMAINS:
        props["subdomains"] = MAP_TILE_SUBDOMAINS
    return props


# ── Variables cartographiables ──────────────────────────────────────────────
VARIABLES_CARTO = {
    "Population": {
        "nb_personnes": "Population totale",
        "age_moyen": "Age moyen",
        "pct_hommes": "% Hommes",
        "pct_femmes": "% Femmes",
    },
    "Tranches d'age": {
        "pct_0_14": "% 0-14 ans",
        "pct_15_29": "% 15-29 ans",
        "pct_30_44": "% 30-44 ans",
        "pct_45_59": "% 45-59 ans",
        "pct_60_74": "% 60-74 ans",
        "pct_75_plus": "% 75 ans et plus",
    },
    "Activite": {
        "pct_actifs_occupes": "% Actifs occupes",
        "pct_chomeurs": "% Chomeurs",
        "pct_retraites": "% Retraites",
        "pct_etudiants": "% Etudiants",
    },
    "Menages": {
        "nb_menages": "Nombre de menages",
        "taille_moy_menage": "Taille moyenne des menages",
        "revenu_moyen": "Revenu moyen (EUR/mois)",
    },
    "Motorisation": {
        "nb_vehicules": "Nombre de vehicules",
        "pct_sans_voiture": "% Menages sans voiture",
        "pct_une_voiture": "% Menages 1 voiture",
        "pct_deux_plus": "% Menages 2+ voitures",
        "vehicules_par_menage": "Vehicules par menage",
    },
}

CSP_LABELS = {
    "1": "Agriculteurs",
    "2": "Artisans / commercants",
    "3": "Cadres",
    "4": "Prof. intermediaires",
    "5": "Employes",
    "6": "Ouvriers",
    "7": "Retraites",
    "8": "Autres inactifs",
}
