window.popsynth = Object.assign({}, window.popsynth, {
    choropleth_style: function(feature, context) {
        var hideout = context.hideout;
        var classes = hideout.classes;
        var colorscale = hideout.colorscale;
        var baseStyle = hideout.baseStyle;
        var colorProp = hideout.colorProp;
        var value = feature.properties[colorProp];
        var idx = 0;
        for (var i = 0; i < classes.length; i++) {
            if (value >= classes[i]) idx = i;
        }
        var style = Object.assign({}, baseStyle);
        style.fillColor = colorscale[Math.min(idx, colorscale.length - 1)];
        return style;
    },

    choropleth_tooltip: function(feature, layer) {
        var p = feature.properties;
        var code = p.CODE_IRIS || p.code_commune || '';
        var val = (p.value !== undefined && p.value !== null) ? p.value.toFixed(1) : '-';
        var pop = (p.population !== undefined) ? Math.round(p.population).toLocaleString('fr-FR') : '-';
        layer.bindTooltip(code + '<br>Valeur: ' + val + '<br>Pop: ' + pop);
    },

    iris_select_style: function(feature, context) {
        var sel = context.hideout.selected || [];
        var code = feature.properties.CODE_IRIS;
        if (sel.indexOf(code) >= 0) {
            return {weight: 3, color: '#e41a1c', fillColor: '#fc8d62', fillOpacity: 0.35};
        }
        return {weight: 1, color: '#2c7fb8', fillOpacity: 0.08, fillColor: '#2c7fb8'};
    },

    iris_select_tooltip: function(feature, layer) {
        var p = feature.properties;
        layer.bindTooltip(p.CODE_IRIS || '');
    },

    error_map_style: function(feature) {
        var e = Math.abs(feature.properties.ecart || 0);
        var c;
        if (e <= 2) c = '#1a9850';
        else if (e <= 5) c = '#91cf60';
        else if (e <= 10) c = '#fee08b';
        else if (e <= 25) c = '#fc8d59';
        else c = '#d73027';
        return {weight: 0.5, color: '#999', fillColor: c, fillOpacity: 0.65, opacity: 0.8};
    },

    error_map_tooltip: function(feature, layer) {
        var p = feature.properties;
        var e = (p.ecart !== undefined) ? p.ecart.toFixed(1) : '-';
        layer.bindTooltip(p.CODE_IRIS + '<br>Ecart: ' + e + '%');
    }
});
