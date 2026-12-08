"""Corps HTML de l'onglet exposition pour embarquement Streamlit.

Repere les memes ids que dash_pages/exposition_no2.py pour
assets/exposition_no2.js.
"""

from __future__ import annotations


def _kpi(card_id: str, titre: str, icone: str, titre_id: str | None) -> str:
    tid = titre_id or f"{card_id}-titre"
    return f"""
    <div class="col-md-3 mb-3">
      <div class="card shadow-sm h-100">
        <div class="card-body py-2">
          <div class="text-muted small">
            <i class="bi {icone} me-2 text-primary"></i>
            <span id="{tid}">{titre}</span>
          </div>
          <h3 class="mb-0 mt-1 fw-bold" id="{card_id}">—</h3>
        </div>
      </div>
    </div>
    """


def _carte(element_id: str, hauteur: str) -> str:
    return f"""
    <div class="card shadow-sm mb-3">
      <div class="card-body p-2">
        <div id="{element_id}" style="height:{hauteur};width:100%;"></div>
      </div>
    </div>
    """


def _paire(identifiant: str, hauteur: str, hauteur_radar: str) -> str:
    return f"""
    <div class="row g-3 mb-2">
      <div class="col-md-7">{_carte(identifiant, hauteur)}</div>
      <div class="col-md-5">{_carte(identifiant + "-radar", hauteur_radar)}</div>
    </div>
    """


def entete_exposition(
    annee: int,
    couche: str,
    seuil_ue: float,
) -> str:
    """Bloc titre / alerte / seuil comme sur la page Dash."""
    return f"""
    <h5 class="mb-2">Exposition au dioxyde d'azote</h5>
    <p class="text-muted small">
      Domicile de la population synthetique, moyenne annuelle
      NO2 {annee} ({couche}, haute definition 25 m).
      Une personne est exposee si le pixel de son domicile
      depasse le seuil choisi. La valeur limite UE 2030 est
      {seuil_ue:.0f} µg/m³.
    </p>
    <div id="expo-alerte" class="alert alert-warning py-2" role="alert"></div>
    <div class="row mb-3">
      <div class="col-md-4">
        <label for="expo-seuil" class="fw-bold small">Seuil (µg/m³)</label>
        <select id="expo-seuil" class="form-select">
          <option value="10">10 — recommandation OMS 2021</option>
          <option value="15">15</option>
          <option value="20">20</option>
          <option value="25">25 — valeur limite UE 2030</option>
        </select>
      </div>
    </div>
    """


def corps_exposition_no2() -> str:
    """Graphiques et cartes (meme ordre que Dash)."""
    kpis = "".join(
        [
            _kpi(
                "expo-kpi-region",
                "Population regionale localisee",
                "bi-people",
                "expo-kpi-region-titre",
            ),
            _kpi(
                "expo-kpi-expose",
                "Population exposee",
                "bi-exclamation-triangle",
                None,
            ),
            _kpi("expo-kpi-part", "Part exposee", "bi-percent", None),
            _kpi(
                "expo-kpi-median",
                "NO2 median des exposes",
                "bi-speedometer",
                None,
            ),
        ]
    )
    return f"""
    <div class="container-fluid px-0">
      <div class="row g-3 mb-2">{kpis}</div>
      <label class="fw-bold small">EPCI</label>
      <div id="expo-choix-epci" class="mb-3"></div>
      <h5 class="mt-2">Part de la population exposee</h5>
      <p class="text-muted small mb-2">
        Exposes / population totale de l'EPCI.
      </p>
      <div class="alert alert-info fw-semibold mb-3" role="alert">
        Cliquez sur un EPCI de la carte pour afficher les graphiques
        de ce territoire.
      </div>
      {_carte("expo-carte-part", "640px")}
      {_carte("expo-barres-age", "440px")}
      <h5>Populations sensibles</h5>
      <p class="text-muted small">
        Carte : sensibles exposes / sensibles de l'EPCI.
        Barres : nombre de sensibles exposes.
      </p>
      <button
        type="button"
        id="expo-morph"
        class="btn btn-sm btn-outline-secondary mb-2"
      >
        Voir les effectifs exposes
      </button>
      {_carte("expo-carte-sensible", "860px")}
      {_carte("expo-hist", "420px")}
      {_paire("expo-age", "420px", "440px")}
      {_paire("expo-sexe", "420px", "440px")}
      {_paire("expo-csp", "420px", "440px")}
      <h5 class="mt-2">Combinaisons les plus touchees</h5>
      <p class="text-muted small">
        Age, sexe, CSP et departement croises. Cellules d'au moins
        300 personnes. Le taux est celui de la combinaison,
        pas sa part dans la population exposee.
      </p>
      {_paire("expo-combo", "520px", "520px")}
    </div>
    """


def page_exposition_html(
    js_expo: str,
    geo_epci: str,
    seuils_json: str,
    alertes_json: str,
    css_dashboard: str,
    annee: int,
    couche: str,
    seuil_ue: float,
) -> str:
    """Document complet pour streamlit.components.v1.html."""
    return f"""
    <!DOCTYPE html>
    <html lang="fr">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <link
        href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
        rel="stylesheet"
      >
      <link
        href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css"
        rel="stylesheet"
      >
      <script src="https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"></script>
      <style>
        {css_dashboard}
        .Select-control {{ display: none; }}
      </style>
    </head>
    <body>
      {entete_exposition(annee, couche, seuil_ue)}
      {corps_exposition_no2()}
      <script type="application/json" id="epci-geojson">{geo_epci}</script>
      <script>
        window.dash_clientside = {{no_update: null}};
        window.EPCI_GEOJSON = JSON.parse(
          document.getElementById("epci-geojson").textContent
        );
        window.__expoSeuils = {seuils_json};
        window.__expoAlertes = {alertes_json};
        {js_expo}
        function expoMajAlerte(clef) {{
          var bloc = document.getElementById("expo-alerte");
          if (!bloc) {{
            return;
          }}
          var alerte = window.__expoAlertes[clef];
          if (!alerte) {{
            return;
          }}
          bloc.textContent = alerte.message;
          bloc.className = "alert alert-" + alerte.color + " py-2";
        }}
        function expoChangerSeuil(clef) {{
          var donnees = window.__expoSeuils[clef];
          if (!donnees) {{
            return;
          }}
          expoMajAlerte(clef);
          window.dash_clientside.exposition.dessiner(donnees);
        }}
        var selectSeuil = document.getElementById("expo-seuil");
        if (selectSeuil) {{
          selectSeuil.addEventListener("change", function () {{
            expoChangerSeuil(selectSeuil.value);
          }});
          selectSeuil.value = "10";
        }}
        expoChangerSeuil("10");
      </script>
    </body>
    </html>
    """