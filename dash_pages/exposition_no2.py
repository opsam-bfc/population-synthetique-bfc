"""Onglet Exposition NO2 : population au-dessus d'un seuil."""

import dash
import dash_bootstrap_components as dbc
from dash import (
    ClientsideFunction,
    Input,
    Output,
    callback,
    clientside_callback,
    dcc,
    html,
    no_update,
)

from layout.components import kpi_card, loading_wrapper
from services.exposition_no2 import (
    ANNEE,
    COUCHE,
    SEUIL_UE_2030,
    SEUILS,
    synthese,
)

dash.register_page(
    __name__,
    path="/exposition",
    name="Exposition NO2",
    order=3,
)

_HAUTEUR = "420px"


def _graphique(element_id: str, hauteur: str = _HAUTEUR) -> html.Div:
    return html.Div(
        id=element_id,
        style={"height": hauteur, "width": "100%"},
    )


def _paire(
    identifiant: str,
    hauteur: str = "420px",
    hauteur_radar: str = "440px",
) -> dbc.Row:
    """Barres d'effectifs a gauche, radar du taux a droite."""
    return dbc.Row(
        [
            dbc.Col(
                dbc.Card(
                    dbc.CardBody(_graphique(identifiant, hauteur)),
                    className="shadow-sm mb-3 h-100",
                ),
                md=7,
            ),
            dbc.Col(
                dbc.Card(
                    dbc.CardBody(
                        _graphique(identifiant + "-radar", hauteur_radar)
                    ),
                    className="shadow-sm mb-3 h-100",
                ),
                md=5,
            ),
        ],
        className="g-3",
    )


def _fmt_entier(valeur: int) -> str:
    return f"{valeur:,}".replace(",", "\u202f")


def _fmt_pct(part: float) -> str:
    if part == 0:
        return "0 %"
    decimales = 2 if part < 1 else 1
    return f"{part:.{decimales}f}".replace(".", ",") + " %"


def layout():
    return html.Div(
        [
            dcc.Store(id="expo-data"),
            dcc.Store(id="expo-dessin"),
            html.H5("Exposition au dioxyde d'azote", className="mb-2"),
            html.P(
                f"Domicile de la population synthetique, moyenne annuelle "
                f"NO2 {ANNEE} ({COUCHE}, haute definition 25 m). "
                f"Une personne est exposee si le pixel de son domicile "
                f"depasse le seuil choisi. La valeur limite UE 2030 est "
                f"{SEUIL_UE_2030:.0f} µg/m³.",
                className="text-muted small",
            ),
            dbc.Alert(id="expo-alerte", color="warning", className="py-2"),
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Label(
                                "Seuil (µg/m³)",
                                className="fw-bold small",
                            ),
                            dcc.Dropdown(
                                id="expo-seuil",
                                options=[
                                    {
                                        "label": (
                                            "10 — recommandation OMS 2021"
                                        ),
                                        "value": 10,
                                    },
                                    {"label": "15", "value": 15},
                                    {"label": "20", "value": 20},
                                    {
                                        "label": "25 — valeur limite UE 2030",
                                        "value": 25,
                                    },
                                ],
                                value=10,
                                clearable=False,
                            ),
                        ],
                        md=4,
                        className="mb-3",
                    ),
                ]
            ),
            loading_wrapper(
                html.Div(
                    [
                        dbc.Row(
                            [
                                dbc.Col(
                                    kpi_card(
                                        "expo-kpi-region",
                                        "Population regionale localisee",
                                        "bi-people",
                                        titre_id="expo-kpi-region-titre",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    kpi_card(
                                        "expo-kpi-expose",
                                        "Population exposee",
                                        "bi-exclamation-triangle",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    kpi_card(
                                        "expo-kpi-part",
                                        "Part exposee",
                                        "bi-percent",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    kpi_card(
                                        "expo-kpi-median",
                                        "NO2 median des exposes",
                                        "bi-speedometer",
                                    ),
                                    md=3,
                                ),
                            ],
                            className="g-3 mb-3",
                        ),
                        html.Label(
                            "EPCI", className="fw-bold small"
                        ),
                        html.Div(id="expo-choix-epci", className="mb-3"),
                        html.H5(
                            "Part de la population exposee",
                            className="mt-2",
                        ),
                        html.P(
                            "Exposes / population totale de l'EPCI.",
                            className="text-muted small mb-2",
                        ),
                        dbc.Alert(
                            "Cliquez sur un EPCI de la carte pour "
                            "afficher les graphiques de ce territoire.",
                            color="info",
                            className="fw-semibold mb-3",
                        ),
                        dbc.Card(
                            dbc.CardBody(
                                _graphique("expo-carte-part", "640px")
                            ),
                            className="shadow-sm mb-3",
                        ),
                        dbc.Card(
                            dbc.CardBody(
                                _graphique("expo-barres-age", "440px")
                            ),
                            className="shadow-sm mb-3",
                        ),
                        html.H5("Populations sensibles"),
                        html.P(
                            "Carte : sensibles exposes / sensibles de "
                            "l'EPCI. Barres : nombre de sensibles exposes.",
                            className="text-muted small",
                        ),
                        html.Button(
                            "Voir les effectifs exposes",
                            id="expo-morph",
                            className="btn btn-sm btn-outline-secondary mb-2",
                            n_clicks=0,
                        ),
                        dbc.Card(
                            dbc.CardBody(
                                _graphique("expo-carte-sensible", "860px")
                            ),
                            className="shadow-sm mb-3",
                        ),
                        dbc.Card(
                            dbc.CardBody(_graphique("expo-hist")),
                            className="shadow-sm mb-3",
                        ),
                        _paire("expo-age"),
                        _paire("expo-sexe"),
                        _paire("expo-csp"),
                        html.H5(
                            "Combinaisons les plus touchees",
                            className="mt-2",
                        ),
                        html.P(
                            "Age, sexe, CSP et departement croises. "
                            "Cellules d'au moins 300 personnes. "
                            "Le taux est celui de la combinaison, "
                            "pas sa part dans la population exposee.",
                            className="text-muted small",
                        ),
                        _paire("expo-combo", "520px", "520px"),
                    ]
                )
            ),
        ]
    )


@callback(
    Output("expo-data", "data"),
    Output("expo-alerte", "children"),
    Output("expo-alerte", "color"),
    Output("expo-kpi-region", "children"),
    Output("expo-kpi-expose", "children"),
    Output("expo-kpi-part", "children"),
    Output("expo-kpi-median", "children"),
    Input("expo-seuil", "value"),
)
def mettre_a_jour(seuil):
    if seuil not in SEUILS and float(seuil) not in SEUILS:
        return (no_update,) * 7
    resultat = synthese(float(seuil))
    part = _fmt_pct(
        100.0 * resultat["n_exposee"] / resultat["n_situee"]
        if resultat["n_situee"]
        else 0.0
    )
    if resultat["no2_median_exposee"] is None:
        mediane = "—"
    else:
        mediane = (
            f"{resultat['no2_median_exposee']:.1f}".replace(".", ",")
            + " µg/m³"
        )
    if resultat["n_seuil_ue"] == 0:
        alerte = (
            f"Aucun pixel de la moyenne annuelle {ANNEE} ne depasse "
            f"{resultat['no2_max_pixel']:.1f} µg/m³ "
            f"(grille {resultat['resolution_m']} m). "
            f"Personne n'est expose au seuil UE 2030 de "
            f"{SEUIL_UE_2030:.0f} µg/m³. "
            f"Les graphiques comparent le seuil selectionne "
            f"({float(seuil):.0f} µg/m³) a la population regionale "
            f"localisee. "
            f"{_fmt_entier(resultat['n_hors_grille'])} personnes "
            f"sont sur un pixel sans valeur et sont ecartees."
        )
        couleur = "warning"
    else:
        alerte = (
            f"{_fmt_entier(resultat['n_exposee'])} personnes "
            f"depassent {float(seuil):.0f} µg/m³."
        )
        couleur = "danger"
    return (
        resultat,
        alerte,
        couleur,
        _fmt_entier(resultat["n_situee"]),
        _fmt_entier(resultat["n_exposee"]),
        part,
        mediane,
    )


clientside_callback(
    ClientsideFunction("exposition", "dessiner"),
    Output("expo-dessin", "data"),
    Input("expo-data", "data"),
)
