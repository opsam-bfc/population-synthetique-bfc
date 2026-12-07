"""Point d'entree Streamlit Community Cloud.

L'appli locale reste Dash (`python app.py`). Ce fichier reprend les
quatre onglets pour `streamlit run streamlit_app.py`.
"""

import json

import plotly.express as px
import streamlit as st
from streamlit_echarts import st_echarts

from config import DEPARTEMENTS, DEPARTEMENTS_NOMS, MAP_CENTER, VARIABLES_CARTO
from services.data_loader import (
    load_commune_stats,
    load_iris_contours_gdf,
    load_iris_stats,
    load_validation,
)
from services.exposition_no2 import SEUILS, synthese
from services.geo_utils import compute_quantile_breaks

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


def _variables():
    choix = {}
    for groupe in VARIABLES_CARTO.values():
        choix.update(groupe)
    return choix


def _indice(lignes, clef):
    valeurs = [ligne[clef] for ligne in lignes]
    plafond = max(valeurs) if valeurs else 0
    if plafond <= 0:
        return [0 for _ in valeurs]
    return [round(100 * valeur / plafond, 1) for valeur in valeurs]


def _barres(lignes, titre):
    etiquettes = [
        f"{ligne['label']}  {ligne['n_expose']} / {ligne['n_region']}"
        for ligne in lignes
    ]
    return {
        "title": {
            "text": titre,
            "subtext": "Exposes dans la classe / effectif de la classe",
        },
        "legend": {"top": 48},
        "grid": {"left": 16, "right": 24, "top": 78, "bottom": 24,
                 "containLabel": True},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "xAxis": {"type": "value", "min": 0},
        "yAxis": {
            "type": "category",
            "inverse": True,
            "data": etiquettes,
            "axisLabel": {"width": 220, "overflow": "break"},
        },
        "series": [
            {
                "name": "Exposes de la classe",
                "type": "bar",
                "stack": "classe",
                "data": [ligne["n_expose"] for ligne in lignes],
                "itemStyle": {"color": "#F58518"},
            },
            {
                "name": "Reste de la classe",
                "type": "bar",
                "stack": "classe",
                "data": [
                    max(ligne["n_region"] - ligne["n_expose"], 0)
                    for ligne in lignes
                ],
                "itemStyle": {"color": "#4C78A8"},
            },
        ],
    }


def _radar(lignes, titre):
    return {
        "title": {
            "text": titre,
            "subtext": "100 = la plus grande classe de chaque courbe",
        },
        "legend": {"top": 48},
        "radar": {
            "indicator": [
                {"name": ligne["label"].replace(" · ", "\n"), "max": 100}
                for ligne in lignes
            ],
            "radius": "58%",
            "center": ["50%", "58%"],
            "splitArea": {"areaStyle": {"color": ["#ffffff", "#f4f6f8"]}},
            "axisLine": {"lineStyle": {"color": "#d0d5dd"}},
            "splitLine": {"lineStyle": {"color": "#d0d5dd"}},
        },
        "series": [
            {
                "type": "radar",
                "data": [
                    {
                        "name": "Population de la classe",
                        "value": _indice(lignes, "n_region"),
                        "itemStyle": {"color": "#4C78A8"},
                        "lineStyle": {"color": "#4C78A8"},
                        "areaStyle": {"color": "rgba(76,120,168,0.12)"},
                    },
                    {
                        "name": "Exposes de la classe",
                        "value": _indice(lignes, "n_expose"),
                        "itemStyle": {"color": "#F58518"},
                        "lineStyle": {
                            "color": "#F58518",
                            "type": "dashed",
                        },
                        "areaStyle": {"color": "rgba(245,133,24,0.16)"},
                    },
                ],
            }
        ],
    }


def _paire(lignes, titre):
    gauche, droite = st.columns([7, 5])
    with gauche:
        st_echarts(_barres(lignes, titre), height="440px")
    with droite:
        st_echarts(_radar(lignes, titre), height="440px")


def page_cartographie():
    st.subheader("Cartographie")
    variables = _variables()
    col_filtre, col_carte = st.columns([1, 3])
    with col_filtre:
        variable = st.selectbox(
            "Variable",
            list(variables),
            format_func=lambda clef: variables[clef],
        )
        echelle = st.radio("Echelle", ["iris", "commune"], horizontal=True)
        depts = st.multiselect(
            "Departements",
            DEPARTEMENTS,
            default=DEPARTEMENTS,
            format_func=lambda code: DEPARTEMENTS_NOMS[code],
        )
    contours = _contours_4326()
    if echelle == "commune":
        stats = load_commune_stats()
        base = contours.copy()
        base["code_commune"] = base["CODE_IRIS"].str[:5]
        base = base.dissolve(by="code_commune", as_index=False)
        jointure = "code_commune"
    else:
        stats = load_iris_stats()
        base = contours
        jointure = "CODE_IRIS"
    if depts:
        stats = stats[stats["departement"].isin(depts)]
        if echelle == "commune":
            base = base[base["code_commune"].str[:2].isin(depts)]
        else:
            base = base[base["departement"].isin(depts)]
    if variable not in stats.columns or stats.empty:
        st.warning("Variable indisponible pour ce filtre.")
        return
    fusion = base.merge(
        stats[[jointure, variable]].rename(columns={variable: "value"}),
        on=jointure,
        how="left",
    )
    fusion["value"] = fusion["value"].fillna(0)
    geojson = json.loads(fusion.to_json())
    figure = px.choropleth_mapbox(
        fusion,
        geojson=geojson,
        locations=jointure,
        featureidkey=f"properties.{jointure}",
        color="value",
        color_continuous_scale="YlGnBu",
        mapbox_style="carto-positron",
        zoom=6.2,
        center={"lat": MAP_CENTER[0], "lon": MAP_CENTER[1]},
        opacity=0.7,
        hover_data={jointure: True, "value": ":.1f"},
    )
    figure.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0}, height=680)
    with col_carte:
        st.plotly_chart(figure, use_container_width=True)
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
    variable = st.selectbox("Ecart", colonnes)
    serie = validation[variable].dropna()
    st.metric("Ecart median (%)", f"{serie.median():.1f}")
    figure = px.histogram(serie, nbins=40, labels={"value": variable})
    figure.update_layout(showlegend=False, height=360)
    st.plotly_chart(figure, use_container_width=True)
    st.dataframe(
        validation.nlargest(15, variable)[
            [c for c in ("IRIS", "commune", variable) if c in validation.columns]
        ],
        use_container_width=True,
    )


def page_analyse():
    st.subheader("Selection")
    stats = load_iris_stats()
    depts = st.multiselect(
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
        "shortcut: totaux IRIS, pas la selection batiment de l'appli Dash."
    )


def page_exposition():
    st.subheader("Exposition NO2")
    seuil = st.selectbox("Seuil (µg/m³)", list(SEUILS), index=len(SEUILS) - 1)
    data = synthese(float(seuil))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Population situee", f"{data['n_situee']:,}")
    c2.metric("Exposes", f"{data['n_exposee']:,}")
    part = 0 if data["n_situee"] == 0 else 100 * data["n_exposee"] / data["n_situee"]
    c3.metric("Part", f"{part:.2f} %")
    mediane = data["no2_median_exposee"]
    c4.metric(
        "Mediane exposes",
        "—" if mediane is None else f"{mediane:.1f}",
    )
    if data["n_seuil_ue"] == 0:
        st.warning("Aucun pixel au-dessus de 25 µg/m³.")
    else:
        st.error(f"{data['n_seuil_ue']:,} personnes depassent 25 µg/m³.")
    histogramme = {
        "title": {"text": "Population par classe de NO2"},
        "xAxis": {
            "type": "category",
            "data": [ligne["label"] for ligne in data["histogramme"]],
        },
        "yAxis": {"type": "value", "min": 0},
        "series": [
            {
                "type": "bar",
                "data": [ligne["n"] for ligne in data["histogramme"]],
                "itemStyle": {"color": "#4C78A8"},
                "label": {"show": True, "position": "top"},
            }
        ],
    }
    st_echarts(histogramme, height="360px")
    for clef, titre in (
        ("age", "Age"),
        ("sexe", "Sexe"),
        ("csp", "CSP"),
        ("departement", "Departement"),
    ):
        _paire(data[clef], titre)
    st.subheader("Combinaisons les plus touchees")
    st.caption("Age x sexe x CSP x departement, cellules d'au moins 300 personnes.")
    _paire(data["combinaisons"], "Combinaisons")


PAGES = {
    "Cartographie": page_cartographie,
    "Exposition NO2": page_exposition,
    "Validation INSEE": page_validation,
    "Selection": page_analyse,
}

choix = st.sidebar.radio("Onglet", list(PAGES))
PAGES[choix]()
