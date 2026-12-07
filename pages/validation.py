"""Page Validation - Comparaison population synthetique vs INSEE."""

import dash
from dash import html, dcc, callback, Input, Output, dash_table, no_update
import dash_bootstrap_components as dbc
import dash_leaflet as dl
import plotly.graph_objects as go
import json
import numpy as np
import pandas as pd

from layout.components import department_filter, loading_wrapper
from services.data_loader import load_validation, load_iris_contours_gdf
from config import (
    MAP_CENTER,
    MAP_ZOOM,
    DEPARTEMENTS_NOMS,
    map_tile_layer_props,
)

dash.register_page(
    __name__, path="/validation", name="Validation INSEE", order=2
)

VALIDATION_VARS = {
    "ecart_population_pct": "Population totale",
    "ecart_hommes_pct": "Hommes",
    "ecart_femmes_pct": "Femmes",
    "ecart_pop_0_14_pct": "Pop. 0-14 ans",
    "ecart_pop_15_29_pct": "Pop. 15-29 ans",
    "ecart_pop_30_44_pct": "Pop. 30-44 ans",
    "ecart_pop_45_59_pct": "Pop. 45-59 ans",
    "ecart_pop_60_74_pct": "Pop. 60-74 ans",
    "ecart_pop_75_plus_pct": "Pop. 75+ ans",
    "ecart_menages_pct": "Menages",
    "ecart_actifs_occupes_pct": "Actifs occupes",
    "ecart_chomeurs_pct": "Chomeurs",
    "ecart_sans_voiture_pct": "Sans voiture",
    "ecart_une_voiture_pct": "1 voiture",
    "ecart_deux_plus_voitures_pct": "2+ voitures",
}

SCATTER_PAIRS = [
    ("synth_population", "P22_POP", "Population"),
    ("synth_menages", "P22_MEN", "Menages"),
    ("synth_hommes", "P22_POPH", "Hommes"),
    ("synth_femmes", "P22_POPF", "Femmes"),
    ("synth_actifs_occupes_1564", "P22_ACTOCC1564", "Actifs occupes"),
    ("synth_sans_voiture", "P22_RP_VOIT0", "Sans voiture"),
]

DEPT_COLORS = {
    "21": "#e41a1c", "25": "#377eb8", "39": "#4daf4a", "58": "#984ea3",
    "70": "#ff7f00", "71": "#a65628", "89": "#f781bf", "90": "#999999",
}

error_style = {"variable": "popsynth.error_map_style"}
error_tooltip = {"variable": "popsynth.error_map_tooltip"}


def layout():
    val = load_validation()
    if val.empty:
        return html.Div(
            [
                html.H5("Validation INSEE"),
                dbc.Alert(
                    "Donnees de validation non disponibles. "
                    "Relancez preprocess.py apres avoir place les fichiers "
                    "Bases CC INSEE dans le cache.",
                    color="warning",
                    className="mt-3",
                ),
            ]
        )

    return html.Div(
        [
            html.H5(
                "Validation : population synthetique vs INSEE",
                className="mb-3",
            ),
            dbc.Row(id="val-kpis-row", className="mb-3 g-2"),
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Label(
                                "Departements", className="fw-bold small"
                            ),
                            department_filter("val-dept-filter"),
                        ],
                        md=4,
                    ),
                    dbc.Col(
                        [
                            html.Label(
                                "Variable d'ecart (carte)",
                                className="fw-bold small",
                            ),
                            dcc.Dropdown(
                                id="val-ecart-var",
                                options=[
                                    {"label": v, "value": k}
                                    for k, v in VALIDATION_VARS.items()
                                ],
                                value="ecart_population_pct",
                                clearable=False,
                            ),
                        ],
                        md=4,
                    ),
                    dbc.Col(
                        [
                            html.Label(
                                "Variable scatter",
                                className="fw-bold small",
                            ),
                            dcc.Dropdown(
                                id="val-scatter-var",
                                options=[
                                    {"label": lbl, "value": f"{s}|{r}"}
                                    for s, r, lbl in SCATTER_PAIRS
                                ],
                                value=f"{SCATTER_PAIRS[0][0]}|{SCATTER_PAIRS[0][1]}",
                                clearable=False,
                            ),
                        ],
                        md=4,
                    ),
                ],
                className="mb-3",
            ),
            dbc.Row(
                [
                    dbc.Col(
                        loading_wrapper(
                            dcc.Graph(
                                id="val-scatter",
                                config={"displayModeBar": False},
                                style={"height": "420px"},
                            )
                        ),
                        md=6,
                    ),
                    dbc.Col(
                        loading_wrapper(
                            dl.Map(
                                [
                                    dl.TileLayer(**map_tile_layer_props()),
                                    dl.GeoJSON(
                                        id="val-error-map",
                                        style=error_style,
                                        onEachFeature=error_tooltip,
                                        hoverStyle=dict(
                                            weight=3, fillOpacity=0.85
                                        ),
                                        zoomToBounds=True,
                                    ),
                                ],
                                center=MAP_CENTER,
                                zoom=MAP_ZOOM,
                                style={
                                    "height": "420px",
                                    "width": "100%",
                                    "borderRadius": "8px",
                                },
                                id="val-map",
                            )
                        ),
                        md=6,
                    ),
                ],
                className="mb-3",
            ),
            _error_legend(),
            html.H6("Detail par IRIS", className="mt-3 mb-2"),
            loading_wrapper(html.Div(id="val-table-container")),
        ]
    )


def _error_legend():
    items = [
        ("#1a9850", "<= 2%"),
        ("#91cf60", "2 - 5%"),
        ("#fee08b", "5 - 10%"),
        ("#fc8d59", "10 - 25%"),
        ("#d73027", "> 25%"),
    ]
    return html.Div(
        [
            html.Span("Ecart relatif : ", className="fw-bold small me-2"),
        ]
        + [
            html.Span(
                [
                    html.Span(
                        "",
                        style={
                            "display": "inline-block",
                            "width": "14px",
                            "height": "14px",
                            "backgroundColor": color,
                            "marginRight": "3px",
                            "borderRadius": "2px",
                            "verticalAlign": "middle",
                        },
                    ),
                    html.Span(
                        label,
                        className="small me-3",
                        style={"verticalAlign": "middle"},
                    ),
                ]
            )
            for color, label in items
        ],
        className="d-flex align-items-center mb-3",
    )


@callback(
    Output("val-kpis-row", "children"),
    Output("val-scatter", "figure"),
    Output("val-error-map", "data"),
    Output("val-table-container", "children"),
    Input("val-dept-filter", "value"),
    Input("val-ecart-var", "value"),
    Input("val-scatter-var", "value"),
    prevent_initial_call=False,
)
def update_validation(dept_filter, ecart_var, scatter_var):
    val = load_validation()
    if val.empty:
        return [], go.Figure(), None, "Aucune donnee"

    if dept_filter:
        val = val[val["departement"].isin(dept_filter)]

    # ── KPIs ────────────────────────────────────────────────────────────
    ecart_pop = val.get("ecart_population_pct")
    kpi_items = []
    if ecart_pop is not None and not ecart_pop.dropna().empty:
        mape = ecart_pop.dropna().abs().mean()
        pct_2 = (ecart_pop.dropna().abs() <= 2).mean() * 100
        pct_5 = (ecart_pop.dropna().abs() <= 5).mean() * 100
        pct_10 = (ecart_pop.dropna().abs() <= 10).mean() * 100

        for title, value, icon, color in [
            ("IRIS analyses", f"{len(val):,}", "bi-geo-alt", "primary"),
            ("Ecart moyen pop.", f"{mape:.1f}%", "bi-bar-chart", "info"),
            ("IRIS < 2%", f"{pct_2:.0f}%", "bi-check-circle", "success"),
            ("IRIS < 5%", f"{pct_5:.0f}%", "bi-check2", "success"),
            ("IRIS < 10%", f"{pct_10:.0f}%", "bi-activity", "warning"),
        ]:
            kpi_items.append(
                dbc.Col(
                    dbc.Card(
                        dbc.CardBody(
                            [
                                html.Div(
                                    [
                                        html.I(
                                            className=f"bi {icon} me-1 text-{color}"
                                        ),
                                        html.Span(
                                            title,
                                            className="text-muted small",
                                        ),
                                    ]
                                ),
                                html.H4(
                                    value,
                                    className="mb-0 mt-1 fw-bold",
                                ),
                            ],
                            className="py-2",
                        ),
                        className="shadow-sm",
                    ),
                    width=True,
                )
            )

    # ── Scatter ─────────────────────────────────────────────────────────
    fig_scatter = go.Figure()
    if scatter_var and "|" in scatter_var:
        s_col, r_col = scatter_var.split("|")
        if s_col in val.columns and r_col in val.columns:
            scatter_label = next(
                (lbl for s, r, lbl in SCATTER_PAIRS if s == s_col), ""
            )
            for dept, dept_name in DEPARTEMENTS_NOMS.items():
                sub = val[val["departement"] == dept]
                if sub.empty:
                    continue
                fig_scatter.add_trace(
                    go.Scattergl(
                        x=sub[r_col],
                        y=sub[s_col],
                        mode="markers",
                        name=dept_name,
                        marker=dict(
                            size=4,
                            color=DEPT_COLORS.get(dept, "#666"),
                            opacity=0.6,
                        ),
                        text=sub["IRIS"],
                        hovertemplate=(
                            "IRIS: %{text}<br>"
                            "INSEE: %{x:.0f}<br>"
                            "Synth: %{y:.0f}<extra></extra>"
                        ),
                    )
                )
            max_val = max(
                val[r_col].max(skipna=True),
                val[s_col].max(skipna=True),
                1,
            )
            fig_scatter.add_trace(
                go.Scattergl(
                    x=[0, max_val],
                    y=[0, max_val],
                    mode="lines",
                    line=dict(dash="dash", color="grey", width=1),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )
            fig_scatter.update_layout(
                title=f"Synthetique vs INSEE : {scatter_label}",
                xaxis_title="Valeur INSEE",
                yaxis_title="Valeur synthetique",
                template="plotly_white",
                margin=dict(l=10, r=10, t=40, b=40),
                legend=dict(orientation="h", y=-0.2, font=dict(size=10)),
            )

    # ── Carte erreur ────────────────────────────────────────────────────
    contours = load_iris_contours_gdf()
    if dept_filter:
        contours = contours[contours["departement"].isin(dept_filter)]

    map_geojson = None
    if ecart_var in val.columns:
        merged = contours.merge(
            val[["IRIS", ecart_var]].rename(
                columns={"IRIS": "CODE_IRIS", ecart_var: "ecart"}
            ),
            on="CODE_IRIS",
            how="left",
        )
        merged["ecart"] = merged["ecart"].fillna(0).round(1)
        map_geojson = json.loads(merged.to_json())

    # ── Tableau ─────────────────────────────────────────────────────────
    table_cols = {"IRIS": "IRIS", "departement": "Dept."}
    for s, r, label in SCATTER_PAIRS:
        if s in val.columns:
            table_cols[s] = f"Synth. {label}"
        if r in val.columns:
            table_cols[r] = f"INSEE {label}"
    if "ecart_population_pct" in val.columns:
        table_cols["ecart_population_pct"] = "Ecart pop. %"
    if "ecart_menages_pct" in val.columns:
        table_cols["ecart_menages_pct"] = "Ecart men. %"

    avail = [c for c in table_cols if c in val.columns]
    tdf = val[avail].copy().rename(
        columns={c: table_cols[c] for c in avail}
    )
    for col in tdf.select_dtypes(include="number").columns:
        tdf[col] = tdf[col].round(1)

    table = dash_table.DataTable(
        data=tdf.head(500).to_dict("records"),
        columns=[{"name": c, "id": c} for c in tdf.columns],
        sort_action="native",
        filter_action="native",
        page_size=20,
        style_table={"overflowX": "auto"},
        style_cell={
            "textAlign": "right",
            "fontSize": "13px",
            "padding": "4px 8px",
        },
        style_header={
            "fontWeight": "bold",
            "backgroundColor": "#f8f9fa",
        },
        style_data_conditional=[
            {
                "if": {
                    "filter_query": (
                        "{Ecart pop. %} > 10 || {Ecart pop. %} < -10"
                    ),
                    "column_id": "Ecart pop. %",
                },
                "backgroundColor": "#fde8e8",
                "color": "#c0392b",
            },
            {
                "if": {
                    "filter_query": (
                        "{Ecart pop. %} <= 2 && {Ecart pop. %} >= -2"
                    ),
                    "column_id": "Ecart pop. %",
                },
                "backgroundColor": "#e8fde8",
                "color": "#27ae60",
            },
        ],
    )

    return kpi_items, fig_scatter, map_geojson, table
