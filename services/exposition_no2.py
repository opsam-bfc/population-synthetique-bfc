"""Croisement population synthetique et NO2 annuel Atmo BFC.

La concentration est celle du pixel de 25 m qui contient le domicile.
shortcut: pixel 25 m, pas la facade. Upgrade: concentration a la rue.
shortcut: cube fige au premier calcul. Supprimer le parquet pour
relire le raster.
"""

from __future__ import annotations

import functools
import json

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.transform import rowcol

from config import (
    COMMUNE_EPCI_FILE,
    DEPARTEMENTS,
    DEPARTEMENTS_NOMS,
    EPCI_CONTOURS_FILE,
    IRIS_CONTOURS_FILE,
    MENAGES_FILE,
    NO2_CUBE_FILE,
    NO2_META_FILE,
    NO2_RASTER_FILE,
    PERSONNES_FILE,
)

ANNEE = 2025
SEUIL_UE_2030 = 25.0
SEUILS = (10.0, 15.0, 20.0, 25.0)
COUCHE = "MA_NO2_BFC_MODREGHD_2025"

ORDRE_AGE = (
    "0-14 ans",
    "15-29 ans",
    "30-44 ans",
    "45-59 ans",
    "60-74 ans",
    "75 ans et plus",
)
ORDRE_CSP = (
    "Agriculteurs",
    "Artisans / commercants",
    "Cadres",
    "Prof. intermediaires",
    "Employes",
    "Ouvriers",
    "Chomeurs",
    "Retraites",
    "Etudiants",
    "Moins de 14 ans",
    "Autres inactifs",
)
ORDRE_SEXE = ("Hommes", "Femmes")
BINS_NO2 = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, np.inf)
LABELS_BINS = ("0-5", "5-10", "10-15", "15-20", "20-25", "≥ 25")
SEXE_LABELS = {1: "Hommes", 2: "Femmes"}
_SITUATION_SANS_CSP = {
    "12": "Chomeurs",
    "21": "Retraites",
    "22": "Etudiants",
    "23": "Moins de 14 ans",
}


def appliquer_situation_csp(
    labels: pd.Series, tacts: pd.Series
) -> pd.Series:
    """Remplace l'absence de CSP par la situation d'activite.

    Les codes TACT 12, 21, 22 et 23 deviennent chomeurs, retraites,
    etudiants et moins de 14 ans. Le reste sans CSP est
    « Autres inactifs ». Une CSP d'emploi est conservee.
    """
    codes = (
        tacts.astype("string")
        .str.replace(r"\.0$", "", regex=True)
        .str.strip()
    )
    situations = codes.map(_SITUATION_SANS_CSP).fillna("Autres inactifs")
    sans = labels.isna() | labels.isin(["Non renseigne", "Sans CSP"])
    return labels.mask(sans, situations)
AGES_SENSIBLES = ("0-14 ans", "75 ans et plus")
HORS_EPCI = "HORS"
LIMITE_SENSIBLE = 30


def echantillonner(xs, ys, values, transform) -> np.ndarray:
    """Lit ``values`` aux coordonnees ``xs``, ``ys`` du raster.

    Les points hors grille ou en nodata (valeur < -1e30) renvoient NaN.
    """
    xs = np.asarray(xs, dtype="float64")
    ys = np.asarray(ys, dtype="float64")
    sortie = np.full(xs.shape, np.nan, dtype="float64")
    valides = np.isfinite(xs) & np.isfinite(ys)
    if not valides.any():
        return sortie
    lignes, colonnes = rowcol(transform, xs[valides], ys[valides])
    lignes = np.asarray(lignes)
    colonnes = np.asarray(colonnes)
    hauteur, largeur = values.shape
    dedans = (
        (lignes >= 0)
        & (lignes < hauteur)
        & (colonnes >= 0)
        & (colonnes < largeur)
    )
    lus = np.full(lignes.shape, np.nan, dtype="float64")
    if dedans.any():
        lus[dedans] = values[lignes[dedans], colonnes[dedans]]
    lus[(lus < -1e30) | (lus > 1e30)] = np.nan
    sortie[valides] = lus
    return sortie


def mediane_ponderee(valeurs, poids) -> float:
    """Mediane d'une distribution discrete ponderee."""
    valeurs = np.asarray(valeurs, dtype="float64")
    poids = np.asarray(poids, dtype="float64")
    masque = np.isfinite(valeurs) & (poids > 0)
    if not masque.any():
        return float("nan")
    ordre = np.argsort(valeurs[masque], kind="mergesort")
    tries = valeurs[masque][ordre]
    cumul = np.cumsum(poids[masque][ordre])
    indice = int(np.searchsorted(cumul, cumul[-1] / 2.0, side="left"))
    indice = min(indice, len(tries) - 1)
    return float(tries[indice])


def _dimension(base: pd.DataFrame, colonne: str, ordre: tuple) -> list:
    """Parts regionales, parts exposees et taux, dans l'ordre demande."""
    total = int(base["n"].sum())
    exposes = base.loc[base["expose"]]
    n_exp = int(exposes["n"].sum())
    totaux = base.groupby(colonne, dropna=False)["n"].sum()
    n_exposes = exposes.groupby(colonne, dropna=False)["n"].sum()
    vus = list(ordre)
    for libelle in totaux.index:
        if libelle not in vus and pd.notna(libelle):
            vus.append(libelle)
    lignes = []
    for libelle in vus:
        n_region = int(totaux.get(libelle, 0))
        n_expose = int(n_exposes.get(libelle, 0))
        lignes.append(
            {
                "label": libelle,
                "n_region": n_region,
                "n_expose": n_expose,
                "part_region": _pct(n_region, total),
                "part_expose": _pct(n_expose, n_exp),
                "taux": _pct(n_expose, n_region),
            }
        )
    return lignes


def _pct(numerateur: int, denominateur: int) -> float:
    if denominateur <= 0:
        return 0.0
    return round(100.0 * numerateur / denominateur, 2)


def _histogramme(situes: pd.DataFrame) -> list:
    """Effectif par classe de NO2, dont la part au-dessus du seuil.

    ``n`` est la population localisee de la classe. ``n_expose``
    est le sous-ensemble dont le NO2 depasse le seuil. La somme
    des ``n_expose`` vaut le nombre d'exposes du territoire.
    """
    vides = [
        {"label": libelle, "n": 0, "n_expose": 0}
        for libelle in LABELS_BINS
    ]
    if situes.empty or "no2" not in situes.columns:
        return vides
    travail = situes.copy()
    travail["_classe"] = pd.cut(
        travail["no2"],
        bins=list(BINS_NO2),
        labels=list(LABELS_BINS),
        right=False,
        include_lowest=True,
    )
    if "expose" not in travail.columns:
        travail["expose"] = False
    totaux = travail.groupby("_classe", observed=False)["n"].sum()
    exposes = (
        travail.loc[travail["expose"]]
        .groupby("_classe", observed=False)["n"]
        .sum()
    )
    return [
        {
            "label": libelle,
            "n": int(totaux.get(libelle, 0)),
            "n_expose": int(exposes.get(libelle, 0)),
        }
        for libelle in LABELS_BINS
    ]


def _combinaisons(
    base: pd.DataFrame, effectif_min: int = 300, limite: int = 6
) -> list:
    """Croise age, sexe, CSP et departement.

    Le taux est celui de la combinaison : exposes de la cellule
    sur l'effectif de la cellule. Les cellules trop petites sont
    ecartees.
    """
    if base.empty:
        return []
    colonnes = ["tranche_age", "sexe", "label_csp", "departement"]
    travail = base.dropna(subset=colonnes)
    if travail.empty:
        return []
    totaux = (
        travail.groupby(colonnes, observed=True)["n"]
        .sum()
        .rename("n_region")
        .reset_index()
    )
    exposes = (
        travail.loc[travail["expose"]]
        .groupby(colonnes, observed=True)["n"]
        .sum()
        .rename("n_expose")
        .reset_index()
    )
    fusion = totaux.merge(exposes, on=colonnes, how="left")
    fusion["n_expose"] = fusion["n_expose"].fillna(0).astype(int)
    fusion = fusion.loc[
        (fusion["n_region"] >= effectif_min) & (fusion["n_expose"] > 0)
    ]
    if fusion.empty:
        return []
    fusion["taux"] = (
        100.0 * fusion["n_expose"] / fusion["n_region"]
    ).round(2)
    fusion = fusion.sort_values(
        ["taux", "n_expose"], ascending=False
    ).head(limite)
    lignes = []
    for _, ligne in fusion.iterrows():
        lignes.append(
            {
                "label": " · ".join(
                    [
                        str(ligne["sexe"]),
                        str(ligne["tranche_age"]),
                        str(ligne["label_csp"]),
                        str(ligne["departement"]),
                    ]
                ),
                "n_region": int(ligne["n_region"]),
                "n_expose": int(ligne["n_expose"]),
                "taux": float(ligne["taux"]),
            }
        )
    return lignes


def agregat(df: pd.DataFrame, seuil: float) -> dict:
    """Agrege une population (ou un cube pondere par ``n``).

    Une personne est exposee si son NO2 est strictement superieur
    a ``seuil``. Les NO2 manquants sont hors grille : ils ne
    comptent ni dans la population regionale comparee, ni chez
    les exposes.
    """
    travail = df.copy()
    if "n" not in travail.columns:
        travail["n"] = 1
    travail["label_csp"] = (
        travail["label_csp"]
        .astype("string")
        .replace({"Non renseigne": "Sans CSP"})
    )
    travail["sexe"] = travail["sexe"].map(SEXE_LABELS).fillna("Autre")
    travail["departement"] = (
        travail["departement"]
        .astype("string")
        .map(lambda code: DEPARTEMENTS_NOMS.get(str(code), str(code)))
    )
    situe = travail["no2"].notna()
    base = travail.loc[situe].copy()
    base["expose"] = base["no2"] > seuil
    exposes = base.loc[base["expose"]]
    ordre_dept = tuple(
        DEPARTEMENTS_NOMS[code] for code in DEPARTEMENTS
    )
    return {
        "seuil": float(seuil),
        "n_personnes": int(travail["n"].sum()),
        "n_situee": int(base["n"].sum()),
        "n_exposee": int(exposes["n"].sum()),
        "n_hors_grille": int(travail.loc[~situe, "n"].sum()),
        "no2_median_situee": None
        if base.empty
        else mediane_ponderee(base["no2"], base["n"]),
        "no2_median_exposee": None
        if exposes.empty
        else mediane_ponderee(exposes["no2"], exposes["n"]),
        "age": _dimension(base, "tranche_age", ORDRE_AGE),
        "sexe": _dimension(base, "sexe", ORDRE_SEXE),
        "csp": _dimension(base, "label_csp", ORDRE_CSP),
        "departement": _dimension(base, "departement", ordre_dept),
        "combinaisons": _combinaisons(base),
        "histogramme": _histogramme(base),
    }


def effectif_classes(df: pd.DataFrame, labels: tuple) -> int:
    """Somme des poids ``n`` dont ``tranche_age`` est dans ``labels``."""
    if df.empty or "tranche_age" not in df.columns:
        return 0
    poids = df["n"] if "n" in df.columns else 1
    masque = df["tranche_age"].isin(labels)
    return int(poids[masque].sum()) if hasattr(poids, "sum") else int(masque.sum())


def effectif_expose(df: pd.DataFrame, labels: tuple, seuil: float) -> int:
    """Effectif des classes ``labels`` dont le NO2 depasse ``seuil``."""
    if df.empty or "no2" not in df.columns:
        return 0
    if "n" not in df.columns:
        df = df.copy()
        df["n"] = 1
    masque = (
        df["tranche_age"].isin(labels)
        & df["no2"].notna()
        & (df["no2"] > seuil)
    )
    return int(df.loc[masque, "n"].sum())


def composition_age(df: pd.DataFrame, seuil: float) -> list:
    """Structure d'age de toute la population, hors grille inclus.

    ``part_region`` est la part dans la population totale.
    ``part_expose`` est la part dans la population exposee.
    """
    if "n" not in df.columns:
        df = df.copy()
        df["n"] = 1
    total = int(df["n"].sum())
    exposes = df.loc[df["no2"].notna() & (df["no2"] > seuil)]
    n_expose = int(exposes["n"].sum())
    lignes = []
    for label in ORDRE_AGE:
        n_region = effectif_classes(df, (label,))
        n_exp = effectif_classes(exposes, (label,))
        lignes.append(
            {
                "label": label,
                "n_region": n_region,
                "n_expose": n_exp,
                "part_region": _pct(n_region, total),
                "part_expose": _pct(n_exp, n_expose),
                "taux": _pct(n_exp, n_region),
            }
        )
    return lignes


def classement_sensible(fiches: list, limite: int = LIMITE_SENSIBLE) -> list:
    """EPCI tries par sensibles exposes, du plus grand.

    Un EPCI sans sensible expose, ou sans cet effectif, sort du
    classement. L'effectif total de la classe ne sert pas a trier.
    """
    exposes = [
        fiche for fiche in fiches
        if fiche.get("n_sensible_expose", 0) > 0
    ]
    tries = sorted(
        exposes,
        key=lambda fiche: (
            -fiche["n_sensible_expose"],
            fiche["nom"],
        ),
    )
    return tries[:limite]


def barres_ages_normalisees(age_epci: list, age_region: list) -> dict:
    """Quatre barres 100 % : EPCI, EPCI expose, region, region exposee.

    Chaque barre est la structure d'age de cette population, pas la
    part de la classe dans l'autre population.
    """
    labels = [ligne["label"] for ligne in age_region] or [
        ligne["label"] for ligne in age_epci
    ]

    def parts(lignes: list, clef: str) -> list:
        par_label = {ligne["label"]: ligne[clef] for ligne in lignes}
        return [par_label.get(label, 0.0) for label in labels]

    colonnes = (
        parts(age_epci, "part_region"),
        parts(age_epci, "part_expose"),
        parts(age_region, "part_region"),
        parts(age_region, "part_expose"),
    )
    return {
        "categories": [
            "EPCI",
            "EPCI exposes",
            "Region",
            "Region exposee",
        ],
        "series": [
            {
                "label": label,
                "valeurs": [colonne[indice] for colonne in colonnes],
            }
            for indice, label in enumerate(labels)
        ],
    }


def _fiche_epci(code: str, nom: str, part: pd.DataFrame, seuil: float, region_age: list) -> dict:
    """Indicateurs d'un EPCI et barres d'age comparees a la region."""
    resultat = agregat(part, seuil)
    n_sensible = effectif_classes(part, AGES_SENSIBLES)
    n_sensible_expose = effectif_expose(part, AGES_SENSIBLES, seuil)
    n_personnes = resultat["n_personnes"]
    return {
        "code": str(code),
        "nom": nom,
        "n_personnes": n_personnes,
        "n_situee": resultat["n_situee"],
        "n_exposee": resultat["n_exposee"],
        "n_hors_grille": resultat["n_hors_grille"],
        "part_exposee": _pct(resultat["n_exposee"], n_personnes),
        "n_sensible": n_sensible,
        "n_sensible_expose": n_sensible_expose,
        "part_sensible": _pct(n_sensible_expose, n_sensible),
        "no2_median_exposee": resultat["no2_median_exposee"],
        "age": resultat["age"],
        "sexe": resultat["sexe"],
        "csp": resultat["csp"],
        "departement": resultat["departement"],
        "combinaisons": resultat["combinaisons"],
        "histogramme": resultat["histogramme"],
        "barres_age": barres_ages_normalisees(
            composition_age(part, seuil), region_age
        ),
    }


def fiches_epci(cube: pd.DataFrame, seuil: float, region_age: list) -> list:
    """Une fiche par EPCI. ``HORS`` reste dans la region, pas sur la carte."""
    if "code_epci" not in cube.columns or cube.empty:
        return []
    fiches = []
    groupes = cube.groupby(["code_epci", "nom_epci"], dropna=False)
    for (code, nom), part in groupes:
        if pd.isna(code) or str(code) == HORS_EPCI:
            continue
        fiches.append(
            _fiche_epci(str(code), str(nom), part, seuil, region_age)
        )
    fiches.sort(key=lambda fiche: (-fiche["part_exposee"], fiche["nom"]))
    return fiches


def construire_referentiel_epci() -> pd.DataFrame:
    """Associe chaque commune au polygone EPCI de son point representatif.

    Le parquet est relu par le cube. Relancer si les contours changent.
    """
    import geopandas as gpd

    if not EPCI_CONTOURS_FILE.is_file():
        raise FileNotFoundError(
            f"Contours EPCI absents : {EPCI_CONTOURS_FILE}"
        )
    iris = gpd.read_file(IRIS_CONTOURS_FILE)
    iris["code_commune"] = iris["CODE_IRIS"].astype(str).str[:5]
    communes = iris.dissolve(by="code_commune", as_index=False)
    communes["geometry"] = communes.geometry.representative_point()
    epci = gpd.read_file(EPCI_CONTOURS_FILE)
    if communes.crs is not None and epci.crs != communes.crs:
        epci = epci.to_crs(communes.crs)
    joint = gpd.sjoin(
        communes[["code_commune", "geometry"]],
        epci[["code", "name", "geometry"]],
        how="left",
        predicate="intersects",
    )
    joint = joint.drop_duplicates("code_commune")
    table = pd.DataFrame(
        {
            "code_commune": joint["code_commune"].astype(str),
            "code_epci": joint["code"].fillna(HORS_EPCI).astype(str),
            "nom_epci": joint["name"].fillna("Hors EPCI").astype(str),
        }
    )
    COMMUNE_EPCI_FILE.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(COMMUNE_EPCI_FILE, index=False)
    return table


def _sauver_meta(crs: str, resolution_m: float, valeurs: np.ndarray) -> dict:
    """Ecrit min, max et pas. Evite de relire le TIFF HD au chargement."""
    finis = np.isfinite(valeurs)
    meta = {
        "crs": crs,
        "resolution_m": resolution_m,
        "no2_min_pixel": float(valeurs[finis].min()),
        "no2_max_pixel": float(valeurs[finis].max()),
    }
    NO2_META_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(NO2_META_FILE, "w", encoding="utf-8") as fichier:
        json.dump(meta, fichier)
    meta_raster.cache_clear()
    return meta


@functools.lru_cache(maxsize=1)
def meta_raster() -> dict:
    """Min, max et pas du GeoTIFF NO2."""
    if NO2_META_FILE.is_file():
        with open(NO2_META_FILE, encoding="utf-8") as fichier:
            return json.load(fichier)
    with rasterio.open(NO2_RASTER_FILE) as src:
        valeurs = src.read(1)
        valeurs[np.abs(valeurs) > 1e30] = np.nan
        return _sauver_meta(
            str(src.crs), abs(float(src.res[0])), valeurs
        )


def _no2_menages(menages: pd.DataFrame) -> pd.DataFrame:
    with rasterio.open(NO2_RASTER_FILE) as src:
        valeurs = src.read(1)
        valeurs[np.abs(valeurs) > 1e30] = np.nan
        _sauver_meta(str(src.crs), abs(float(src.res[0])), valeurs)
        xs = menages["domicile_x"].to_numpy(dtype="float64")
        ys = menages["domicile_y"].to_numpy(dtype="float64")
        if src.crs is not None and src.crs.to_epsg() == 2154:
            xx, yy = xs, ys
        else:
            presents = np.isfinite(xs) & np.isfinite(ys)
            xx = np.full(len(xs), np.nan)
            yy = np.full(len(ys), np.nan)
            if presents.any():
                convertisseur = Transformer.from_crs(
                    "EPSG:2154", src.crs, always_xy=True
                )
                xx[presents], yy[presents] = convertisseur.transform(
                    xs[presents], ys[presents]
                )
        no2 = echantillonner(xx, yy, valeurs, src.transform)
    return pd.DataFrame(
        {"menage_id": menages["menage_id"].to_numpy(), "no2": no2}
    )


def construire_cube() -> pd.DataFrame:
    """Ecrit le cube domicile x variables. Un calcul, puis lecture."""
    if not NO2_RASTER_FILE.is_file():
        raise FileNotFoundError(
            f"Raster NO2 absent : {NO2_RASTER_FILE}"
        )
    menages = pd.read_parquet(
        MENAGES_FILE, columns=["menage_id", "domicile_x", "domicile_y"]
    )
    lien = _no2_menages(menages).drop_duplicates("menage_id")
    if not COMMUNE_EPCI_FILE.is_file():
        raise FileNotFoundError(
            f"Referentiel commune-EPCI absent : {COMMUNE_EPCI_FILE}"
        )
    personnes = pd.read_parquet(
        PERSONNES_FILE,
        columns=[
            "menage_id",
            "tranche_age",
            "sexe",
            "label_csp",
            "tact",
            "departement",
            "commune",
        ],
    )
    personnes["label_csp"] = appliquer_situation_csp(
        personnes["label_csp"], personnes["tact"]
    )
    personnes = personnes.drop(columns=["tact"])
    personnes["commune"] = (
        personnes["commune"].astype("string").str.zfill(5)
    )
    referentiel = pd.read_parquet(COMMUNE_EPCI_FILE)
    personnes = personnes.merge(
        referentiel, left_on="commune", right_on="code_commune", how="left"
    )
    personnes["code_epci"] = personnes["code_epci"].fillna(HORS_EPCI)
    personnes["nom_epci"] = personnes["nom_epci"].fillna("Hors EPCI")
    fusion = personnes.merge(lien, on="menage_id", how="left")
    fusion["no2"] = fusion["no2"].round(3)
    cube = (
        fusion.groupby(
            [
                "tranche_age",
                "sexe",
                "label_csp",
                "departement",
                "code_epci",
                "nom_epci",
                "no2",
            ],
            dropna=False,
        )
        .size()
        .reset_index(name="n")
    )
    NO2_CUBE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cube.to_parquet(NO2_CUBE_FILE, index=False)
    return cube


@functools.lru_cache(maxsize=1)
def charger_cube() -> pd.DataFrame:
    """Charge le cube, ou le construit si le parquet n'existe pas."""
    if NO2_CUBE_FILE.is_file():
        return pd.read_parquet(NO2_CUBE_FILE)
    return construire_cube()


def fmt_entier(valeur: int) -> str:
    """Entier avec separateur de milliers style fr-FR."""
    return f"{int(valeur):,}".replace(",", "\u202f")


def fmt_pct(part: float) -> str:
    """Pourcentage affiche avec virgule decimale."""
    if part == 0:
        return "0 %"
    decimales = 2 if part < 1 else 1
    return f"{part:.{decimales}f}".replace(".", ",") + " %"


def alerte_exposition_no2(seuil: float, resultat: dict) -> tuple[str, str]:
    """Texte et couleur Bootstrap (danger, warning, …) de la banniere."""
    if resultat["n_seuil_ue"] == 0:
        message = (
            f"Aucun pixel de la moyenne annuelle {ANNEE} ne depasse "
            f"{resultat['no2_max_pixel']:.1f} µg/m³ "
            f"(grille {resultat['resolution_m']} m). "
            f"Personne n'est expose au seuil UE 2030 de "
            f"{SEUIL_UE_2030:.0f} µg/m³. "
            f"Les graphiques comparent le seuil selectionne "
            f"({float(seuil):.0f} µg/m³) a la population regionale "
            f"localisee. "
            f"{fmt_entier(resultat['n_hors_grille'])} personnes "
            f"sont sur un pixel sans valeur et sont ecartees."
        )
        return message, "warning"
    message = (
        f"{fmt_entier(resultat['n_exposee'])} personnes "
        f"depassent {float(seuil):.0f} µg/m³."
    )
    return message, "danger"


def bundles_exposition_par_seuil() -> tuple[dict[str, dict], dict[str, dict]]:
    """Donnees et alertes pour chaque seuil (iframe Streamlit autonome)."""
    seuils: dict[str, dict] = {}
    alertes: dict[str, dict] = {}
    for valeur in SEUILS:
        clef = str(int(valeur))
        donnees = synthese(float(valeur))
        seuils[clef] = donnees
        message, couleur = alerte_exposition_no2(float(valeur), donnees)
        alertes[clef] = {"message": message, "color": couleur}
    return seuils, alertes


@functools.lru_cache(maxsize=4)
def synthese(seuil: float) -> dict:
    """Synthese pour le dashboard, seuil en µg/m³."""
    if seuil not in SEUILS:
        raise ValueError(f"Seuil non prevu : {seuil}")
    cube = charger_cube()
    meta = meta_raster()
    resultat = agregat(cube, float(seuil))
    resultat["part_exposee"] = _pct(
        resultat["n_exposee"], resultat["n_personnes"]
    )
    resultat["epcis"] = fiches_epci(
        cube, float(seuil), composition_age(cube, float(seuil))
    )
    resultat["classement_sensible"] = classement_sensible(resultat["epcis"])
    resultat["annee"] = ANNEE
    resultat["couche"] = COUCHE
    resultat["seuil_ue_2030"] = SEUIL_UE_2030
    resultat["n_seuil_ue"] = agregat(cube, SEUIL_UE_2030)["n_exposee"]
    resultat["no2_max_pixel"] = round(meta["no2_max_pixel"], 1)
    resultat["resolution_m"] = round(meta["resolution_m"])
    return resultat
