// Graphiques ECharts de l'onglet Exposition NO2.
window.dash_clientside = Object.assign({}, window.dash_clientside, {
    exposition: {
        dessiner: function (data) {
            if (!window.echarts || !data) {
                return window.dash_clientside.no_update;
            }
            var bleu = "#4C78A8";
            var orange = "#F58518";

            function nombre(valeur) {
                return Math.round(valeur).toLocaleString("fr-FR");
            }

            function init(elementId) {
                var el = document.getElementById(elementId);
                if (!el) {
                    return null;
                }
                var existant = echarts.getInstanceByDom(el);
                if (existant) {
                    existant.dispose();
                }
                return echarts.init(el);
            }

            // Une barre = l'effectif de la classe. Le troncon orange = les
            // exposes de cette meme classe, pas une part du total regional.
            function classes(elementId, titre, lignes) {
                var graphique = init(elementId);
                if (!graphique) {
                    return;
                }
                graphique.setOption({
                    title: {
                        text: titre,
                        subtext: "Exposes dans la classe / effectif de la classe",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "axis",
                        axisPointer: {type: "shadow"},
                        formatter: function (params) {
                            var ligne = lignes[params[0].dataIndex];
                            return ligne.label
                                + "<br>Exposes : " + nombre(ligne.n_expose)
                                + "<br>Classe entiere : "
                                + nombre(ligne.n_region);
                        },
                    },
                    legend: {top: 42},
                    grid: {left: 168, right: 130, top: 78, bottom: 24},
                    xAxis: {
                        type: "value",
                        min: 0,
                        axisLabel: {hideOverlap: true},
                    },
                    yAxis: {
                        type: "category",
                        inverse: true,
                        axisLabel: {
                            width: 150,
                            overflow: "break",
                            lineHeight: 14,
                        },
                        data: lignes.map(function (ligne) {
                            return ligne.label;
                        }),
                    },
                    series: [
                        {
                            name: "Exposes de la classe",
                            type: "bar",
                            stack: "classe",
                            itemStyle: {color: orange},
                            data: lignes.map(function (ligne) {
                                return ligne.n_expose;
                            }),
                        },
                        {
                            name: "Reste de la classe",
                            type: "bar",
                            stack: "classe",
                            itemStyle: {color: bleu},
                            data: lignes.map(function (ligne) {
                                return Math.max(
                                    ligne.n_region - ligne.n_expose, 0
                                );
                            }),
                            label: {
                                show: true,
                                position: "right",
                                formatter: function (point) {
                                    var ligne = lignes[point.dataIndex];
                                    return "{e|" + nombre(ligne.n_expose)
                                        + "}{t| / "
                                        + nombre(ligne.n_region) + "}";
                                },
                                rich: {
                                    e: {
                                        color: orange,
                                        fontWeight: 700,
                                    },
                                    t: {color: "#334155"},
                                },
                            },
                        },
                    ],
                });
            }

            function histogramme() {
                var graphique = init("expo-hist");
                if (!graphique) {
                    return;
                }
                var marque = data.histogramme.map(function (item) {
                    var plancher = item.label.startsWith("≥")
                        ? 25
                        : parseFloat(item.label.split("-")[0]);
                    return plancher === data.seuil;
                });
                graphique.setOption({
                    title: {
                        text: "Population selon le NO2 au domicile",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "axis",
                        formatter: function (params) {
                            var item = data.histogramme[params[0].dataIndex];
                            return item.label + " µg/m³<br>"
                                + nombre(item.n) + " personnes";
                        },
                    },
                    grid: {left: 64, right: 16, top: 48, bottom: 40},
                    xAxis: {
                        type: "category",
                        name: "µg/m³",
                        data: data.histogramme.map(function (ligne) {
                            return ligne.label;
                        }),
                    },
                    yAxis: {type: "value", name: "Personnes", min: 0},
                    series: [{
                        type: "bar",
                        label: {
                            show: true,
                            position: "top",
                            fontSize: 11,
                            formatter: function (point) {
                                return nombre(point.value);
                            },
                        },
                        data: data.histogramme.map(function (ligne, index) {
                            return {
                                value: ligne.n,
                                itemStyle: {
                                    color: marque[index] ? orange : bleu,
                                },
                            };
                        }),
                    }],
                });
            }

            function indice(lignes, clef) {
                var maximum = 0;
                lignes.forEach(function (ligne) {
                    maximum = Math.max(maximum, ligne[clef] || 0);
                });
                return lignes.map(function (ligne) {
                    if (maximum <= 0) {
                        return 0;
                    }
                    return Math.round(1000 * ligne[clef] / maximum) / 10;
                });
            }

            function radar(elementId, titre, lignes) {
                var graphique = init(elementId);
                if (!graphique || !lignes || !lignes.length) {
                    return;
                }
                graphique.setOption({
                    color: [bleu, orange],
                    title: {
                        text: titre,
                        subtext: "100 = la plus grande classe de chaque courbe",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    legend: {top: 42},
                    tooltip: {
                        trigger: "item",
                        formatter: function (point) {
                            var detail = lignes.map(function (ligne) {
                                return ligne.label + " : "
                                    + nombre(ligne.n_expose) + " exposes / "
                                    + nombre(ligne.n_region);
                            });
                            return point.name + "<br>" + detail.join("<br>");
                        },
                    },
                    radar: {
                        indicator: lignes.map(function (ligne) {
                            return {name: ligne.label, max: 100};
                        }),
                        center: ["50%", "58%"],
                        radius: "58%",
                        splitNumber: 4,
                        axisName: {
                            color: "#1f2a44",
                            formatter: function (valeur) {
                                return String(valeur).replace(/ · /g, "\n");
                            },
                        },
                        splitArea: {
                            areaStyle: {color: ["#ffffff", "#f4f6f8"]},
                        },
                        axisLine: {lineStyle: {color: "#d0d5dd"}},
                        splitLine: {lineStyle: {color: "#d0d5dd"}},
                    },
                    series: [{
                        type: "radar",
                        emphasis: {lineStyle: {width: 3}},
                        data: [
                            {
                                name: "Population de la classe",
                                value: indice(lignes, "n_region"),
                                symbol: "circle",
                                symbolSize: 6,
                                lineStyle: {width: 2},
                                areaStyle: {color: "rgba(76, 120, 168, 0.12)"},
                            },
                            {
                                name: "Exposes de la classe",
                                value: indice(lignes, "n_expose"),
                                symbol: "rect",
                                symbolSize: 6,
                                lineStyle: {width: 2, type: "dashed"},
                                areaStyle: {color: "rgba(245, 133, 24, 0.16)"},
                            },
                        ],
                    }],
                });
            }

            histogramme();
            classes("expo-age", "Age", data.age);
            radar("expo-age-radar", "Age", data.age);
            classes("expo-sexe", "Sexe", data.sexe);
            radar("expo-sexe-radar", "Sexe", data.sexe);
            classes("expo-csp", "Categorie socio-professionnelle", data.csp);
            radar("expo-csp-radar", "CSP", data.csp);
            classes("expo-dept", "Departement", data.departement);
            radar("expo-dept-radar", "Departement", data.departement);
            classes(
                "expo-combo",
                "Combinaisons",
                data.combinaisons || []
            );
            radar(
                "expo-combo-radar",
                "Profils les plus touches",
                data.combinaisons || []
            );

            if (!window.__expoResize) {
                window.addEventListener("resize", function () {
                    [
                        "expo-hist", "expo-age", "expo-age-radar",
                        "expo-sexe", "expo-sexe-radar",
                        "expo-csp", "expo-csp-radar",
                        "expo-dept", "expo-dept-radar",
                        "expo-combo", "expo-combo-radar",
                    ].forEach(function (id) {
                        var noeud = document.getElementById(id);
                        if (!noeud) {
                            return;
                        }
                        var trace = echarts.getInstanceByDom(noeud);
                        if (trace) {
                            trace.resize();
                        }
                    });
                });
                window.__expoResize = true;
            }
            return window.dash_clientside.no_update;
        },
    },
});
