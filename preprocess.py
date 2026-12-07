"""Pre-traitement des donnees pour le dashboard population synthetique BFC.

Genere les fichiers optimises a partir du GPKG source et des references INSEE
pour un chargement rapide dans le dashboard Dash.

Usage:
    python preprocess.py
"""

import logging
import sys
import zipfile
from pathlib import Path

import geopandas as gpd

from services.run_metadata import build_metadata_dict, write_run_metadata
import numpy as np
import pandas as pd

from config import (
    BASES_CC_CACHE,
    COMMUNE_STATS_FILE,
    CRS_WGS84,
    DEPARTEMENTS,
    GPKG_PATH,
    IRIS_CONTOURS_FILE,
    IRIS_STAT_DIR,
    IRIS_STATS_FILE,
    MENAGES_FILE,
    PARQUET_DIR,
    PERSONNES_FILE,
    PROCESSED_DIR,
    RUN_METADATA_FILE,
    VALIDATION_FILE,
    CSP_LABELS,
    buildings_file,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)

SUM_COLS = [
    "nb_personnes",
    "nb_menages",
    "pop_0_14",
    "pop_15_29",
    "pop_30_44",
    "pop_45_59",
    "pop_60_74",
    "pop_75_plus",
    "nb_hommes",
    "nb_femmes",
    "nb_actifs_occupes",
    "nb_chomeurs",
    "nb_retraites",
    "nb_etudiants",
    "nb_autres_inactifs",
    "csp_1",
    "csp_2",
    "csp_3",
    "csp_4",
    "csp_5",
    "csp_6",
    "csp_7",
    "csp_8",
    "nb_menages_1pers",
    "nb_menages_2pers",
    "nb_menages_3pers",
    "nb_menages_4pers",
    "nb_menages_5plus",
    "nb_vehicules",
    "nb_sans_voiture",
    "nb_une_voiture",
    "nb_deux_plus_voiture",
]


# ── 1. Contours IRIS ────────────────────────────────────────────────────────


def build_iris_contours() -> gpd.GeoDataFrame:
    """Charge les shapefiles IrisStat par departement, fusionne, simplifie."""
    log.info("Construction des contours IRIS...")
    frames = []
    for dept in DEPARTEMENTS:
        shp_dir = IRIS_STAT_DIR / f"PopulationMajic_{dept.zfill(3)}"
        shp_files = list(shp_dir.glob("IrisStat_*.shp"))
        if not shp_files:
            log.warning("Aucun shapefile IRIS pour le dept %s", dept)
            continue
        gdf = gpd.read_file(shp_files[0])
        gdf = gdf[["CODE_IRIS", "INSEE_COM", "geometry"]].copy()
        gdf["departement"] = dept
        frames.append(gdf)
        log.info("  Dept %s : %d IRIS", dept, len(gdf))

    iris = pd.concat(frames, ignore_index=True)
    iris = iris.to_crs(CRS_WGS84)
    iris.geometry = iris.geometry.simplify(
        tolerance=0.0001, preserve_topology=True
    )
    iris.to_file(IRIS_CONTOURS_FILE, driver="GeoJSON")
    log.info(
        "Contours IRIS exportes : %d IRIS -> %s", len(iris), IRIS_CONTOURS_FILE
    )
    return iris


# ── 2. Stats IRIS ───────────────────────────────────────────────────────────


def _add_derived_pct(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les colonnes de pourcentages derives."""
    pop = df["nb_personnes"].replace(0, np.nan)
    men = df["nb_menages"].replace(0, np.nan)

    df["pct_hommes"] = (df["nb_hommes"] / pop * 100).round(1)
    df["pct_femmes"] = (df["nb_femmes"] / pop * 100).round(1)
    for tranche in ["0_14", "15_29", "30_44", "45_59", "60_74"]:
        df[f"pct_{tranche}"] = (df[f"pop_{tranche}"] / pop * 100).round(1)
    df["pct_75_plus"] = (df["pop_75_plus"] / pop * 100).round(1)

    actifs_base = (
        df[
            [
                "nb_actifs_occupes",
                "nb_chomeurs",
                "nb_retraites",
                "nb_etudiants",
                "nb_autres_inactifs",
            ]
        ]
        .sum(axis=1)
        .replace(0, np.nan)
    )
    df["pct_actifs_occupes"] = (
        df["nb_actifs_occupes"] / actifs_base * 100
    ).round(1)
    df["pct_chomeurs"] = (df["nb_chomeurs"] / actifs_base * 100).round(1)
    df["pct_retraites"] = (df["nb_retraites"] / actifs_base * 100).round(1)
    df["pct_etudiants"] = (df["nb_etudiants"] / actifs_base * 100).round(1)

    df["pct_sans_voiture"] = (df["nb_sans_voiture"] / men * 100).round(1)
    df["pct_une_voiture"] = (df["nb_une_voiture"] / men * 100).round(1)
    df["pct_deux_plus"] = (df["nb_deux_plus_voiture"] / men * 100).round(1)

    df["taille_moy_menage"] = (df["nb_personnes"] / men).round(2)
    df["vehicules_par_menage"] = (df["nb_vehicules"] / men).round(2)
    return df


def _menages_ordinaires(menages: pd.DataFrame) -> pd.DataFrame:
    """Retire les personnes hors menage des comptes de menages.

    Ces unites portent la population collective (P22_POP - P22_PMEN).
    Elles restent dans le parquet personnes. Elles ne sont pas des
    menages INSEE et n'ont pas de voiture.
    """
    if "hors_menage" not in menages.columns:
        return menages
    marque = pd.to_numeric(
        menages["hors_menage"], errors="coerce"
    ).fillna(0)
    return menages.loc[marque.eq(0)].copy()


def build_iris_stats() -> pd.DataFrame:
    """Agrege les statistiques par IRIS a partir des parquets personnes/menages.

    Utilise directement les fichiers personnes et menages (qui ont l'IRIS
    correct par individu) au lieu du GPKG batiments (ou l'IRIS est celui du
    batiment BD-TOPO, pas du menage). Cela garantit que les menages issus
    du fallback commune (IRIS 0000) sont comptabilises sous le bon IRIS.
    """
    log.info("Agregation des statistiques par IRIS (depuis parquets)...")

    import glob as glib
    pers_files = sorted(glib.glob(str(PARQUET_DIR / "personnes_*.parquet")))
    men_files = sorted(glib.glob(str(PARQUET_DIR / "menages_*.parquet")))
    pp = pd.read_parquet(pers_files[-1])
    hh = pd.read_parquet(men_files[-1])
    hh = _menages_ordinaires(hh)
    log.info("  %d personnes, %d menages charges", len(pp), len(hh))

    iris_col = "iris" if "iris" in pp.columns else "IRIS"

    # --- Demographie par IRIS ---
    pp["pop_0_14"] = (pp["age"] < 15).astype(int)
    pp["pop_15_29"] = ((pp["age"] >= 15) & (pp["age"] < 30)).astype(int)
    pp["pop_30_44"] = ((pp["age"] >= 30) & (pp["age"] < 45)).astype(int)
    pp["pop_45_59"] = ((pp["age"] >= 45) & (pp["age"] < 60)).astype(int)
    pp["pop_60_74"] = ((pp["age"] >= 60) & (pp["age"] < 75)).astype(int)
    pp["pop_75_plus"] = (pp["age"] >= 75).astype(int)
    pp["est_homme"] = (pp["sexe"] == 1).astype(int)
    pp["est_femme"] = (pp["sexe"] == 2).astype(int)

    statut = pp.get("statut_emploi", pd.Series(dtype=str))
    pp["est_actif_occupe"] = (statut == "actif_occupe").astype(int)
    pp["est_chomeur"] = (statut == "chomeur").astype(int)
    pp["est_retraite"] = (statut == "retraite").astype(int)
    pp["est_etudiant"] = (statut == "etudiant").astype(int)
    pp["est_autre_inactif"] = (statut == "autre_inactif").astype(int)
    p1564 = (pp["age"] >= 15) & (pp["age"] <= 64)
    pp["inact_1564"] = (
        p1564
        & (
            pp["est_retraite"].astype(bool)
            | pp["est_etudiant"].astype(bool)
            | pp["est_autre_inactif"].astype(bool)
        )
    ).astype(int)
    pp["actif_occupe_1564"] = (p1564 & pp["est_actif_occupe"].astype(bool)).astype(
        int
    )
    pp["chomeur_1564"] = (p1564 & pp["est_chomeur"].astype(bool)).astype(int)
    pp["actif_1564"] = pp["actif_occupe_1564"] + pp["chomeur_1564"]

    csp_num = pd.to_numeric(pp.get("csp"), errors="coerce").fillna(0)
    for i in range(1, 9):
        pp[f"csp_{i}"] = (csp_num == i).astype(int)

    demo = pp.groupby(iris_col).agg(
        nb_personnes=("age", "count"),
        age_moyen=("age", "mean"),
        pop_0_14=("pop_0_14", "sum"),
        pop_15_29=("pop_15_29", "sum"),
        pop_30_44=("pop_30_44", "sum"),
        pop_45_59=("pop_45_59", "sum"),
        pop_60_74=("pop_60_74", "sum"),
        pop_75_plus=("pop_75_plus", "sum"),
        nb_hommes=("est_homme", "sum"),
        nb_femmes=("est_femme", "sum"),
        nb_actifs_occupes=("est_actif_occupe", "sum"),
        nb_chomeurs=("est_chomeur", "sum"),
        nb_retraites=("est_retraite", "sum"),
        nb_etudiants=("est_etudiant", "sum"),
        nb_autres_inactifs=("est_autre_inactif", "sum"),
        nb_actifs_1564=("actif_1564", "sum"),
        nb_actifs_occupes_1564=("actif_occupe_1564", "sum"),
        nb_chomeurs_1564=("chomeur_1564", "sum"),
        nb_inactifs_1564=("inact_1564", "sum"),
        csp_1=("csp_1", "sum"),
        csp_2=("csp_2", "sum"),
        csp_3=("csp_3", "sum"),
        csp_4=("csp_4", "sum"),
        csp_5=("csp_5", "sum"),
        csp_6=("csp_6", "sum"),
        csp_7=("csp_7", "sum"),
        csp_8=("csp_8", "sum"),
    ).reset_index()

    # --- Menages par IRIS ---
    hh_iris = hh.copy()
    hh_iris["taille_int"] = pd.to_numeric(hh_iris["taille"], errors="coerce").fillna(1).astype(int)
    hh_iris["nb_voit"] = pd.to_numeric(hh_iris["nb_voitures"], errors="coerce").fillna(0).astype(int)

    men_agg = hh_iris.groupby(iris_col).agg(
        nb_menages=("menage_id", "count"),
        nb_menages_1pers=("taille_int", lambda x: (x == 1).sum()),
        nb_menages_2pers=("taille_int", lambda x: (x == 2).sum()),
        nb_menages_3pers=("taille_int", lambda x: (x == 3).sum()),
        nb_menages_4pers=("taille_int", lambda x: (x == 4).sum()),
        nb_menages_5plus=("taille_int", lambda x: (x >= 5).sum()),
        nb_vehicules=("nb_voit", "sum"),
        nb_sans_voiture=("nb_voit", lambda x: (x == 0).sum()),
        nb_une_voiture=("nb_voit", lambda x: (x == 1).sum()),
        nb_deux_plus_voiture=("nb_voit", lambda x: (x >= 2).sum()),
    ).reset_index()

    if "revenu_mensuel" in hh_iris.columns:
        rev = hh_iris.groupby(iris_col).agg(
            revenu_moyen=("revenu_mensuel", "mean"),
        ).reset_index()
        rev["revenu_moyen"] = rev["revenu_moyen"].round(0)
        men_agg = men_agg.merge(rev, on=iris_col, how="left")

    commune_map = hh_iris.groupby(iris_col)["commune"].first().reset_index()

    stats = demo.merge(men_agg, on=iris_col, how="outer")
    stats = stats.merge(commune_map, on=iris_col, how="left")
    stats.rename(columns={iris_col: "CODE_IRIS"}, inplace=True)

    stats["age_moyen"] = stats["age_moyen"].round(1)

    # Remplir les NaN pour les colonnes entières
    int_fill = [c for c in SUM_COLS if c in stats.columns]
    stats[int_fill] = stats[int_fill].fillna(0).astype(int)

    # Charger NB_LOGEMENTS depuis le GPKG (agrégé par CODE_IRIS du bâtiment)
    log.info("Chargement NB_LOGEMENTS depuis le GPKG...")
    gdf = gpd.read_file(GPKG_PATH, layer="batiments", columns=["CODE_IRIS", "NB_LOGEMENTS"])
    df_bld = pd.DataFrame(gdf.drop(columns="geometry"))
    del gdf
    df_bld["NB_LOGEMENTS"] = pd.to_numeric(df_bld["NB_LOGEMENTS"], errors="coerce").fillna(0)
    log_agg = df_bld.groupby("CODE_IRIS").agg(NB_LOGEMENTS=("NB_LOGEMENTS", "sum")).reset_index()
    stats = stats.merge(log_agg, on="CODE_IRIS", how="left")
    stats["NB_LOGEMENTS"] = stats["NB_LOGEMENTS"].fillna(0).astype(int)

    stats = _add_derived_pct(stats)
    stats["departement"] = stats["CODE_IRIS"].str[:2]

    # Les IRIS avec nb_personnes=0 ne sont pas utiles
    stats = stats[stats["nb_personnes"] > 0].copy()

    stats.to_parquet(IRIS_STATS_FILE, index=False)
    log.info(
        "Stats IRIS exportees : %d IRIS -> %s", len(stats), IRIS_STATS_FILE
    )
    return stats


# ── 3. Stats communes ──────────────────────────────────────────────────────


def build_commune_stats(iris_stats: pd.DataFrame) -> pd.DataFrame:
    """Agrege les statistiques par commune a partir des stats IRIS."""
    log.info("Agregation des statistiques par commune...")

    df = iris_stats.copy()
    df["code_commune"] = df["CODE_IRIS"].str[:5]

    sum_avail = [c for c in SUM_COLS if c in df.columns]
    extra_sum = [c for c in ["NB_LOGEMENTS"] if c in df.columns]
    agg_dict = {c: "sum" for c in sum_avail + extra_sum}

    comm = df.groupby("code_commune").agg(agg_dict).reset_index()

    df["age_x_pop_c"] = df["age_moyen"].fillna(0) * df["nb_personnes"]
    df["rev_x_men_c"] = df["revenu_moyen"].fillna(0) * df["nb_menages"]

    wavg = (
        df.groupby("code_commune")
        .agg(
            age_sum=("age_x_pop_c", "sum"),
            pop_sum=("nb_personnes", "sum"),
            rev_sum=("rev_x_men_c", "sum"),
            men_sum=("nb_menages", "sum"),
        )
        .reset_index()
    )
    wavg["age_moyen"] = np.where(
        wavg["pop_sum"] > 0, wavg["age_sum"] / wavg["pop_sum"], np.nan
    )
    wavg["revenu_moyen"] = np.where(
        wavg["men_sum"] > 0, wavg["rev_sum"] / wavg["men_sum"], np.nan
    )
    comm = comm.merge(
        wavg[["code_commune", "age_moyen", "revenu_moyen"]],
        on="code_commune",
        how="left",
    )

    comm = _add_derived_pct(comm)
    comm["departement"] = comm["code_commune"].str[:2]

    comm.to_parquet(COMMUNE_STATS_FILE, index=False)
    log.info(
        "Stats communes exportees : %d communes -> %s",
        len(comm),
        COMMUNE_STATS_FILE,
    )
    return comm


# ── 4. Validation ──────────────────────────────────────────────────────────


EQASIM_RAW = Path("D:/python_work/eqasim-bfc/data/raw")


def _load_base_cc(zip_name: str, cols: list[str]) -> pd.DataFrame:
    """Charge un fichier Bases CC INSEE depuis le cache ou eqasim-bfc."""
    zip_path = BASES_CC_CACHE / zip_name
    if not zip_path.exists():
        zip_path = EQASIM_RAW / zip_name
    if not zip_path.exists():
        log.warning("Fichier non trouve : %s", zip_name)
        return pd.DataFrame()

    with zipfile.ZipFile(zip_path) as zf:
        csv_files = [
            f
            for f in zf.namelist()
            if f.lower().endswith(".csv") and not f.startswith("__")
        ]
        if not csv_files:
            return pd.DataFrame()
        csv_name = sorted(csv_files, key=len)[0]
        with zf.open(csv_name) as f:
            df = pd.read_csv(f, sep=";", dtype=str, low_memory=False)

    iris_col = [c for c in df.columns if c.upper() == "IRIS"]
    if iris_col:
        df.rename(columns={iris_col[0]: "IRIS"}, inplace=True)

    available = [c for c in cols if c in df.columns]
    df = df[["IRIS"] + available].copy()
    for c in available:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def build_validation(iris_stats: pd.DataFrame) -> pd.DataFrame:
    """Fusionne stats synthetiques et references INSEE par IRIS."""
    log.info("Construction des donnees de validation...")

    struct = _load_base_cc(
        "base-ic-structure-2022_csv.zip",
        [
            "P22_POP",
            "P22_POPH",
            "P22_POPF",
            "P22_POP0014",
            "P22_POP1529",
            "P22_POP3044",
            "P22_POP4559",
            "P22_POP6074",
            "P22_POP75P",
        ],
    )
    emploi = _load_base_cc(
        "base-ic-emploi-2022_csv.zip",
        ["P22_ACT1564", "P22_ACTOCC1564", "P22_CHOM1564", "P22_INACT1564"],
    )
    logement = _load_base_cc(
        "base-ic-logement-2022_csv.zip",
        ["P22_MEN", "P22_RP_VOIT1P", "P22_RP_VOIT1", "P22_RP_VOIT2P"],
    )

    if struct.empty:
        log.warning("Aucune donnee de reference INSEE chargee")
        return pd.DataFrame()

    ref = struct
    if not emploi.empty:
        ref = ref.merge(emploi, on="IRIS", how="left")
    if not logement.empty:
        ref = ref.merge(logement, on="IRIS", how="left")

    if "P22_MEN" in ref.columns and "P22_RP_VOIT1P" in ref.columns:
        ref["P22_RP_VOIT0"] = (ref["P22_MEN"] - ref["P22_RP_VOIT1P"]).clip(
            lower=0
        )

    bfc_iris = set(iris_stats["CODE_IRIS"].values)
    ref = ref[ref["IRIS"].isin(bfc_iris)].copy()

    synth_cols = {
        "nb_personnes": "synth_population",
        "nb_hommes": "synth_hommes",
        "nb_femmes": "synth_femmes",
        "pop_0_14": "synth_pop_0_14",
        "pop_15_29": "synth_pop_15_29",
        "pop_30_44": "synth_pop_30_44",
        "pop_45_59": "synth_pop_45_59",
        "pop_60_74": "synth_pop_60_74",
        "pop_75_plus": "synth_pop_75_plus",
        "nb_menages": "synth_menages",
        "nb_actifs_occupes": "synth_actifs_occupes",
        "nb_actifs_occupes_1564": "synth_actifs_occupes_1564",
        "nb_chomeurs": "synth_chomeurs",
        "nb_chomeurs_1564": "synth_chomeurs_1564",
        "nb_actifs_1564": "synth_actifs_1564",
        "nb_inactifs_1564": "synth_inactifs_1564",
        "nb_sans_voiture": "synth_sans_voiture",
        "nb_une_voiture": "synth_une_voiture",
        "nb_deux_plus_voiture": "synth_deux_plus_voitures",
    }

    synth = iris_stats[
        ["CODE_IRIS", "departement"] + list(synth_cols.keys())
    ].copy()
    synth.rename(columns=synth_cols, inplace=True)
    synth.rename(columns={"CODE_IRIS": "IRIS"}, inplace=True)

    val = ref.merge(synth, on="IRIS", how="inner")

    pairs = [
        ("synth_population", "P22_POP", "ecart_population"),
        ("synth_hommes", "P22_POPH", "ecart_hommes"),
        ("synth_femmes", "P22_POPF", "ecart_femmes"),
        ("synth_pop_0_14", "P22_POP0014", "ecart_pop_0_14"),
        ("synth_pop_15_29", "P22_POP1529", "ecart_pop_15_29"),
        ("synth_pop_30_44", "P22_POP3044", "ecart_pop_30_44"),
        ("synth_pop_45_59", "P22_POP4559", "ecart_pop_45_59"),
        ("synth_pop_60_74", "P22_POP6074", "ecart_pop_60_74"),
        ("synth_pop_75_plus", "P22_POP75P", "ecart_pop_75_plus"),
        ("synth_menages", "P22_MEN", "ecart_menages"),
        (
            "synth_actifs_occupes_1564",
            "P22_ACTOCC1564",
            "ecart_actifs_occupes",
        ),
        ("synth_chomeurs_1564", "P22_CHOM1564", "ecart_chomeurs"),
        ("synth_actifs_1564", "P22_ACT1564", "ecart_actifs_1564"),
        ("synth_inactifs_1564", "P22_INACT1564", "ecart_inactifs_1564"),
        ("synth_sans_voiture", "P22_RP_VOIT0", "ecart_sans_voiture"),
        ("synth_une_voiture", "P22_RP_VOIT1", "ecart_une_voiture"),
        (
            "synth_deux_plus_voitures",
            "P22_RP_VOIT2P",
            "ecart_deux_plus_voitures",
        ),
    ]

    for synth_col, ref_col, ecart_col in pairs:
        if synth_col in val.columns and ref_col in val.columns:
            val[ecart_col] = val[synth_col] - val[ref_col]
            ref_val = val[ref_col].replace(0, np.nan)
            val[f"{ecart_col}_pct"] = (val[ecart_col] / ref_val * 100).round(2)

    val.to_parquet(VALIDATION_FILE, index=False)
    log.info(
        "Validation exportee : %d IRIS -> %s", len(val), VALIDATION_FILE
    )
    return val


# ── 5. Batiments par departement ────────────────────────────────────────────


def build_buildings_by_dept():
    """Exporte les batiments par departement en GeoParquet."""
    log.info("Export des batiments par departement...")
    log.info("Chargement du GPKG complet (peut prendre ~30s)...")

    gdf = gpd.read_file(GPKG_PATH, layer="batiments")
    log.info("  %d batiments charges", len(gdf))

    if "dept" not in gdf.columns:
        gdf["dept"] = gdf["CODE_IRIS"].astype(str).str[:2]
    gdf["dept"] = gdf["dept"].fillna(gdf["CODE_IRIS"].astype(str).str[:2])

    for dept in DEPARTEMENTS:
        dept_gdf = gdf[gdf["dept"] == dept].copy()
        dept_gdf = dept_gdf.sort_values("CODE_IRIS")
        out_path = buildings_file(dept)
        dept_gdf.to_parquet(out_path, index=False)
        log.info("  Dept %s : %d batiments -> %s", dept, len(dept_gdf), out_path)

    log.info("Export batiments termine.")


# ── 6. Parquets enrichis ───────────────────────────────────────────────────


def build_enriched_parquets():
    """Enrichit les parquets source avec des colonnes derivees."""
    log.info("Enrichissement des parquets...")

    pers_files = sorted(PARQUET_DIR.glob("personnes_*.parquet"))
    men_files = sorted(PARQUET_DIR.glob("menages_*.parquet"))
    if not pers_files or not men_files:
        log.warning("Parquets source introuvables dans %s", PARQUET_DIR)
        return

    pers_path = pers_files[-1]
    men_path = men_files[-1]

    df_p = pd.read_parquet(pers_path)
    age = pd.to_numeric(df_p["age"], errors="coerce").fillna(0).astype(int)
    df_p["tranche_age"] = pd.cut(
        age,
        bins=[0, 15, 30, 45, 60, 75, 200],
        labels=[
            "0-14 ans",
            "15-29 ans",
            "30-44 ans",
            "45-59 ans",
            "60-74 ans",
            "75 ans et plus",
        ],
        right=False,
    )
    df_p["label_csp"] = (
        df_p["csp"].astype(str).map(CSP_LABELS).fillna("Non renseigne")
    )
    df_p.to_parquet(PERSONNES_FILE, index=False)
    log.info("Personnes enrichies : %d -> %s", len(df_p), PERSONNES_FILE)

    df_m = _menages_ordinaires(pd.read_parquet(men_path))
    nb_v = (
        pd.to_numeric(df_m["nb_voitures"], errors="coerce").fillna(0).astype(int)
    )
    df_m["categorie_motorisation"] = pd.cut(
        nb_v,
        bins=[-1, 0, 1, 999],
        labels=["0 voiture", "1 voiture", "2+ voitures"],
    )
    taille = (
        pd.to_numeric(df_m["taille"], errors="coerce").fillna(1).astype(int)
    )
    df_m["categorie_taille"] = pd.cut(
        taille,
        bins=[0, 1, 2, 3, 4, 999],
        labels=[
            "1 personne",
            "2 personnes",
            "3 personnes",
            "4 personnes",
            "5+ personnes",
        ],
    )
    df_m.to_parquet(MENAGES_FILE, index=False)
    log.info("Menages enrichis : %d -> %s", len(df_m), MENAGES_FILE)

    meta = build_metadata_dict(pers_path, men_path, len(df_p), len(df_m))
    write_run_metadata(RUN_METADATA_FILE, meta)
    log.info(
        "Metadonnees export : %s -> %s",
        meta.get("export_timestamp"),
        RUN_METADATA_FILE,
    )


# ── Main ────────────────────────────────────────────────────────────────────


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    log.info("=" * 60)
    log.info("Pre-traitement des donnees pour le dashboard")
    log.info("=" * 60)

    build_iris_contours()
    iris_stats = build_iris_stats()
    build_commune_stats(iris_stats)
    build_validation(iris_stats)
    build_buildings_by_dept()
    build_enriched_parquets()

    log.info("=" * 60)
    log.info("Pre-traitement termine avec succes !")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
