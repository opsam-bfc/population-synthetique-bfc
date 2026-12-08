"""Agregats d'exposition NO2 : seuil, hors grille, parts."""

import numpy as np
import pandas as pd
import pytest
from rasterio.transform import from_origin

from services.exposition_no2 import (
    SEUILS,
    agregat,
    alerte_exposition_no2,
    appliquer_situation_csp,
    barres_ages_normalisees,
    bundles_exposition_par_seuil,
    classement_sensible,
    echantillonner,
    fiches_epci,
    mediane_ponderee,
)


def _lignes(**kwargs):
    base = {
        "tranche_age": "0-14 ans",
        "sexe": 1,
        "label_csp": "Cadres",
        "departement": "21",
        "no2": 10.0,
    }
    base.update(kwargs)
    return base


def test_seuil_strict_et_hors_grille():
    df = pd.DataFrame(
        [
            _lignes(no2=25.0),
            _lignes(no2=25.01, sexe=2),
            _lignes(no2=np.nan, tranche_age="75 ans et plus"),
        ]
    )
    resultat = agregat(df, 25.0)
    assert resultat["n_personnes"] == 3
    assert resultat["n_situee"] == 2
    assert resultat["n_exposee"] == 1
    assert resultat["n_hors_grille"] == 1
    assert resultat["sexe"][0]["n_expose"] == 0
    assert resultat["sexe"][1]["n_expose"] == 1
    barre = next(
        item for item in resultat["histogramme"]
        if item["label"] == "≥ 25"
    )
    assert barre["n"] == 2
    assert barre["n_expose"] == 1
    assert sum(
        item["n_expose"] for item in resultat["histogramme"]
    ) == 1


def test_parts_region_et_exposes():
    df = pd.DataFrame(
        [
            _lignes(tranche_age="0-14 ans", no2=16.0),
            _lignes(tranche_age="0-14 ans", no2=10.0),
            _lignes(tranche_age="75 ans et plus", no2=11.0),
            _lignes(tranche_age="75 ans et plus", no2=12.0),
        ]
    )
    age = {ligne["label"]: ligne for ligne in agregat(df, 15.0)["age"]}
    assert age["0-14 ans"]["part_region"] == 50.0
    assert age["0-14 ans"]["part_expose"] == 100.0
    assert age["0-14 ans"]["taux"] == 50.0
    assert age["75 ans et plus"]["part_expose"] == 0.0
    assert age["75 ans et plus"]["taux"] == 0.0


def test_aucune_exposition_histogramme_conserve():
    df = pd.DataFrame(
        [
            _lignes(no2=12.0),
            _lignes(no2=4.0),
            _lignes(no2=4.0),
            _lignes(no2=4.0),
        ]
    )
    resultat = agregat(df, 25.0)
    assert resultat["n_exposee"] == 0
    assert all(ligne["part_expose"] == 0.0 for ligne in resultat["csp"])
    assert sum(item["n"] for item in resultat["histogramme"]) == 4
    assert sum(
        item["n_expose"] for item in resultat["histogramme"]
    ) == 0


def test_sans_csp_renomme_et_mediane():
    df = pd.DataFrame(
        [
            _lignes(label_csp="Non renseigne", no2=1.0),
            _lignes(label_csp="Non renseigne", no2=1.0),
            _lignes(label_csp="Ouvriers", no2=9.0),
        ]
    )
    resultat = agregat(df, 15.0)
    libelles = [ligne["label"] for ligne in resultat["csp"]]
    assert "Sans CSP" in libelles
    assert "Non renseigne" not in libelles
    assert resultat["no2_median_situee"] == 1.0


def test_situation_separe_retraites_chomeurs_et_etudiants():
    labels = pd.Series(
        [
            "Cadres",
            "Non renseigne",
            "Sans CSP",
            "Non renseigne",
            "Non renseigne",
            None,
            "Non renseigne",
        ]
    )
    tacts = pd.Series([3, 21, 12, 22, 23, 25, None])
    obtenu = appliquer_situation_csp(labels, tacts)
    assert list(obtenu) == [
        "Cadres",
        "Retraites",
        "Chomeurs",
        "Etudiants",
        "Moins de 14 ans",
        "Autres inactifs",
        "Autres inactifs",
    ]


def test_mediane_ponderee():
    assert mediane_ponderee([1, 2, 10], [1, 1, 1]) == 2.0
    assert mediane_ponderee([1, 100], [5, 1]) == 1.0
    assert np.isnan(mediane_ponderee([np.nan], [1]))


def test_echantillon_point_et_hors_grille():
    valeurs = np.array([[1.0, 30.0], [4.0, -1e38]], dtype="float64")
    transform = from_origin(0, 2, 1, 1)
    lu = echantillonner(
        [0.5, 1.5, 1.5, 5.0],
        [1.5, 1.5, 0.5, 1.5],
        valeurs,
        transform,
    )
    assert lu[0] == pytest.approx(1.0)
    assert lu[1] == pytest.approx(30.0)
    assert np.isnan(lu[2])
    assert np.isnan(lu[3])
    lu_positif = echantillonner(
        [0.5], [1.5], np.array([[1.7e38]], dtype="float64"), transform
    )
    assert np.isnan(lu_positif[0])


def test_combinaisons_garde_la_cellule_la_plus_touchee():
    df = pd.DataFrame(
        [
            _lignes(
                tranche_age="15-29 ans",
                sexe=2,
                no2=30,
                departement="25",
                n=40,
            ),
            _lignes(
                tranche_age="15-29 ans",
                sexe=2,
                no2=5,
                departement="25",
                n=360,
            ),
            _lignes(
                tranche_age="75 ans et plus",
                sexe=1,
                no2=30,
                departement="21",
                n=1,
            ),
            _lignes(
                tranche_age="0-14 ans",
                sexe=1,
                label_csp="Ouvriers",
                no2=30,
                departement="21",
                n=10,
            ),
            _lignes(
                tranche_age="0-14 ans",
                sexe=1,
                label_csp="Ouvriers",
                no2=5,
                departement="21",
                n=390,
            ),
        ]
    )
    resultat = agregat(df, 25.0)
    premiere = resultat["combinaisons"][0]
    assert premiere["label"].startswith("Femmes")
    assert premiere["n_expose"] == 40
    assert premiere["n_region"] == 400
    assert premiere["taux"] == 10.0
    assert all(
        "75 ans" not in ligne["label"]
        for ligne in resultat["combinaisons"]
    )


def test_epci_part_exposee_et_sensibles():
    # 0-14 expose, 30-44 non expose, 75+ hors grille : sensibles = 15.
    df = pd.DataFrame(
        [
            _lignes(
                tranche_age="0-14 ans", no2=30.0, n=10,
                code_epci="A", nom_epci="Alpha",
            ),
            _lignes(
                tranche_age="30-44 ans", no2=10.0, n=30,
                code_epci="A", nom_epci="Alpha",
            ),
            _lignes(
                tranche_age="75 ans et plus", no2=np.nan, n=5,
                code_epci="A", nom_epci="Alpha",
            ),
            _lignes(
                tranche_age="0-14 ans", no2=40.0, n=2,
                code_epci="B", nom_epci="Beta",
            ),
            _lignes(
                tranche_age="15-29 ans", no2=1.0, n=8,
                code_epci="HORS", nom_epci="Hors EPCI",
            ),
        ]
    )
    region = agregat(df, 25.0)
    fiches = fiches_epci(df, 25.0, region["age"])
    codes = {fiche["code"] for fiche in fiches}
    assert "HORS" not in codes
    alpha = next(fiche for fiche in fiches if fiche["code"] == "A")
    assert alpha["n_personnes"] == 45
    assert alpha["n_exposee"] == 10
    assert alpha["part_exposee"] == pytest.approx(22.22, abs=0.01)
    assert alpha["n_sensible"] == 15
    assert alpha["n_sensible_expose"] == 10
    assert alpha["part_sensible"] == pytest.approx(66.67, abs=0.01)
    age_75 = next(
        serie for serie in alpha["barres_age"]["series"]
        if serie["label"] == "75 ans et plus"
    )
    assert age_75["valeurs"][0] == pytest.approx(11.11, abs=0.01)
    assert region["n_personnes"] == 55
    categories = alpha["barres_age"]["categories"]
    assert categories == [
        "EPCI",
        "EPCI exposes",
        "Region",
        "Region exposee",
    ]
    sommes = [
        sum(serie["valeurs"][indice] for serie in alpha["barres_age"]["series"])
        for indice in range(4)
    ]
    assert sommes[0] == pytest.approx(100.0, abs=0.1)
    assert sommes[1] == pytest.approx(100.0, abs=0.1)
    assert sommes[2] == pytest.approx(100.0, abs=0.1)


def test_classement_sensible_garde_les_30_premiers():
    fiches = [
        {
            "nom": f"E{indice:02d}",
            "n_sensible": 1000 - indice,
            "n_sensible_expose": indice,
            "code": str(indice),
        }
        for indice in range(40)
    ]
    top = classement_sensible(fiches, 30)
    assert len(top) == 30
    assert top[0]["n_sensible_expose"] == 39
    assert top[0]["n_sensible"] == 961
    assert top[-1]["n_sensible_expose"] == 10


def test_classement_sensible_ignore_les_non_exposes():
    fiches = [
        {
            "nom": "Gros",
            "n_sensible": 900,
            "n_sensible_expose": 0,
            "code": "g",
        },
        {
            "nom": "Petit",
            "n_sensible": 10,
            "n_sensible_expose": 4,
            "code": "p",
        },
        {
            "nom": "Moyen",
            "n_sensible": 80,
            "n_sensible_expose": 2,
            "code": "m",
        },
        {"nom": "Incomplet", "n_sensible": 50, "code": "i"},
    ]
    top = classement_sensible(fiches, 30)
    assert [fiche["nom"] for fiche in top] == ["Petit", "Moyen"]


def test_barres_ages_epci_sans_expose():
    region = [
        {"label": "0-14 ans", "part_region": 40.0, "part_expose": 10.0},
        {"label": "75 ans et plus", "part_region": 60.0, "part_expose": 90.0},
    ]
    epci = [
        {"label": "0-14 ans", "part_region": 100.0, "part_expose": 0.0},
        {"label": "75 ans et plus", "part_region": 0.0, "part_expose": 0.0},
    ]
    barres = barres_ages_normalisees(epci, region)
    assert barres["series"][0]["valeurs"] == [100.0, 0.0, 40.0, 10.0]
    assert sum(serie["valeurs"][1] for serie in barres["series"]) == 0.0


def test_bundles_exposition_couvre_tous_les_seuils():
    seuils, alertes = bundles_exposition_par_seuil()
    assert set(seuils) == {str(int(v)) for v in SEUILS}
    assert set(alertes) == set(seuils)
    for clef in seuils:
        assert "n_exposee" in seuils[clef]
        assert "message" in alertes[clef]


def test_alerte_exposition_couleur_et_seuil():
    sans_ue = {
        "n_seuil_ue": 0,
        "no2_max_pixel": 19.5,
        "resolution_m": 25,
        "n_hors_grille": 12,
        "n_exposee": 0,
    }
    texte, couleur = alerte_exposition_no2(10.0, sans_ue)
    assert couleur == "warning"
    assert "19,5" in texte or "19.5" in texte
    assert "12" in texte
    avec_expose = {"n_seuil_ue": 100, "n_exposee": 42_000}
    texte2, couleur2 = alerte_exposition_no2(10.0, avec_expose)
    assert couleur2 == "danger"
    assert "42" in texte2.replace("\u202f", "")
