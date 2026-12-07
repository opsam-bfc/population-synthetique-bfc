"""Calculs statistiques pour les graphiques du dashboard."""

import numpy as np
import pandas as pd


def pyramide_ages(personnes: pd.DataFrame) -> dict:
    """Calcule la pyramide des ages H/F par tranche.

    Retourne un dict avec 'tranches', 'hommes' (negatif), 'femmes'.
    """
    tranches_order = [
        "0-14 ans",
        "15-29 ans",
        "30-44 ans",
        "45-59 ans",
        "60-74 ans",
        "75 ans et plus",
    ]
    if "tranche_age" not in personnes.columns:
        age = pd.to_numeric(personnes["age"], errors="coerce").fillna(0)
        personnes = personnes.copy()
        personnes["tranche_age"] = pd.cut(
            age,
            bins=[0, 15, 30, 45, 60, 75, 200],
            labels=tranches_order,
            right=False,
        )

    sexe_col = "sexe"
    if sexe_col not in personnes.columns:
        return {"tranches": tranches_order, "hommes": [0] * 6, "femmes": [0] * 6}

    hommes = (
        personnes[personnes[sexe_col] == 1]
        .groupby("tranche_age", observed=False)
        .size()
        .reindex(tranches_order, fill_value=0)
    )
    femmes = (
        personnes[personnes[sexe_col] == 2]
        .groupby("tranche_age", observed=False)
        .size()
        .reindex(tranches_order, fill_value=0)
    )

    return {
        "tranches": tranches_order,
        "hommes": (-hommes).tolist(),
        "femmes": femmes.tolist(),
    }


def distribution_csp(personnes: pd.DataFrame) -> dict:
    """Calcule la distribution par CSP.

    Retourne un dict avec 'categories' et 'effectifs'.
    """
    from config import CSP_LABELS

    if "label_csp" in personnes.columns:
        col = "label_csp"
    else:
        personnes = personnes.copy()
        personnes["label_csp"] = (
            personnes["csp"].astype(str).map(CSP_LABELS).fillna("Non renseigne")
        )
        col = "label_csp"

    counts = personnes[col].value_counts()
    counts = counts[counts.index != "Non renseigne"]
    return {
        "categories": counts.index.tolist(),
        "effectifs": counts.values.tolist(),
    }


def distribution_motorisation(menages: pd.DataFrame) -> dict:
    """Calcule la distribution de motorisation des menages."""
    nb_v = pd.to_numeric(menages["nb_voitures"], errors="coerce").fillna(0)
    cats = pd.cut(
        nb_v,
        bins=[-1, 0, 1, 999],
        labels=["0 voiture", "1 voiture", "2+ voitures"],
    )
    counts = cats.value_counts().reindex(
        ["0 voiture", "1 voiture", "2+ voitures"], fill_value=0
    )
    return {
        "categories": counts.index.tolist(),
        "effectifs": counts.values.tolist(),
    }


def distribution_taille_menages(menages: pd.DataFrame) -> dict:
    """Calcule la distribution par taille de menage."""
    taille = pd.to_numeric(menages["taille"], errors="coerce").fillna(1)
    cats = pd.cut(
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
    counts = cats.value_counts().reindex(
        [
            "1 personne",
            "2 personnes",
            "3 personnes",
            "4 personnes",
            "5+ personnes",
        ],
        fill_value=0,
    )
    return {
        "categories": counts.index.tolist(),
        "effectifs": counts.values.tolist(),
    }


def kpis_from_buildings(buildings: pd.DataFrame) -> dict:
    """Calcule les KPIs agreses a partir d'une selection de batiments."""
    pop = pd.to_numeric(buildings.get("nb_personnes", 0), errors="coerce").sum()
    men = pd.to_numeric(buildings.get("nb_menages", 0), errors="coerce").sum()
    veh = pd.to_numeric(buildings.get("nb_vehicules", 0), errors="coerce").sum()
    log = pd.to_numeric(
        buildings.get("NB_LOGEMENTS", 0), errors="coerce"
    ).sum()

    age_moy = buildings.get("age_moyen")
    nb_pers = pd.to_numeric(
        buildings.get("nb_personnes", 0), errors="coerce"
    )
    if age_moy is not None and nb_pers.sum() > 0:
        age_vals = pd.to_numeric(age_moy, errors="coerce").fillna(0)
        age_moyen = (age_vals * nb_pers).sum() / nb_pers.sum()
    else:
        age_moyen = 0

    rev_moy = buildings.get("revenu_moyen")
    nb_men = pd.to_numeric(buildings.get("nb_menages", 0), errors="coerce")
    if rev_moy is not None and nb_men.sum() > 0:
        rev_vals = pd.to_numeric(rev_moy, errors="coerce").fillna(0)
        revenu_moyen = (rev_vals * nb_men).sum() / nb_men.sum()
    else:
        revenu_moyen = 0

    taille_moy = pop / men if men > 0 else 0

    return {
        "population": int(pop),
        "menages": int(men),
        "vehicules": int(veh),
        "logements": int(log),
        "age_moyen": round(age_moyen, 1),
        "taille_moy_menage": round(taille_moy, 2),
        "revenu_moyen": round(revenu_moyen, 0),
    }
