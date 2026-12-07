"""Page Analyse par selection - Selection de batiments + KPIs + Graphiques."""

import dash
from dash import html, dcc, callback, Input, Output, State, no_update
import dash_bootstrap_components as dbc
import dash_leaflet as dl
import plotly.graph_objects as go
import json

from layout.components import (
    kpi_card,
    department_filter,
    loading_wrapper,
)
from services.data_loader import (
    load_iris_contours_gdf,
    load_iris_stats,
    get_buildings_for_iris,
    load_personnes,
    load_menages,
)
from services.stats_compute import (
    pyramide_ages,
    distribution_csp,
    distribution_motorisation,
    distribution_taille_menages,
    kpis_from_buildings,
)
from services.geo_utils import buildings_to_geojson
from config import MAP_CENTER, MAP_ZOOM, map_tile_layer_props

dash.register_page(
    __name__, path="/selection", name="Analyse par selection", order=1
)

iris_style = {"variable": "popsynth.iris_select_style"}
iris_tooltip = {"variable": "popsynth.iris_select_tooltip"}

EMPTY_FIG = go.Figure()
EMPTY_FIG.update_layout(
    template="plotly_white",
    margin=dict(l=10, r=10, t=40, b=10),
    annotations=[
        dict(
            text="Selectionnez des IRIS puis cliquez sur Analyser",
            showarrow=False,
            font=dict(size=13, color="grey"),
        )
    ],
)


def layout():
    return html.Div(
        [
            dcc.Store(id="sel-iris-codes", data=[]),
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.H5("Selection et analyse", className="mb-3"),
                            dbc.Card(
                                dbc.CardBody(
                                    [
                                        html.Label(
                                            "Departements",
                                            className="fw-bold small",
                                        ),
                                        department_filter("sel-dept-filter"),
                                        html.Label(
                                            "Recherche IRIS / Commune",
                                            className="fw-bold small mt-2",
                                        ),
                                        dcc.Dropdown(
                                            id="sel-iris-search",
                                            multi=True,
                                            placeholder="Cliquez sur la carte ou recherchez...",
                                            className="mb-2",
                                        ),
                                        dbc.Button(
                                            [
                                                html.I(className="bi bi-bar-chart-fill me-1"),
                                                "Analyser la selection",
                                            ],
                                            id="sel-btn-analyse",
                                            color="primary",
                                            className="w-100 mt-2",
                                        ),
                                        html.Hr(),
                                        html.Div(
                                            id="sel-summary",
                                            className="small text-muted",
                                            children="Cliquez sur un IRIS pour commencer.",
                                        ),
                                    ]
                                ),
                                className="shadow-sm mb-3",
                            ),
                        ],
                        width=3,
                    ),
                    dbc.Col(
                        [
                            loading_wrapper(
                                dl.Map(
                                    [
                                        dl.TileLayer(**map_tile_layer_props()),
                                        dl.GeoJSON(
                                            id="sel-iris-layer",
                                            style=iris_style,
                                            onEachFeature=iris_tooltip,
                                            hideout=dict(selected=[]),
                                            hoverStyle=dict(
                                                weight=3, fillOpacity=0.3
                                            ),
                                        ),
                                        dl.GeoJSON(
                                            id="sel-buildings-layer",
                                            options=dict(
                                                style=dict(
                                                    weight=1,
                                                    color="#e41a1c",
                                                    fillColor="#fc8d62",
                                                    fillOpacity=0.6,
                                                )
                                            ),
                                        ),
                                    ],
                                    center=MAP_CENTER,
                                    zoom=MAP_ZOOM,
                                    style={
                                        "height": "44vh",
                                        "width": "100%",
                                        "borderRadius": "8px",
                                    },
                                    id="sel-map",
                                )
                            ),
                            dbc.Row(
                                [
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-population",
                                            "Population",
                                            "bi-people-fill",
                                        ),
                                        width=2,
                                    ),
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-menages",
                                            "Menages",
                                            "bi-house-door",
                                        ),
                                        width=2,
                                    ),
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-vehicules",
                                            "Vehicules",
                                            "bi-car-front",
                                        ),
                                        width=2,
                                    ),
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-age-moyen",
                                            "Age moyen",
                                            "bi-calendar3",
                                        ),
                                        width=2,
                                    ),
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-taille-menage",
                                            "Taille men.",
                                            "bi-diagram-3",
                                        ),
                                        width=2,
                                    ),
                                    dbc.Col(
                                        kpi_card(
                                            "kpi-revenu",
                                            "Revenu moy.",
                                            "bi-currency-euro",
                                        ),
                                        width=2,
                                    ),
                                ],
                                className="mt-3 g-2",
                            ),
                            dbc.Row(
                                [
                                    dbc.Col(
                                        loading_wrapper(
                                            dcc.Graph(
                                                id="graph-pyramide",
                                                figure=EMPTY_FIG,
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                        md=4,
                                    ),
                                    dbc.Col(
                                        loading_wrapper(
                                            dcc.Graph(
                                                id="graph-csp",
                                                figure=EMPTY_FIG,
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                        md=4,
                                    ),
                                    dbc.Col(
                                        loading_wrapper(
                                            dcc.Graph(
                                                id="graph-motorisation",
                                                figure=EMPTY_FIG,
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                        md=4,
                                    ),
                                ],
                                className="mt-2",
                            ),
                            dbc.Row(
                                [
                                    dbc.Col(
                                        loading_wrapper(
                                            dcc.Graph(
                                                id="graph-taille-menages",
                                                figure=EMPTY_FIG,
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                        md=6,
                                    ),
                                    dbc.Col(
                                        loading_wrapper(
                                            dcc.Graph(
                                                id="graph-logement",
                                                figure=EMPTY_FIG,
                                                config={"displayModeBar": False},
                                                style={"height": "280px"},
                                            )
                                        ),
                                        md=6,
                                    ),
                                ],
                                className="mt-2",
                            ),
                        ],
                        width=9,
                    ),
                ]
            ),
        ]
    )


@callback(
    Output("sel-iris-layer", "data"),
    Output("sel-iris-search", "options"),
    Input("sel-dept-filter", "value"),
)
def load_iris_for_map(dept_filter):
    contours = load_iris_contours_gdf()
    stats = load_iris_stats()

    if dept_filter:
        contours = contours[contours["departement"].isin(dept_filter)]
        stats = stats[stats["departement"].isin(dept_filter)]

    geojson = json.loads(contours.to_json())

    options = [
        {
            "label": f"{row['CODE_IRIS']} ({row.get('commune', '')})",
            "value": row["CODE_IRIS"],
        }
        for _, row in stats[["CODE_IRIS", "commune"]]
        .drop_duplicates()
        .head(5000)
        .iterrows()
    ]
    return geojson, options


@callback(
    Output("sel-iris-codes", "data"),
    Output("sel-iris-layer", "hideout"),
    Input("sel-iris-layer", "clickData"),
    Input("sel-iris-search", "value"),
    State("sel-iris-codes", "data"),
    prevent_initial_call=True,
)
def update_selection(click_data, search_value, current_codes):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update, no_update

    trigger = ctx.triggered[0]["prop_id"]
    codes = list(current_codes) if current_codes else []

    if "clickData" in trigger and click_data:
        props = click_data.get("properties", {})
        iris = props.get("CODE_IRIS")
        if iris:
            if iris in codes:
                codes.remove(iris)
            else:
                codes.append(iris)

    if "search" in trigger and search_value is not None:
        codes = list(search_value)

    return codes, dict(selected=codes)


@callback(
    Output("sel-buildings-layer", "data"),
    Output("sel-summary", "children"),
    Output("kpi-population", "children"),
    Output("kpi-menages", "children"),
    Output("kpi-vehicules", "children"),
    Output("kpi-age-moyen", "children"),
    Output("kpi-taille-menage", "children"),
    Output("kpi-revenu", "children"),
    Output("graph-pyramide", "figure"),
    Output("graph-csp", "figure"),
    Output("graph-motorisation", "figure"),
    Output("graph-taille-menages", "figure"),
    Output("graph-logement", "figure"),
    Input("sel-btn-analyse", "n_clicks"),
    State("sel-iris-codes", "data"),
    prevent_initial_call=True,
)
def run_analysis(n_clicks, iris_codes):
    if not iris_codes:
        return (
            None,
            "Aucun IRIS selectionne.",
            "—", "—", "—", "—", "—", "—",
            EMPTY_FIG, EMPTY_FIG, EMPTY_FIG, EMPTY_FIG, EMPTY_FIG,
        )

    buildings = get_buildings_for_iris(iris_codes)
    bld_geojson = (
        buildings_to_geojson(buildings) if not buildings.empty else None
    )

    kpis = kpis_from_buildings(buildings)
    summary = f"{len(iris_codes)} IRIS | {len(buildings):,} batiments"

    personnes = load_personnes()
    menages = load_menages()
    pers_sel = personnes[personnes["iris"].isin(iris_codes)]
    men_sel = menages[menages["iris"].isin(iris_codes)]

    fig_pyr = _fig_pyramide(pers_sel)
    fig_csp = _fig_csp(pers_sel)
    fig_moto = _fig_motorisation(men_sel)
    fig_tm = _fig_taille_menages(men_sel)
    fig_log = _fig_logement(men_sel)

    return (
        bld_geojson,
        summary,
        f"{kpis['population']:,}",
        f"{kpis['menages']:,}",
        f"{kpis['vehicules']:,}",
        f"{kpis['age_moyen']}",
        f"{kpis['taille_moy_menage']}",
        f"{kpis['revenu_moyen']:,.0f} EUR",
        fig_pyr,
        fig_csp,
        fig_moto,
        fig_tm,
        fig_log,
    )


def _fig_pyramide(pers):
    pyr = pyramide_ages(pers)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=pyr["tranches"], x=pyr["hommes"], name="Hommes",
            orientation="h", marker_color="#2c7fb8",
        )
    )
    fig.add_trace(
        go.Bar(
            y=pyr["tranches"], x=pyr["femmes"], name="Femmes",
            orientation="h", marker_color="#e78ac3",
        )
    )
    fig.update_layout(
        title="Pyramide des ages", barmode="relative",
        template="plotly_white",
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", y=-0.15, font=dict(size=10)),
        xaxis=dict(title=""),
    )
    return fig


def _fig_csp(pers):
    csp = distribution_csp(pers)
    fig = go.Figure(
        go.Bar(
            x=csp["effectifs"], y=csp["categories"],
            orientation="h", marker_color="#41b6c4",
        )
    )
    fig.update_layout(
        title="Distribution CSP", template="plotly_white",
        margin=dict(l=10, r=10, t=35, b=10),
        xaxis=dict(title="Effectif"),
    )
    return fig


def _fig_motorisation(men):
    moto = distribution_motorisation(men)
    fig = go.Figure(
        go.Pie(
            labels=moto["categories"], values=moto["effectifs"],
            marker_colors=["#fc8d62", "#66c2a5", "#8da0cb"],
            hole=0.4,
        )
    )
    fig.update_layout(
        title="Motorisation", template="plotly_white",
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", y=-0.15, font=dict(size=10)),
    )
    return fig


def _fig_taille_menages(men):
    tm = distribution_taille_menages(men)
    fig = go.Figure(
        go.Bar(
            x=tm["categories"], y=tm["effectifs"],
            marker_color="#7fcdbb",
        )
    )
    fig.update_layout(
        title="Taille des menages", template="plotly_white",
        margin=dict(l=10, r=10, t=35, b=30),
        xaxis=dict(title=""), yaxis=dict(title="Effectif"),
    )
    return fig


def _fig_logement(men):
    if "typlog" in men.columns:
        typlog = men["typlog"].astype(str)
        maison = typlog.isin(["1", "1.0", "2", "2.0"]).sum()
        appart = typlog.isin(["3", "3.0", "4", "4.0"]).sum()
    else:
        maison = appart = 0
    fig = go.Figure(
        go.Pie(
            labels=["Maison individuelle", "Logement collectif"],
            values=[maison, appart],
            marker_colors=["#a6d854", "#ffd92f"],
            hole=0.4,
        )
    )
    fig.update_layout(
        title="Type de logement", template="plotly_white",
        margin=dict(l=10, r=10, t=35, b=10),
        legend=dict(orientation="h", y=-0.15, font=dict(size=10)),
    )
    return fig
