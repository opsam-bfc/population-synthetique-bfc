"""Point d'entree Streamlit Community Cloud.

Les graphiques NO2 sont ceux de assets/exposition_no2.js, les memes
que l'appli Dash locale. Les pages Dash vivent dans dash_pages/.
"""

import json
from pathlib import Path

import plotly.express as px
import streamlit as st

from config import DEPARTEMENTS, DEPARTEMENTS_NOMS, MAP_CENTER, VARIABLES_CARTO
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
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <script src="https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"></script>
      <style>
        body {{ margin: 0; background: #fff; }}
        .ligne {{ display: flex; gap: 12px; margin-bottom: 12px; }}
        .carte {{
          background: #fff; border: 1px solid #e9ecef;
          border-radius: 8px; box-shadow: 0 1px 2px rgba(0,0,0,.05);
          padding: 8px;
        }}
        .barres {{ flex: 7; height: 440px; }}
        .radar {{ flex: 5; height: 460px; }}
        #expo-hist {{ height: 360px; }}
        #expo-carte-part {{ height: 640px; }}
        #expo-carte-sensible {{ height: 860px; }}
        #expo-barres-age {{ height: 440px; }}
        select, button {{ font: 14px sans-serif; }}
        #expo-choix-epci {{ width: 100%; max-width: 520px; margin-bottom: 12px; }}
        .kpis {{ display: flex; gap: 24px; margin: 8px 0 12px; }}
        .kpis strong {{ font-size: 1.4rem; }}
        .combo .barres, .combo .radar {{ height: 520px; }}
        h3 {{
          font: 600 16px sans-serif; color: #212529;
          margin: 8px 0;
        }}
      </style>
    </head>
    <body>
      <label>EPCI</label><br>
      <select id="expo-choix-epci"></select>
      <div class="kpis">
        <div>Population localisee<br><strong id="expo-kpi-region">—</strong></div>
        <div>Exposes<br><strong id="expo-kpi-expose">—</strong></div>
        <div>Part<br><strong id="expo-kpi-part">—</strong></div>
        <div>Mediane exposes<br><strong id="expo-kpi-median">—</strong></div>
      </div>
      <div id="expo-carte-part" class="carte"></div>
      <div id="expo-barres-age" class="carte"></div>
      <button id="expo-morph" type="button">Voir les 30 premiers effectifs</button>
      <div id="expo-carte-sensible" class="carte"></div>
      <div id="expo-hist" class="carte"></div>
      <div class="ligne">
        <div id="expo-age" class="carte barres"></div>
        <div id="expo-age-radar" class="carte radar"></div>
      </div>
      <div class="ligne">
        <div id="expo-sexe" class="carte barres"></div>
        <div id="expo-sexe-radar" class="carte radar"></div>
      </div>
      <div class="ligne">
        <div id="expo-csp" class="carte barres"></div>
        <div id="expo-csp-radar" class="carte radar"></div>
      </div>
      <h3>Combinaisons les plus touchees</h3>
      <div class="ligne combo">
        <div id="expo-combo" class="carte barres"></div>
        <div id="expo-combo-radar" class="carte radar"></div>
      </div>
      <script type="application/json" id="epci-geojson">{_GEO_EPCI}</script>
      <script>
        window.dash_clientside = {{no_update: null}};
        window.EPCI_GEOJSON = JSON.parse(
          document.getElementById("epci-geojson").textContent
        );
        {_JS_EXPO}
        window.dash_clientside.exposition.dessiner({payload});
      </script>
    </body>
    </html>
    """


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

    def _entier(valeur: int) -> str:
        return f"{int(valeur):,}".replace(",", " ")

    if data["n_exposee"] == 0:
        st.warning(
            f"Aucune personne ne depasse {float(seuil):.0f} µg/m³."
        )
    else:
        st.error(
            f"{_entier(data['n_exposee'])} personnes "
            f"depassent {float(seuil):.0f} µg/m³."
        )
    st.caption(
        "Age x sexe x CSP x departement, cellules d'au moins 300 personnes."
    )
    st.iframe(_html_exposition(data), height=5600)


PAGES = {
    "Exposition NO2": page_exposition,
    "Cartographie": page_cartographie,
    "Validation INSEE": page_validation,
    "Selection": page_analyse,
}

choix = st.sidebar.radio("Onglet", list(PAGES))
PAGES[choix]()
