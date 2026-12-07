"""Agregats d'exposition NO2 : seuil, hors grille, parts."""

import numpy as np
import pandas as pd
import pytest
from rasterio.transform import from_origin

from services.exposition_no2 import (
    agregat,
    echantillonner,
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
