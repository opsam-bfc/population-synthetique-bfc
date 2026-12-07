"""Point d'entree du dashboard Population Synthetique BFC."""

import dash
import dash_bootstrap_components as dbc
from dash import html, dcc

from layout.navbar import create_navbar

app = dash.Dash(
    __name__,
    use_pages=True,
    pages_folder="dash_pages",
    external_stylesheets=[
        dbc.themes.FLATLY,
        dbc.icons.BOOTSTRAP,
    ],
    external_scripts=[
        "https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js",
    ],
    suppress_callback_exceptions=True,
    title="Population Synthetique BFC",
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
    ],
)

app.layout = html.Div(
    [
        dcc.Location(id="url", refresh=False),
        create_navbar(),
        dbc.Container(
            dash.page_container,
            fluid=True,
            className="px-3",
        ),
    ]
)

server = app.server

if __name__ == "__main__":
    app.run(debug=True, port=8050)
