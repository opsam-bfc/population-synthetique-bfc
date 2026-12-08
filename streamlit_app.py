"""Point d'entree Streamlit Community Cloud.

Les graphiques NO2 sont ceux de assets/exposition_no2.js, les memes
que l'appli Dash locale. Les pages Dash vivent dans dash_pages/.
"""

import json
from pathlib import Path

import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from config import DEPARTEMENTS, DEPARTEMENTS_NOMS, MAP_CENTER, VARIABLES_CARTO
from layout.exposition_embed import page_exposition_html
from services.data_loader import (
    load_commune_stats,
    load_iris_contours_gdf,
    load_iris_stats,
    load_validation,
)
from services.exposition_no2 import (
    ANNEE,
    COUCHE,
    SEUIL_UE_2030,
    SEUILS,
    alerte_exposition_no2,
    synthese,
)
from services.geo_utils import compute_quantile_breaks

_JS_EXPO = (
    Path(__file__).parent / "assets" / "exposition_no2.js"
).read_text(encoding="utf-8")
_GEO_EPCI = (
    Path(__file__).parent / "assets" / "epci_bfc.geojson"
).read_text(encoding="utf-8").replace("</", "<\\/")

st.set_page_config(
    page_title="Population synthetique BFC",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def _contours_4326():
    gdf = load_iris_contours_gdf()
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(4326)
    return gdf


@st.cache_data(show_spinner=False)
def _communes_4326():
    base = _contours_4326().copy()
    base["code_commune"] = base["CODE_IRIS"].astype(str).str[:5]
    return base.dissolve(by="code_commune", as_index=False)


def _variables():
    choix = {}
    for groupe in VARIABLES_CARTO.values():
        choix.update(groupe)
    return choix


def _choroplethe(table, geojson, jointure):
    arguments = dict(
        geojson=geojson,
        locations=jointure,
        featureidkey=f"properties.{jointure}",
        color="value",
        color_continuous_scale="YlGnBu",
        zoom=6.2,
        center={"lat": MAP_CENTER[0], "lon": MAP_CENTER[1]},
        opacity=0.7,
    )
    if hasattr(px, "choropleth_map"):
        return px.choropleth_map(
            table, map_style="carto-positron", **arguments
        )
    return px.choropleth_mapbox(
        table, mapbox_style="carto-positron", **arguments
    )


def _html_exposition(data: dict) -> str:
    payload = json.dumps(data).replace("</", "<\\/")
    return page_exposition_html(_JS_EXPO, _GEO_EPCI, payload)


def page_cartographie():
    st.subheader("Cartographie de la population synthetique")
    variables = _variables()
    variable = st.sidebar.selectbox(
        "Variable",
        list(variables),
        format_func=lambda clef: variables[clef],
    )
    echelle = st.sidebar.radio("Echelle", ["iris", "commune"], horizontal=True)
    depts = st.sidebar.multiselect(
        "Departements",
        DEPARTEMENTS,
        default=DEPARTEMENTS,
        format_func=lambda code: DEPARTEMENTS_NOMS[code],
    )
    if echelle == "commune":
        stats = load_commune_stats()
        base = _communes_4326()
        jointure = "code_commune"
    else:
        stats = load_iris_stats()
        base = _contours_4326()
        jointure = "CODE_IRIS"
    if depts:
        stats = stats[stats["departement"].isin(depts)]
        if echelle == "commune":
            base = base[base["code_commune"].str[:2].isin(depts)]
        else:
            base = base[base["departement"].isin(depts)]
    if variable not in stats.columns or stats.empty or base.empty:
        st.warning("Variable indisponible pour ce filtre.")
        return
    fusion = base.merge(
        stats[[jointure, variable]].rename(columns={variable: "value"}),
        on=jointure,
        how="inner",
    )
    fusion["value"] = fusion["value"].fillna(0)
    geojson = json.loads(fusion.to_json())
    table = fusion[[jointure, "value"]].copy()
    figure = _choroplethe(table, geojson, jointure)
    figure.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0}, height=680)
    st.plotly_chart(figure, width="stretch")
    bornes = compute_quantile_breaks(fusion["value"], n_classes=6)
    st.caption(
        "Bornes quantiles : "
        + " | ".join(f"{borne:,.1f}" for borne in bornes)
    )


def page_validation():
    st.subheader("Validation INSEE")
    validation = load_validation()
    colonnes = [
        colonne
        for colonne in validation.columns
        if colonne.startswith("ecart_") and colonne.endswith("_pct")
    ]
    if not colonnes:
        st.warning("Aucune colonne d'ecart dans la validation.")
        return
    variable = st.sidebar.selectbox("Ecart", colonnes)
    serie = validation[variable].dropna()
    st.metric("Ecart median (%)", f"{serie.median():.1f}")
    figure = px.histogram(serie, nbins=40, labels={"value": variable})
    figure.update_layout(showlegend=False, height=360)
    st.plotly_chart(figure, width="stretch")
    colonnes_table = [
        colonne
        for colonne in ("IRIS", "commune", variable)
        if colonne in validation.columns
    ]
    st.dataframe(
        validation.nlargest(15, variable)[colonnes_table],
        width="stretch",
    )


def page_analyse():
    st.subheader("Selection")
    stats = load_iris_stats()
    depts = st.sidebar.multiselect(
        "Departements",
        DEPARTEMENTS,
        default=["25"],
        format_func=lambda code: DEPARTEMENTS_NOMS[code],
    )
    filtre = stats[stats["departement"].isin(depts)] if depts else stats
    c1, c2, c3 = st.columns(3)
    c1.metric("Personnes", f"{int(filtre['nb_personnes'].sum()):,}")
    c2.metric("Menages", f"{int(filtre['nb_menages'].sum()):,}")
    c3.metric("IRIS", f"{len(filtre):,}")
    st.caption(
        "shortcut: totaux IRIS. La selection batiment reste dans l'appli Dash."
    )


def page_exposition():
    st.subheader("Exposition au dioxyde d'azote")
    st.caption(
        f"Domicile de la population synthetique, moyenne annuelle "
        f"NO2 {ANNEE} ({COUCHE}, haute definition 25 m). "
        f"Une personne est exposee si le pixel de son domicile "
        f"depasse le seuil. Valeur limite UE 2030 : "
        f"{SEUIL_UE_2030:.0f} µg/m³."
    )
    libelles = {
        10: "10 — recommandation OMS 2021",
        15: "15",
        20: "20",
        25: "25 — valeur limite UE 2030",
    }
    seuil = st.sidebar.selectbox(
        "Seuil (µg/m³)",
        list(SEUILS),
        index=0,
        format_func=lambda valeur: libelles.get(int(valeur), str(valeur)),
    )
    data = synthese(float(seuil))
    message, couleur = alerte_exposition_no2(float(seuil), data)
    if couleur == "warning":
        st.warning(message)
    else:
        st.error(message)
    components.html(_html_exposition(data), height=6200, scrolling=True)


PAGES = {
    "Exposition NO2": page_exposition,
    "Cartographie": page_cartographie,
    "Validation INSEE": page_validation,
    "Selection": page_analyse,
}

choix = st.sidebar.radio("Onglet", list(PAGES))
PAGES[choix]()
