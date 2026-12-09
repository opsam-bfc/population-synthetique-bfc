// Graphiques ECharts de l'onglet Exposition NO2.
window.dash_clientside = Object.assign({}, window.dash_clientside, {
    exposition: {
        dessiner: function dessiner(data) {
            if (!window.echarts || !data) {
                return window.dash_clientside.no_update;
            }
            var bleu = "#4C78A8";
            var orange = "#F58518";

            function nombre(valeur) {
                return Math.round(valeur).toLocaleString("fr-FR");
            }

            function pourcent(part) {
                if (!part) {
                    return "0 %";
                }
                var decimales = part < 1 ? 2 : 1;
                return part.toFixed(decimales).replace(".", ",") + " %";
            }

            var couleursAge = [
                "#4C78A8", "#72B7B2", "#F58518",
                "#E45756", "#54A24B", "#B279A2",
            ];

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

            if (!window.__expoBarresMode) {
                window.__expoBarresMode = {
                    age: "effectif",
                    sexe: "effectif",
                    csp: "effectif",
                    combo: "effectif",
                };
            }

            function partClasse(ligne) {
                if (!ligne.n_region) {
                    return 0;
                }
                return 100 * ligne.n_expose / ligne.n_region;
            }

            function trierLignesBarres(lignes, relatif) {
                return lignes.slice().sort(function (a, b) {
                    var scoreA = relatif ? partClasse(a) : (a.n_region || 0);
                    var scoreB = relatif ? partClasse(b) : (b.n_region || 0);
                    if (scoreB !== scoreA) {
                        return scoreB - scoreA;
                    }
                    return (b.n_expose || 0) - (a.n_expose || 0);
                });
            }

            function installerBoutonBarres(elementId, clef) {
                var cible = document.getElementById(elementId);
                if (!cible) {
                    return;
                }
                var hote = cible.closest(".card-body") || cible.parentElement;
                if (!hote) {
                    return;
                }
                var idBtn = elementId + "-mode";
                var bouton = document.getElementById(idBtn);
                if (!bouton) {
                    bouton = document.createElement("button");
                    bouton.id = idBtn;
                    bouton.type = "button";
                    bouton.className = "btn btn-sm btn-outline-secondary mb-2";
                    hote.insertBefore(bouton, cible);
                }
                var relatif = window.__expoBarresMode[clef] === "relatif";
                bouton.textContent = relatif
                    ? "Voir en effectifs cumules"
                    : "Voir en % normalise";
                bouton.onclick = function () {
                    window.__expoBarresMode[clef] = relatif
                        ? "effectif"
                        : "relatif";
                    if (
                        window.__expoData
                        && window.dash_clientside.exposition.dessiner
                    ) {
                        window.dash_clientside.exposition.dessiner(
                            window.__expoData
                        );
                    }
                };
            }

            // Effectifs ou 100 % par classe : orange = exposes de la classe.
            function classes(elementId, titre, lignes, clef) {
                lignes = lignes || [];
                var relatif = window.__expoBarresMode[clef] === "relatif";
                lignes = trierLignesBarres(lignes, relatif);
                var minPctLabelDansOrange = 6;
                var graphique = init(elementId);
                if (!graphique) {
                    return;
                }
                var axeX = {
                    type: "value",
                    min: 0,
                    axisLabel: {hideOverlap: true},
                };
                if (relatif) {
                    axeX.max = 100;
                    axeX.axisLabel.formatter = "{value} %";
                }
                graphique.setOption({
                    title: {
                        text: titre,
                        subtext: relatif
                            ? "Chaque barre = 100 % de la classe"
                            : "Exposes dans la classe / effectif de la classe",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "axis",
                        axisPointer: {type: "shadow"},
                        formatter: function (params) {
                            var ligne = lignes[params[0].dataIndex];
                            return ligne.label
                                + "<br>Exposes : " + nombre(ligne.n_expose)
                                + " (" + pourcent(partClasse(ligne)) + ")"
                                + "<br>Classe entiere : "
                                + nombre(ligne.n_region);
                        },
                    },
                    legend: {top: 42},
                    grid: {
                        left: 168,
                        right: relatif ? 96 : 130,
                        top: 78,
                        bottom: 24,
                    },
                    xAxis: axeX,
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
                                if (!relatif) {
                                    return ligne.n_expose;
                                }
                                return partClasse(ligne);
                            }),
                            label: relatif
                                ? {
                                    show: true,
                                    position: "inside",
                                    align: "center",
                                    verticalAlign: "middle",
                                    fontWeight: 700,
                                    formatter: function (point) {
                                        var ligne = lignes[point.dataIndex];
                                        var part = partClasse(ligne);
                                        if (part < minPctLabelDansOrange) {
                                            return "";
                                        }
                                        return pourcent(part);
                                    },
                                    color: "#fff",
                                }
                                : {show: false},
                        },
                        {
                            name: "Reste de la classe",
                            type: "bar",
                            stack: "classe",
                            itemStyle: {color: bleu},
                            data: lignes.map(function (ligne) {
                                if (!relatif) {
                                    return Math.max(
                                        ligne.n_region - ligne.n_expose, 0
                                    );
                                }
                                return Math.max(100 - partClasse(ligne), 0);
                            }),
                            label: relatif
                                ? {
                                    show: true,
                                    position: "right",
                                    formatter: function (point) {
                                        var ligne = lignes[point.dataIndex];
                                        var part = partClasse(ligne);
                                        if (part >= minPctLabelDansOrange) {
                                            return "";
                                        }
                                        return "{e|"
                                            + pourcent(part)
                                            + "}{t| exposés}";
                                    },
                                    rich: {
                                        e: {
                                            color: orange,
                                            fontWeight: 700,
                                        },
                                        t: {color: "#334155"},
                                    },
                                }
                                : {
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
                if (!window.__expoCode) {
                    graphique.setOption({
                        title: {
                            text: "Population selon le NO2 au domicile",
                            textStyle: {fontSize: 14, fontWeight: 600},
                        },
                        graphic: [{
                            type: "text",
                            left: "center",
                            top: "middle",
                            style: {
                                text: "Cliquez sur un EPCI de la carte",
                                fill: "#0b3a4a",
                                font: "700 26px sans-serif",
                                backgroundColor: "#d1f2eb",
                                padding: [18, 28],
                                borderRadius: 10,
                                borderColor: "#18BC9C",
                                borderWidth: 2,
                            },
                        }],
                        xAxis: {show: false},
                        yAxis: {show: false},
                        series: [],
                    });
                    return;
                }
                if (!vue.n_exposee) {
                    graphique.setOption({
                        title: {
                            text: "Population selon le NO2 au domicile",
                            textStyle: {fontSize: 14, fontWeight: 600},
                        },
                        tooltip: {show: false},
                        grid: {left: 24, right: 16, top: 48, bottom: 56},
                        xAxis: {
                            type: "category",
                            data: [
                                "Pas de population exposee a ce seuil",
                            ],
                            axisLabel: {
                                color: "#495057",
                                fontSize: 13,
                                interval: 0,
                            },
                            axisTick: {show: false},
                        },
                        yAxis: {
                            type: "value",
                            min: 0,
                            max: 1,
                            show: false,
                        },
                        series: [{
                            type: "bar",
                            barWidth: "42%",
                            // Hauteur fixe : la barre signale l'absence,
                            // elle ne compte personne.
                            data: [{
                                value: 1,
                                itemStyle: {color: "#adb5bd"},
                            }],
                            label: {show: false},
                        }],
                    });
                    return;
                }
                var seuil = Number(data.seuil);
                graphique.setOption({
                    title: {
                        text: "Population selon le NO2 au domicile",
                        subtext: (vue.nom || "EPCI")
                            + " — orange : au-dessus de "
                            + seuil + " µg/m³",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    legend: {
                        top: 42,
                        data: ["Sous le seuil", "Exposes"],
                    },
                    tooltip: {
                        trigger: "axis",
                        formatter: function (params) {
                            var item = vue.histogramme[params[0].dataIndex];
                            var sous = item.n - item.n_expose;
                            return item.label + " µg/m³<br>"
                                + nombre(item.n_expose) + " exposes<br>"
                                + nombre(sous) + " sous le seuil";
                        },
                    },
                    grid: {left: 64, right: 16, top: 78, bottom: 40},
                    xAxis: {
                        type: "category",
                        name: "µg/m³",
                        data: vue.histogramme.map(function (ligne) {
                            return ligne.label;
                        }),
                    },
                    yAxis: {type: "value", name: "Personnes", min: 0},
                    series: [
                        {
                            name: "Sous le seuil",
                            type: "bar",
                            stack: "no2",
                            itemStyle: {color: bleu},
                            data: vue.histogramme.map(function (ligne) {
                                return ligne.n - ligne.n_expose;
                            }),
                        },
                        {
                            name: "Exposes",
                            type: "bar",
                            stack: "no2",
                            itemStyle: {color: orange},
                            data: vue.histogramme.map(function (ligne) {
                                return ligne.n_expose;
                            }),
                            label: {
                                show: true,
                                position: "top",
                                fontSize: 11,
                                formatter: function (point) {
                                    var ligne = vue.histogramme[
                                        point.dataIndex
                                    ];
                                    return ligne.n ? nombre(ligne.n) : "";
                                },
                            },
                        },
                    ],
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

            function demiAnneau(elementId, lignes) {
                var graphique = init(elementId);
                if (!graphique) {
                    return;
                }
                var exposes = (lignes || []).reduce(function (total, ligne) {
                    return total + (ligne.n_expose || 0);
                }, 0);
                if (!lignes || !lignes.length || !exposes) {
                    graphique.setOption({
                        title: {
                            text: "Sexe des exposes",
                            subtext: "Pas de population exposee a ce seuil",
                            left: "center",
                            textStyle: {fontSize: 14, fontWeight: 600},
                        },
                        series: [],
                    });
                    return;
                }
                var couleurs = {
                    Hommes: bleu,
                    Femmes: "#E45756",
                };
                graphique.setOption({
                    title: {
                        text: "Sexe des exposes",
                        subtext: "Part des hommes et des femmes",
                        left: "center",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "item",
                        formatter: function (point) {
                            return point.name + "<br>"
                                + nombre(point.value) + " exposes<br>"
                                + point.percent.toFixed(1).replace(".", ",")
                                + " %";
                        },
                    },
                    series: [{
                        type: "pie",
                        radius: ["36%", "66%"],
                        center: ["50%", "72%"],
                        startAngle: 180,
                        endAngle: 360,
                        data: lignes.map(function (ligne) {
                            return {
                                name: ligne.label,
                                value: ligne.n_expose,
                                itemStyle: {
                                    color: couleurs[ligne.label] || "#72B7B2",
                                },
                            };
                        }),
                        label: {
                            formatter: "{b}\n{d} %",
                            color: "#1f2a44",
                            fontSize: 12,
                            overflow: "none",
                        },
                        labelLine: {length: 10, length2: 8},
                    }],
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

            window.__expoData = data;
            var vue = data;
            if (window.__expoCode) {
                var choisi = (data.epcis || []).filter(function (fiche) {
                    return fiche.code === window.__expoCode;
                })[0];
                if (choisi) {
                    vue = choisi;
                } else {
                    window.__expoCode = "";
                }
            }

            function parNom(nom) {
                return (data.epcis || []).filter(function (fiche) {
                    return fiche.nom === nom;
                })[0];
            }

            function ecrire(elementId, valeur) {
                var noeud = document.getElementById(elementId);
                if (noeud) {
                    noeud.textContent = valeur;
                }
            }

            function majIndicateurs() {
                var situee = vue.n_situee || 0;
                var exposee = vue.n_exposee || 0;
                var part = situee ? (100 * exposee / situee) : 0;
                ecrire("expo-kpi-region", nombre(situee));
                ecrire("expo-kpi-expose", nombre(exposee));
                ecrire("expo-kpi-part", pourcent(part));
                var mediane = vue.no2_median_exposee;
                ecrire(
                    "expo-kpi-median",
                    mediane == null
                        ? "—"
                        : mediane.toFixed(1).replace(".", ",") + " µg/m³"
                );
                var titre = document.getElementById("expo-kpi-region-titre");
                if (titre) {
                    titre.textContent = window.__expoCode
                        ? "Population de l'EPCI localisee"
                        : "Population regionale localisee";
                }
            }

            function selectEpci() {
                var hote = document.getElementById("expo-choix-epci");
                if (!hote) {
                    return null;
                }
                if (hote.tagName === "SELECT") {
                    return hote;
                }
                var select = hote.querySelector("select");
                if (!select) {
                    select = document.createElement("select");
                    select.className = "form-select";
                    hote.appendChild(select);
                }
                return select;
            }

            function remplirSelect() {
                var select = selectEpci();
                if (!select) {
                    return;
                }
                var code = window.__expoCode || "";
                select.replaceChildren();
                var tous = document.createElement("option");
                tous.value = "";
                tous.textContent = "Tous les EPCI (region)";
                select.appendChild(tous);
                (data.epcis || []).slice().sort(function (a, b) {
                    return a.nom.localeCompare(b.nom, "fr");
                }).forEach(function (fiche) {
                    var option = document.createElement("option");
                    option.value = fiche.code;
                    option.textContent = fiche.nom;
                    select.appendChild(option);
                });
                select.value = code;
                select.onchange = function () {
                    window.__expoCode = select.value;
                    dessiner(window.__expoData);
                };
            }

            function maximum(clef) {
                var plafond = 0;
                (data.epcis || []).forEach(function (fiche) {
                    plafond = Math.max(plafond, fiche[clef] || 0);
                });
                return plafond > 0 ? plafond : 1;
            }

            function barresNormalisees() {
                var graphique = init("expo-barres-age");
                if (!graphique) {
                    return;
                }
                var barres = vue.barres_age;
                if (!window.__expoCode || !barres) {
                    graphique.setOption({
                        title: {
                            text: "Structure d'age",
                            subtext: "Cliquez un EPCI sur la carte",
                        },
                    }, true);
                    return;
                }
                graphique.setOption({
                    title: {
                        text: vue.nom,
                        subtext: "Chaque barre vaut 100 % de sa population",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "axis",
                        axisPointer: {type: "shadow"},
                        valueFormatter: function (valeur) {
                            return valeur + " %";
                        },
                    },
                    legend: {top: 42},
                    grid: {left: 130, right: 24, top: 78, bottom: 24},
                    xAxis: {type: "value", max: 100, axisLabel: {formatter: "{value} %"}},
                    yAxis: {
                        type: "category",
                        inverse: true,
                        data: barres.categories,
                    },
                    series: barres.series.map(function (serie, index) {
                        return {
                            name: serie.label,
                            type: "bar",
                            stack: "age",
                            data: serie.valeurs,
                            itemStyle: {
                                color: couleursAge[index % couleursAge.length],
                            },
                            label: {
                                show: true,
                                formatter: function (point) {
                                    return point.value >= 8
                                        ? Math.round(point.value) + " %"
                                        : "";
                                },
                            },
                        };
                    }),
                }, true);
            }

            var TEINTES_EXPOSEE = [
                "rgba(204, 236, 230, 0.8)",
                "rgba(102, 194, 164, 0.86)",
                "rgba(44, 162, 155, 0.9)",
                "rgba(20, 120, 168, 0.93)",
                "rgba(8, 78, 140, 0.95)",
            ];

            function piecesExposees() {
                var max = maximum("part_exposee");
                var pieces = [{
                    lte: 0,
                    color: "rgba(255, 255, 255, 0.12)",
                    label: "0 %",
                }];
                TEINTES_EXPOSEE.forEach(function (couleur, indice) {
                    var bas = max * indice / TEINTES_EXPOSEE.length;
                    var haut = max * (indice + 1) / TEINTES_EXPOSEE.length;
                    var piece = {color: couleur, gt: bas};
                    if (indice === TEINTES_EXPOSEE.length - 1) {
                        piece.label = "> "
                            + bas.toFixed(2).replace(".", ",") + " %";
                    } else {
                        piece.lte = haut;
                        piece.label = haut.toFixed(2).replace(".", ",")
                            + " %";
                    }
                    pieces.push(piece);
                });
                return pieces;
            }

            function teinteExposee(part) {
                var retenue = "rgba(255, 255, 255, 0.12)";
                piecesExposees().forEach(function (piece) {
                    var sousPlafond = piece.lte == null || part <= piece.lte;
                    var auDessus = piece.gt == null || part > piece.gt;
                    if (sousPlafond && auDessus) {
                        retenue = piece.color;
                    }
                });
                return retenue;
            }

            function carteExposee() {
                var graphique = init("expo-carte-part");
                if (!graphique || !echarts.getMap("EPCI_BFC")) {
                    return;
                }
                graphique.setOption({
                    backgroundColor: "transparent",
                    title: {
                        text: "Part exposee par EPCI",
                        subtext: "Exposes / population totale",
                        left: 16,
                        top: 8,
                        textStyle: {
                            fontSize: 16,
                            fontWeight: 700,
                            color: "#1d2939",
                        },
                        subtextStyle: {color: "#475467", fontSize: 12},
                    },
                    graphic: [{
                        type: "text",
                        right: 8,
                        bottom: 4,
                        style: {
                            text: "© IGN © Géoplateforme",
                            fill: "#667085",
                            font: "11px sans-serif",
                        },
                    }],
                    tooltip: {
                        backgroundColor: "rgba(255,255,255,0.96)",
                        borderColor: "#d0d5dd",
                        textStyle: {color: "#1d2939"},
                        formatter: function (point) {
                            var fiche = parNom(point.name);
                            if (!fiche) {
                                return point.name;
                            }
                            return fiche.nom
                                + "<br>" + pourcent(fiche.part_exposee)
                                + "<br>" + nombre(fiche.n_exposee)
                                + " / " + nombre(fiche.n_personnes);
                        },
                    },
                    visualMap: {
                        type: "piecewise",
                        selectedMode: false,
                        seriesIndex: 1,
                        pieces: piecesExposees(),
                        left: 16,
                        bottom: 28,
                        itemWidth: 16,
                        itemHeight: 12,
                        textStyle: {fontSize: 11, color: "#344054"},
                    },
                    geo: {
                        map: "EPCI_BFC",
                        roam: true,
                        layoutCenter: ["50%", "50%"],
                        layoutSize: "92%",
                        silent: false,
                        itemStyle: {
                            areaColor: "rgba(255,255,255,0.08)",
                            borderWidth: 0,
                        },
                        emphasis: {disabled: true},
                    },
                    series: [{
                        id: "fond-exposee",
                        type: "custom",
                        coordinateSystem: "geo",
                        silent: true,
                        zlevel: -1,
                        data: tuilesFond(),
                        renderItem: renduTuile,
                    }, {
                        id: "exposee",
                        type: "map",
                        map: "EPCI_BFC",
                        geoIndex: 0,
                        nameProperty: "name",
                        itemStyle: {borderWidth: 0},
                        emphasis: {
                            itemStyle: {borderWidth: 0},
                        },
                        data: (data.epcis || []).map(function (fiche) {
                            return {
                                name: fiche.nom,
                                value: fiche.part_exposee,
                                itemStyle: {
                                    color: teinteExposee(fiche.part_exposee),
                                    borderWidth: 0,
                                },
                            };
                        }),
                    }],
                });
                graphique.off("click");
                graphique.on("click", function (point) {
                    var zone = point.componentType === "geo"
                        || point.seriesType === "map";
                    if (!zone || !point.name) {
                        return;
                    }
                    var fiche = parNom(point.name);
                    if (!fiche || window.__expoClic === fiche.code) {
                        return;
                    }
                    window.__expoClic = fiche.code;
                    setTimeout(function () {
                        window.__expoClic = "";
                    }, 80);
                    window.__expoCode = window.__expoCode === fiche.code
                        ? ""
                        : fiche.code;
                    dessiner(window.__expoData);
                });
            }

            function garder(elementId) {
                var el = document.getElementById(elementId);
                if (!el) {
                    return null;
                }
                return echarts.getInstanceByDom(el) || echarts.init(el);
            }

            var TEINTES_SENSIBLE = [
                "rgba(255, 244, 204, 0.78)",
                "rgba(255, 214, 102, 0.84)",
                "rgba(255, 173, 31, 0.88)",
                "rgba(247, 127, 0, 0.92)",
                "rgba(214, 72, 0, 0.94)",
            ];

            function piecesSensibles() {
                var max = maximum("part_sensible");
                var pieces = [{
                    lte: 0,
                    color: "rgba(255, 255, 255, 0.28)",
                    label: "0 %",
                }];
                TEINTES_SENSIBLE.forEach(function (couleur, indice) {
                    var bas = max * indice / TEINTES_SENSIBLE.length;
                    var haut = max * (indice + 1) / TEINTES_SENSIBLE.length;
                    var piece = {color: couleur, gt: bas};
                    if (indice === TEINTES_SENSIBLE.length - 1) {
                        piece.label = "> "
                            + bas.toFixed(2).replace(".", ",") + " %";
                    } else {
                        piece.lte = haut;
                        piece.label = haut.toFixed(2).replace(".", ",")
                            + " %";
                    }
                    pieces.push(piece);
                });
                return pieces;
            }

            function teinteSensible(part) {
                var retenue = "rgba(255, 255, 255, 0.28)";
                piecesSensibles().forEach(function (piece) {
                    var sousPlafond = piece.lte == null || part <= piece.lte;
                    var auDessus = piece.gt == null || part > piece.gt;
                    if (sousPlafond && auDessus) {
                        retenue = piece.color;
                    }
                });
                return retenue;
            }

            function tuilesFond() {
                if (window.__expoTuiles) {
                    return window.__expoTuiles;
                }
                var geo = echarts.getMap("EPCI_BFC").geoJSON;
                var ouest = Infinity;
                var est = -Infinity;
                var sud = Infinity;
                var nord = -Infinity;

                function visiter(coords) {
                    if (typeof coords[0] === "number") {
                        ouest = Math.min(ouest, coords[0]);
                        est = Math.max(est, coords[0]);
                        sud = Math.min(sud, coords[1]);
                        nord = Math.max(nord, coords[1]);
                        return;
                    }
                    coords.forEach(visiter);
                }
                geo.features.forEach(function (feature) {
                    visiter(feature.geometry.coordinates);
                });
                var zoom = 9;
                var taille = Math.pow(2, zoom);

                function xTuile(lon) {
                    return Math.floor((lon + 180) / 360 * taille);
                }
                function yTuile(lat) {
                    var rad = lat * Math.PI / 180;
                    var y = Math.log(Math.tan(rad) + 1 / Math.cos(rad));
                    return Math.floor((1 - y / Math.PI) / 2 * taille);
                }
                function lonTuile(x) {
                    return x / taille * 360 - 180;
                }
                function latTuile(y) {
                    var t = Math.PI - 2 * Math.PI * y / taille;
                    return 180 / Math.PI * Math.atan(
                        0.5 * (Math.exp(t) - Math.exp(-t))
                    );
                }
                var tuiles = [];
                var xMin = xTuile(ouest);
                var xMax = xTuile(est);
                var yMin = yTuile(nord);
                var yMax = yTuile(sud);
                var x;
                var y;
                for (x = xMin; x <= xMax; x += 1) {
                    for (y = yMin; y <= yMax; y += 1) {
                        tuiles.push({
                            value: [
                                lonTuile(x),
                                latTuile(y + 1),
                                lonTuile(x + 1),
                                latTuile(y),
                            ],
                            url: "https://data.geopf.fr/wmts"
                                + "?SERVICE=WMTS&REQUEST=GetTile"
                                + "&VERSION=1.0.0"
                                + "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2"
                                + "&STYLE=normal&FORMAT=image/png"
                                + "&TILEMATRIXSET=PM&TILEMATRIX=" + zoom
                                + "&TILEROW=" + y
                                + "&TILECOL=" + x,
                        });
                    }
                }
                window.__expoTuiles = tuiles;
                return tuiles;
            }

            function renduTuile(params, api) {
                var tuile = window.__expoTuiles[params.dataIndex];
                var sudOuest = api.coord([api.value(0), api.value(1)]);
                var nordEst = api.coord([api.value(2), api.value(3)]);
                return {
                    type: "image",
                    style: {
                        image: tuile.url,
                        x: Math.min(sudOuest[0], nordEst[0]),
                        y: Math.min(sudOuest[1], nordEst[1]),
                        width: Math.abs(nordEst[0] - sudOuest[0]),
                        height: Math.abs(nordEst[1] - sudOuest[1]),
                    },
                };
            }

            function carteSensible() {
                // Pas de dispose : universalTransition morph les polygones
                // vers les barres seulement si l'instance reste la meme.
                var graphique = garder("expo-carte-sensible");
                if (!graphique || !echarts.getMap("EPCI_BFC")) {
                    return;
                }
                var enBarres = window.__expoMorph === "barres";
                var bouton = document.getElementById("expo-morph");
                if (bouton) {
                    bouton.textContent = enBarres
                        ? "Revenir a la carte"
                        : "Voir les effectifs exposes";
                }
                var transition = true;
                var fusion = {
                    replaceMerge: [
                        "series", "xAxis", "yAxis",
                        "visualMap", "geo", "graphic",
                    ],
                };
                if (!enBarres) {
                    graphique.setOption({
                        backgroundColor: "transparent",
                        animationDurationUpdate: 2000,
                        animationEasingUpdate: "cubicInOut",
                        title: {
                            text: "Populations sensibles",
                            subtext: "Sensibles exposes / sensibles de l'EPCI",
                            textStyle: {fontSize: 14, fontWeight: 600},
                        },
                        graphic: [{
                            type: "text",
                            right: 8,
                            bottom: 4,
                            style: {
                                text: "© IGN © Géoplateforme",
                                fill: "#667085",
                                font: "11px sans-serif",
                            },
                        }],
                        tooltip: {
                            formatter: function (point) {
                                var fiche = parNom(point.name);
                                if (!fiche) {
                                    return point.name;
                                }
                                return fiche.nom
                                    + "<br>" + pourcent(fiche.part_sensible)
                                    + "<br>" + nombre(fiche.n_sensible_expose)
                                    + " exposes / "
                                    + nombre(fiche.n_sensible);
                            },
                        },
                        visualMap: {
                            type: "piecewise",
                            selectedMode: false,
                            seriesIndex: 1,
                            pieces: piecesSensibles(),
                            left: 16,
                            bottom: 28,
                            itemWidth: 16,
                            itemHeight: 12,
                            textStyle: {fontSize: 11},
                        },
                        geo: {
                            map: "EPCI_BFC",
                            roam: true,
                            layoutCenter: ["50%", "50%"],
                            layoutSize: "92%",
                            silent: true,
                            itemStyle: {
                                areaColor: "#e7eef2",
                                borderColor: "transparent",
                            },
                            emphasis: {disabled: true},
                        },
                        series: [{
                            id: "fond",
                            type: "custom",
                            coordinateSystem: "geo",
                            silent: true,
                            zlevel: -1,
                            data: tuilesFond(),
                            renderItem: renduTuile,
                        }, {
                            id: "sensibles",
                            type: "map",
                            map: "EPCI_BFC",
                            geoIndex: 0,
                            universalTransition: transition,
                            animationDurationUpdate: 2000,
                            animationEasingUpdate: "cubicInOut",
                            itemStyle: {
                                borderColor: "#0f172a",
                                borderWidth: 1.4,
                            },
                            data: (data.epcis || []).map(function (fiche) {
                                return {
                                    id: fiche.code,
                                    name: fiche.nom,
                                    value: fiche.part_sensible,
                                    itemStyle: {
                                        color: teinteSensible(
                                            fiche.part_sensible
                                        ),
                                        borderColor: "#0f172a",
                                        borderWidth: 1.4,
                                    },
                                };
                            }),
                        }],
                    }, fusion);
                } else {
                var top = data.classement_sensible || [];
                graphique.setOption({
                    backgroundColor: "#ffffff",
                    animationDurationUpdate: 2000,
                    animationEasingUpdate: "cubicInOut",
                    title: {
                        text: top.length
                            + " EPCI, sensibles exposes",
                        subtext: "0-14 ans et 75 ans et plus au-dessus du seuil",
                        textStyle: {fontSize: 14, fontWeight: 600},
                    },
                    tooltip: {
                        trigger: "axis",
                        formatter: function (points) {
                            var fiche = parNom(points[0].name);
                            if (!fiche) {
                                return points[0].name;
                            }
                            return fiche.nom
                                + "<br>" + nombre(fiche.n_sensible_expose)
                                + " exposes"
                                + "<br>" + pourcent(fiche.part_sensible);
                        },
                    },
                    grid: {left: 200, right: 80, top: 70, bottom: 24},
                    xAxis: {type: "value", min: 0},
                    yAxis: {
                        type: "category",
                        inverse: true,
                        data: top.map(function (fiche) {
                            return fiche.nom;
                        }),
                        axisLabel: {width: 180, overflow: "break"},
                    },
                    series: [{
                        id: "sensibles",
                        type: "bar",
                        universalTransition: transition,
                        animationDurationUpdate: 2000,
                        animationEasingUpdate: "cubicInOut",
                        data: top.map(function (fiche) {
                            return {
                                id: fiche.code,
                                name: fiche.nom,
                                value: fiche.n_sensible_expose,
                                itemStyle: {
                                    color: teinteSensible(fiche.part_sensible),
                                },
                            };
                        }),
                        label: {
                            show: true,
                            position: "right",
                            formatter: function (point) {
                                return nombre(point.value);
                            },
                        },
                    }],
                }, fusion);
                }
                window.__expoBasculerSensible = function () {
                    window.__expoMorph = window.__expoMorph === "barres"
                        ? "carte"
                        : "barres";
                    carteSensible();
                };
                if (bouton) {
                    bouton.onclick = window.__expoBasculerSensible;
                }
                if (window.__expoMorphAuto) {
                    clearInterval(window.__expoMorphAuto);
                }
                window.__expoMorphAuto = setInterval(function () {
                    if (window.__expoBasculerSensible) {
                        window.__expoBasculerSensible();
                    }
                }, 4000);
            }

            function avecCarte(suite) {
                if (echarts.getMap("EPCI_BFC")) {
                    suite();
                    return;
                }
                function enregistrer(geo) {
                    echarts.registerMap("EPCI_BFC", geo);
                    suite();
                }
                if (window.EPCI_GEOJSON) {
                    enregistrer(window.EPCI_GEOJSON);
                    return;
                }
                fetch("/assets/epci_bfc.geojson")
                    .then(function (reponse) { return reponse.json(); })
                    .then(enregistrer);
            }

            majIndicateurs();
            remplirSelect();
            histogramme();
            classes("expo-age", "Age", vue.age, "age");
            installerBoutonBarres("expo-age", "age");
            radar("expo-age-radar", "Age", vue.age);
            classes("expo-sexe", "Sexe", vue.sexe, "sexe");
            installerBoutonBarres("expo-sexe", "sexe");
            demiAnneau("expo-sexe-radar", vue.sexe);
            classes("expo-csp", "CSP et situation", vue.csp, "csp");
            installerBoutonBarres("expo-csp", "csp");
            radar("expo-csp-radar", "CSP et situation", vue.csp);
            classes(
                "expo-combo",
                "Combinaisons",
                vue.combinaisons || [],
                "combo"
            );
            installerBoutonBarres("expo-combo", "combo");
            radar(
                "expo-combo-radar",
                "Profils les plus touches",
                vue.combinaisons || []
            );
            barresNormalisees();
            avecCarte(function () {
                carteExposee();
                carteSensible();
            });

            if (!window.__expoResize) {
                window.addEventListener("resize", function () {
                    [
                        "expo-hist", "expo-carte-part", "expo-barres-age",
                        "expo-carte-sensible",
                        "expo-age", "expo-age-radar",
                        "expo-sexe", "expo-sexe-radar",
                        "expo-csp", "expo-csp-radar",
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
