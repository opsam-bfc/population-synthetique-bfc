"""Page Cartographie - Choropleth IRIS / Commune."""

import dash
from dash import html, dcc, callback, Input, Output, no_update
import dash_bootstrap_components as dbc
import dash_leaflet as dl
import json
import numpy as np

from layout.components import (
    variable_selector,
    department_filter,
    scale_selector,
    loading_wrapper,
)
from services.data_loader import (
    load_iris_contours_gdf,
    load_iris_stats,
    load_commune_stats,
)
from services.geo_utils import compute_quantile_breaks
from config import (
    MAP_CENTER,
    MAP_ZOOM,
    VARIABLES_CARTO,
    map_tile_layer_props,
)

dash.register_page(__name__, path="/", name="Cartographie", order=0)

COLORSCALE = [
    "#ffffcc",
    "#c7e9b4",
    "#7fcdbb",
    "#41b6c4",
    "#2c7fb8",
    "#253494",
]

choro_style = {"variable": "popsynth.choropleth_style"}
on_each_feature = {"variable": "popsynth.choropleth_tooltip"}


def layout():
    return html.Div(
        [
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.H5(
                                "Cartographie de la population synthetique",
                                className="mb-3",
                            ),
                            dbc.Card(
                                dbc.CardBody(
                                    [
                                        html.Label(
                                            "Variable",
                                            className="fw-bold small",
                                        ),
                                        variable_selector("carto-variable"),
                                        html.Label(
                                            "Echelle",
                                            className="fw-bold small mt-2",
                                        ),
                                        scale_selector("carto-scale"),
                                        html.Label(
                                            "Departements",
                                            className="fw-bold small mt-2",
                                        ),
                                        department_filter("carto-dept-filter"),
                                    ]
                                ),
                                className="shadow-sm mb-3",
                            ),
                            dbc.Card(
                                dbc.CardBody(
                                    html.Div(
                                        id="carto-legend",
                                        className="small",
                                    )
                                ),
                                className="shadow-sm",
                            ),
                        ],
                        width=3,
                    ),
                    dbc.Col(
                        loading_wrapper(
                            dl.Map(
                                [
                                    dl.TileLayer(**map_tile_layer_props()),
                                    dl.GeoJSON(
                                        id="carto-geojson",
                                        style=choro_style,
                                        onEachFeature=on_each_feature,
                                        hideout=dict(
                                            classes=[0],
                                            colorscale=COLORSCALE,
                                            baseStyle=dict(
                                                weight=0.5,
                                                opacity=0.8,
                                                fillOpacity=0.6,
                                                color="#999",
                                            ),
                                            colorProp="value",
                                        ),
                                        hoverStyle=dict(
                                            weight=3,
                                            fillOpacity=0.8,
                                        ),
                                        zoomToBounds=True,
                                    ),
                                ],
                                center=MAP_CENTER,
                                zoom=MAP_ZOOM,
                                style={
                                    "height": "78vh",
                                    "width": "100%",
                                    "borderRadius": "8px",
                                },
                                id="carto-map",
                            )
                        ),
                        width=9,
                    ),
                ]
            ),
        ]
    )


@callback(
    Output("carto-geojson", "data"),
    Output("carto-geojson", "hideout"),
    Output("carto-legend", "children"),
    Input("carto-variable", "value"),
    Input("carto-scale", "value"),
    Input("carto-dept-filter", "value"),
    prevent_initial_call=False,
)
def update_choropleth(variable, scale, dept_filter):
    contours = load_iris_contours_gdf()

    if scale == "commune":
        stats = load_commune_stats()
        join_col = "code_commune"
        contours = contours.copy()
        contours["code_commune"] = contours["CODE_IRIS"].str[:5]
        contours = contours.dissolve(by="code_commune", as_index=False)
    else:
        stats = load_iris_stats()
        join_col = "CODE_IRIS"

    if dept_filter:
        stats = stats[stats["departement"].isin(dept_filter)]
        if scale == "commune":
            contours = contours[
                contours["code_commune"].str[:2].isin(dept_filter)
            ]
        else:
            contours = contours[contours["departement"].isin(dept_filter)]

    if variable not in stats.columns:
        return no_update, no_update, "Variable indisponible"

    values = stats[variable].dropna()
    if values.empty:
        return no_update, no_update, "Aucune donnee"

    breaks = compute_quantile_breaks(values, n_classes=len(COLORSCALE))

    cols_to_merge = [join_col, variable]
    rename_map = {variable: "value"}
    if variable != "nb_personnes":
        cols_to_merge.append("nb_personnes")
        rename_map["nb_personnes"] = "population"
    stats_sub = stats[cols_to_merge].rename(columns=rename_map)
    merged = contours.merge(stats_sub, on=join_col, how="left")
    merged["value"] = merged["value"].fillna(0).round(2)
    if "population" not in merged.columns:
        merged["population"] = merged["value"]
    merged["population"] = merged["population"].fillna(0).astype(int)

    geojson = json.loads(merged.to_json())

    hideout = dict(
        classes=breaks,
        colorscale=COLORSCALE,
        baseStyle=dict(
            weight=0.5,
            opacity=0.8,
            fillOpacity=0.6,
            color="#999",
        ),
        colorProp="value",
    )

    var_label = variable
    for group in VARIABLES_CARTO.values():
        if variable in group:
            var_label = group[variable]
            break

    legend_items = []
    for i in range(len(breaks) - 1):
        low = breaks[i]
        high = breaks[i + 1] if i + 1 < len(breaks) else None
        label = f"{low:,.1f} - {high:,.1f}" if high is not None else f">= {low:,.1f}"
        legend_items.append(
            html.Div(
                [
                    html.Span(
                        "",
                        style={
                            "display": "inline-block",
                            "width": "18px",
                            "height": "14px",
                            "backgroundColor": COLORSCALE[
                                min(i, len(COLORSCALE) - 1)
                            ],
                            "marginRight": "6px",
                            "border": "1px solid #ccc",
                            "borderRadius": "2px",
                        },
                    ),
                    html.Span(label, style={"fontSize": "0.8rem"}),
                ],
                className="d-flex align-items-center mb-1",
            )
        )

    legend = html.Div(
        [html.Strong(var_label, className="d-block mb-2")] + legend_items
    )

    return geojson, hideout, legend
