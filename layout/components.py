"""Composants reutilisables du dashboard."""

import dash_bootstrap_components as dbc
from dash import html, dcc

from config import DEPARTEMENTS, DEPARTEMENTS_NOMS, VARIABLES_CARTO


def kpi_card(
    card_id: str,
    titre: str,
    icone: str = "bi-people",
    titre_id: str | None = None,
) -> dbc.Card:
    """Carte KPI avec titre, valeur et icone."""
    return dbc.Card(
        dbc.CardBody(
            [
                html.Div(
                    [
                        html.I(className=f"bi {icone} me-2 text-primary"),
                        html.Span(
                            titre,
                            id=titre_id or f"{card_id}-titre",
                            className="text-muted small",
                        ),
                    ]
                ),
                html.H3(
                    "—",
                    id=card_id,
                    className="mb-0 mt-1 fw-bold",
                ),
            ],
            className="py-2",
        ),
        className="shadow-sm h-100",
    )


def variable_selector(
    component_id: str, default: str = "nb_personnes"
) -> dcc.Dropdown:
    """Dropdown avec les variables cartographiables, groupees."""
    options = []
    for group_name, variables in VARIABLES_CARTO.items():
        for var_key, var_label in variables.items():
            options.append(
                {"label": f"{group_name} | {var_label}", "value": var_key}
            )
    return dcc.Dropdown(
        id=component_id,
        options=options,
        value=default,
        clearable=False,
        className="mb-2",
    )


def department_filter(component_id: str) -> dcc.Dropdown:
    """Dropdown multi-select pour filtrer par departement."""
    options = [
        {"label": f"{code} - {nom}", "value": code}
        for code, nom in DEPARTEMENTS_NOMS.items()
    ]
    return dcc.Dropdown(
        id=component_id,
        options=options,
        value=[],
        multi=True,
        placeholder="Tous les departements",
        className="mb-2",
    )


def scale_selector(component_id: str) -> dbc.RadioItems:
    """Selecteur d'echelle IRIS / Commune."""
    return dbc.RadioItems(
        id=component_id,
        options=[
            {"label": "IRIS", "value": "iris"},
            {"label": "Commune", "value": "commune"},
        ],
        value="iris",
        inline=True,
        className="mb-2",
    )


def empty_state(message: str) -> html.Div:
    """Composant pour etat vide."""
    return html.Div(
        [
            html.I(
                className="bi bi-inbox display-4 text-muted d-block mb-2"
            ),
            html.P(message, className="text-muted"),
        ],
        className="text-center py-5",
    )


def loading_wrapper(children) -> dcc.Loading:
    """Wrapper de chargement avec spinner."""
    return dcc.Loading(
        children=children,
        color="#0d6efd",
    )
