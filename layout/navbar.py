"""Barre de navigation du dashboard."""

import dash_bootstrap_components as dbc
from dash import html

from services.data_loader import load_run_metadata
from services.run_metadata import format_export_display


def create_navbar() -> dbc.Navbar:
    meta = load_run_metadata()
    export_label = format_export_display(
        meta.get("export_timestamp") if meta else None
    )
    source_tooltip = (
        meta.get("source_personnes", "") if meta else "Metadonnees absentes"
    )
    return dbc.Navbar(
        dbc.Container(
            [
                dbc.NavbarBrand(
                    [
                        html.I(className="bi bi-geo-alt-fill me-2"),
                        "Population Synthetique BFC",
                    ],
                    className="fw-bold",
                ),
                dbc.Nav(
                    [
                        dbc.NavItem(
                            dbc.NavLink(
                                "Cartographie",
                                href="/",
                                id="nav-carto",
                                active="exact",
                            )
                        ),
                        dbc.NavItem(
                            dbc.NavLink(
                                "Analyse par selection",
                                href="/selection",
                                id="nav-selection",
                                active="exact",
                            )
                        ),
                        dbc.NavItem(
                            dbc.NavLink(
                                "Validation INSEE",
                                href="/validation",
                                id="nav-validation",
                                active="exact",
                            )
                        ),
                        dbc.NavItem(
                            dbc.NavLink(
                                "Exposition NO2",
                                href="/exposition",
                                id="nav-exposition",
                                active="exact",
                            )
                        ),
                    ],
                    navbar=True,
                ),
                html.Span(
                    f"Export pipeline : {export_label}",
                    className="ms-auto text-white-50 small text-end",
                    title=source_tooltip,
                ),
            ],
            fluid=True,
            className="d-flex align-items-center flex-wrap gap-2",
        ),
        color="primary",
        dark=True,
        className="mb-3",
    )
