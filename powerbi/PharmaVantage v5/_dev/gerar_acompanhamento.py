# -*- coding: utf-8 -*-
"""Gera as páginas de ACOMPANHAMENTO do Farma Xperiun (identidade "Bula"), no padrão do projeto
Panorama Consórcio (pipeline/_dev/gerar_abas.py): cabeçalho com sobretítulo + título em duas partes,
filtros leves numa linha, linha de observação, KPIs, manchete calculada em DAX, gráficos com subtítulo
de leitura, cor pela narrativa (medidas "Cor · ...") e rodapé "Como ler".
Roda dentro de "powerbi/PharmaVantage v4/" (cópia do projeto). Sobrescreve no lugar, nunca apaga arquivos."""
import os, json, shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(RAIZ, 'PharmaVantage Analytics.Report', 'definition', 'pages')
VC = 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.12.0/schema.json'
PG = 'https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json'

# Identidade PharmaVantage (cores da logo: Navy Slate + Clinical Teal, apoio Warm Amber e Muted Sage),
# na anatomia "Bula". Validada com o validador da skill dataviz: teal x amber passa CVD (ΔE 11,7) e
# contraste >= 3:1 como marca; textos pequenos usam as variantes escuras (FOCO_TXT 5,1:1).
INK, MUT, SOFT = '#0B2545', '#4F5D6B', '#6F7E8B'      # navy slate (títulos), grafite, eixo
FOCO, CONTRA, CTX = '#139A8C', '#D27A2C', '#C3CEC9'   # clinical teal, warm amber, cinza-sálvia (contexto)
FOCO_TXT, SAGE = '#0E7C70', '#8DAA9D'                 # teal para texto pequeno; sálvia da tagline
FUNDO, BORDA, TINT, GRADE = '#F4F7F6', '#DCE4E1', '#E3F2EF', '#EAEFED'
FONTE = 'Segoe UI'
X0, LARG = 40, 1200
MED = '_Medidas'

def L(v): return {'expr': {'Literal': {'Value': v}}}
def S(v): return L("'%s'" % v.replace("'", "''"))
def COR(c): return {'solid': {'color': L("'%s'" % c)}}
def D(n): return L('%sD' % n)
TRUE, FALSE = L('true'), L('false')
def col(ent, prop): return {'Column': {'Expression': {'SourceRef': {'Entity': ent}}, 'Property': prop}}
def mea(prop): return {'Measure': {'Expression': {'SourceRef': {'Entity': MED}}, 'Property': prop}}
def COR_MED(m): return {'solid': {'color': {'expr': mea(m)}}}

def proj(field, display=None, active=None):
    k = 'Column' if 'Column' in field else 'Measure'
    ent = field[k]['Expression']['SourceRef']['Entity']; prop = field[k]['Property']
    p = {'field': field, 'queryRef': '%s.%s' % (ent, prop), 'nativeQueryRef': display or prop}
    if display: p['displayName'] = display
    if active: p['active'] = True
    return p

def qref(field):
    k = 'Column' if 'Column' in field else 'Measure'
    return '%s.%s' % (field[k]['Expression']['SourceRef']['Entity'], field[k]['Property'])

def caixa(titulo=None, sub=None, fundo=True, borda=True, leve=False):
    o = {}
    if titulo:
        t = {'show': TRUE, 'text': S(titulo), 'fontFamily': S(FONTE), 'titleWrap': TRUE}
        t.update({'fontSize': D(9), 'fontColor': COR(MUT), 'bold': FALSE} if leve else
                 {'fontSize': D(11), 'fontColor': COR(INK), 'bold': TRUE})
        o['title'] = [{'properties': t}]
        if not sub:
            o['subTitle'] = [{'properties': {'show': FALSE}}]
        if sub:
            o['subTitle'] = [{'properties': {'show': TRUE, 'text': S(sub), 'fontSize': D(8.5),
                                             'fontFamily': S(FONTE), 'fontColor': COR(MUT), 'titleWrap': TRUE}}]
    else:
        o['title'] = [{'properties': {'show': FALSE}}]
    fundo, borda = (False, False) if leve else (fundo, borda)
    o['background'] = [{'properties': {'show': TRUE if fundo else FALSE, 'color': COR('#FFFFFF'), 'transparency': D(0)}}]
    o['border'] = [{'properties': {'show': TRUE if borda else FALSE, 'color': COR(BORDA), 'radius': D(0 if leve else 6), 'width': D(1)}}]
    o['dropShadow'] = [{'properties': {'show': FALSE}}]
    pad = (0, 0, 0, 0) if leve else (10, 8, 14, 14)
    o['padding'] = [{'properties': {'top': D(pad[0]), 'bottom': D(pad[1]), 'left': D(pad[2]), 'right': D(pad[3])}}]
    return o

def f_medida(nome, medida, kind, valor):
    """Filtro de visual por medida (padrão Panorama). kind 1 = maior que."""
    left = {'Measure': {'Expression': {'SourceRef': {'Source': 'm'}}, 'Property': medida}}
    return {'name': nome, 'field': mea(medida), 'type': 'Advanced',
            'filter': {'Version': 2, 'From': [{'Name': 'm', 'Entity': MED, 'Type': 0}],
                       'Where': [{'Condition': {'Comparison': {'ComparisonKind': kind, 'Left': left, 'Right': {'Literal': {'Value': valor}}}}}]}}

def f_topn(nome, cat, medida, n):
    """Filtro Top N do visual (padrão Panorama)."""
    ent, prop = cat
    return {'name': nome[:12] + 'topn', 'field': col(ent, prop), 'type': 'TopN',
            'filter': {'Version': 2, 'From': [
                {'Name': 'subquery', 'Expression': {'Subquery': {'Query': {'Version': 2,
                    'From': [{'Name': 'd', 'Entity': ent, 'Type': 0}, {'Name': 'm', 'Entity': MED, 'Type': 0}],
                    'Select': [{'Column': {'Expression': {'SourceRef': {'Source': 'd'}}, 'Property': prop}, 'Name': 'field'}],
                    'OrderBy': [{'Direction': 2, 'Expression': {'Measure': {'Expression': {'SourceRef': {'Source': 'm'}}, 'Property': medida}}}],
                    'Top': n}}}, 'Type': 2},
                {'Name': 'd', 'Entity': ent, 'Type': 0}],
                'Where': [{'Condition': {'In': {'Expressions': [{'Column': {'Expression': {'SourceRef': {'Source': 'd'}}, 'Property': prop}}],
                                                'Table': {'SourceRef': {'Source': 'subquery'}}}}}]}}

def f_coluna(nome, ent, prop, kind, valor):
    """Filtro avançado por coluna. kind 4 = menor ou igual."""
    return {'name': nome, 'field': col(ent, prop), 'type': 'Advanced',
            'filter': {'Version': 2, 'From': [{'Name': 'd', 'Entity': ent, 'Type': 0}],
                       'Where': [{'Condition': {'Comparison': {'ComparisonKind': kind,
                                  'Left': {'Column': {'Expression': {'SourceRef': {'Source': 'd'}}, 'Property': prop}},
                                  'Right': {'Literal': {'Value': valor}}}}}]}}

class Pagina:
    def __init__(self, nome, titulo):
        self.nome, self.titulo, self.altura, self.vis, self.z = nome, titulo, 720, [], 1000
        self.sem_filtro = []
        self.dy = DY           # deslocamento do corpo (0 em páginas sem filtros e KPIs)   # (origem, alvo): o filtro origem não filtra o visual alvo
        self.k = nome[:6]

    def add(self, nome, x, y, w, h, visual, filtros=None):
        self.z += 10
        if y >= 330: y += self.dy
        v = {'$schema': VC, 'name': nome, 'position': {'x': x, 'y': y, 'z': self.z, 'width': w, 'height': h, 'tabOrder': self.z},
             'visual': visual}
        if filtros: v['filterConfig'] = {'filters': filtros}
        self.vis.append(v); return nome

    def texto(self, nome, x, y, w, h, paragrafos, fundo=False, alinha='left', cartao=False):
        pars = []
        for runs in paragrafos:
            rr = []
            for r in runs:
                st = {'fontSize': '%spt' % r[1], 'color': r[2], 'fontFamily': r[4] if len(r) > 4 else FONTE}
                if len(r) > 3 and r[3]: st['fontWeight'] = 'bold'
                rr.append({'value': r[0], 'textStyle': st})
            pars.append({'textRuns': rr, 'horizontalTextAlignment': alinha})
        vis = {'visualType': 'textbox', 'objects': {'general': [{'properties': {'paragraphs': pars}}]},
               'visualContainerObjects': caixa(fundo=fundo, borda=cartao), 'drillFilterOtherVisuals': True}
        if cartao:
            vis['visualContainerObjects']['background'] = [{'properties': {'show': TRUE, 'color': COR('#FFFFFF'), 'transparency': D(0)}}]
        elif fundo:
            vis['visualContainerObjects']['background'] = [{'properties': {'show': TRUE, 'color': COR(TINT), 'transparency': D(0)}}]
        else:
            vis['visualContainerObjects']['background'] = [{'properties': {'show': FALSE}}]
            vis['visualContainerObjects']['padding'] = [{'properties': {'top': D(0), 'bottom': D(0), 'left': D(0), 'right': D(0)}}]
        return self.add(nome, x, y, w, h, vis)

    def nota(self, nome, x, y, w, h, medida, tam=8.5, cor=MUT, fundo=FUNDO, negrito=False):
        lab = {'fontSize': D(tam), 'color': COR(cor), 'fontFamily': S(FONTE)}
        if negrito: lab['bold'] = TRUE
        vis = {'visualType': 'multiRowCard',
               'query': {'queryState': {'Values': {'projections': [proj(mea(medida))]}}},
               'objects': {'dataLabels': [{'properties': lab}],
                           'cardTitle': [{'properties': {'fontSize': D(tam), 'color': COR(cor), 'fontFamily': S(FONTE)}}],
                           'categoryLabels': [{'properties': {'show': FALSE}}],
                           'card': [{'properties': {'barShow': FALSE, 'outline': S('None'), 'cardPadding': D(0), 'cardBackground': COR(fundo)}}]},
               'visualContainerObjects': caixa(leve=True), 'drillFilterOtherVisuals': True}
        vis['visualContainerObjects']['background'] = [{'properties': {'show': TRUE, 'color': COR(fundo), 'transparency': D(0)}}]
        return self.add(nome, x, y, w, h, vis)

    def cartao(self, nome, x, y, w, h, medida, titulo, sub=None, tam=20, casas=None, cor=INK):
        lab = {'fontSize': D(tam), 'color': COR(cor), 'fontFamily': S(FONTE), 'labelDisplayUnits': D(1)}
        if casas is not None: lab['labelPrecision'] = L('%dL' % casas)
        vis = {'visualType': 'card', 'query': {'queryState': {'Values': {'projections': [proj(mea(medida))]}}},
               'objects': {'labels': [{'properties': lab}], 'categoryLabels': [{'properties': {'show': FALSE}}],
                           'wordWrap': [{'properties': {'show': TRUE}}]},
               'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis)

    def filtro(self, nome, x, y, w, ent, prop, titulo, desc=False, h=66, padrao=None, unica=False):
        f = col(ent, prop)
        q = {'queryState': {'Values': {'projections': [proj(f, active=True)]}}}
        if desc: q['sortDefinition'] = {'sort': [{'field': f, 'direction': 'Descending'}]}
        vis = {'visualType': 'slicer', 'query': q,
               'objects': {'data': [{'properties': {'mode': S('Dropdown')}}],
                           'header': [{'properties': {'show': FALSE}}],
                           'items': [{'properties': {'textSize': D(9), 'fontFamily': S(FONTE), 'fontColor': COR(INK), 'background': COR('#FFFFFF')}}],
                           'selection': [{'properties': {'singleSelect': TRUE if unica else FALSE}}],
                           'general': [{'properties': {'selfFilterEnabled': TRUE}}]},
               'visualContainerObjects': caixa(titulo, leve=True), 'drillFilterOtherVisuals': True}
        if padrao is not None:   # seleção inicial salva no próprio slicer (padrão Panorama)
            vis['objects']['general'][0]['properties']['filter'] = {'filter': {'Version': 2, 'From': [{'Name': 't', 'Entity': ent, 'Type': 0}],
                'Where': [{'Condition': {'In': {'Expressions': [{'Column': {'Expression': {'SourceRef': {'Source': 't'}}, 'Property': prop}}],
                                                'Values': [[{'Literal': {'Value': padrao}}]]}}}]}}
        return self.add(nome, x, y, w, h, vis)

    def _eixos(self, legenda=False, eixo_valor=True, rotulos=False, casas=None):
        o = {'categoryAxis': [{'properties': {'show': TRUE, 'showAxisTitle': FALSE, 'fontSize': D(9), 'fontFamily': S(FONTE), 'labelColor': COR(MUT)}}],
             'valueAxis': [{'properties': {'show': TRUE if eixo_valor else FALSE, 'showAxisTitle': FALSE, 'labelDisplayUnits': D(1),
                                           'fontSize': D(9), 'fontFamily': S(FONTE), 'labelColor': COR(SOFT),
                                           'gridlineShow': TRUE if eixo_valor else FALSE, 'gridlineColor': COR(GRADE)}}],
             'legend': [{'properties': {'show': TRUE if legenda else FALSE, 'position': S('Top'), 'showTitle': FALSE,
                                        'fontSize': D(9), 'fontFamily': S(FONTE), 'labelColor': COR(MUT)}}]}
        if rotulos:
            lp = {'show': TRUE, 'fontSize': D(9), 'fontFamily': S(FONTE), 'color': COR(INK), 'labelPosition': S('OutsideEnd'), 'labelDisplayUnits': D(1)}
            if casas is not None: lp['labelPrecision'] = L('%dL' % casas)
            o['labels'] = [{'properties': lp}]
        return o

    def linha(self, nome, x, y, w, h, cat, series, titulo, sub=None, tracejada=None, so_com=None):
        """series: [(medida, rótulo, cor)]; tracejada: medida desenhada tracejada (referência)."""
        obj = self._eixos(legenda=len(series) > 1)
        obj['categoryAxis'][0]['properties']['axisType'] = S('Scalar' if cat[1] == 'Mês Ref' else 'Categorical')
        obj['dataPoint'] = [{'properties': {'fill': COR(c)}, 'selector': {'metadata': qref(mea(m))}} for m, _, c in series]
        obj['lineStyles'] = [{'properties': {'strokeWidth': D(2), 'showMarker': FALSE}}]
        if tracejada:
            obj['lineStyles'].append({'properties': {'strokeWidth': D(1.5), 'lineStyle': S('dashed'), 'showMarker': FALSE},
                                      'selector': {'metadata': qref(mea(tracejada))}})
        vis = {'visualType': 'lineChart',
               'query': {'queryState': {'Category': {'projections': [proj(col(*cat), active=True)]},
                                        'Y': {'projections': [proj(mea(m), r) for m, r, _ in series]}},
                         'sortDefinition': {'sort': [{'field': col(*cat), 'direction': 'Ascending'}], 'isDefaultSort': True}},
               'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        filtros = [f_medida(nome[:10] + 'fmeta', so_com, 1, '0D')] if so_com else None   # mostra só onde a medida > 0
        return self.add(nome, x, y, w, h, vis, filtros)

    def linha_series(self, nome, x, y, w, h, cat, serie, medida, cores, titulo, sub=None, zero=False):
        """Uma medida, uma linha por valor de `serie`; cores = {valor: cor}."""
        obj = self._eixos(legenda=True)
        obj['categoryAxis'][0]['properties']['axisType'] = S('Categorical')
        if zero: obj['valueAxis'][0]['properties']['start'] = D(0)   # eixo a partir de zero: não exagera variação pequena
        obj['dataPoint'] = [{'properties': {'fill': COR(c)}, 'selector': {'data': [{'scopeId': {'Comparison': {
            'ComparisonKind': 0, 'Left': col(*serie), 'Right': {'Literal': {'Value': "'%s'" % v}}}}}]}} for v, c in cores.items()]
        obj['lineStyles'] = [{'properties': {'strokeWidth': D(2), 'showMarker': TRUE}}]
        vis = {'visualType': 'lineChart',
               'query': {'queryState': {'Category': {'projections': [proj(col(*cat), active=True)]},
                                        'Series': {'projections': [proj(col(*serie))]},
                                        'Y': {'projections': [proj(mea(medida))]}},
                         'sortDefinition': {'sort': [{'field': col(*cat), 'direction': 'Ascending'}], 'isDefaultSort': True}},
               'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis)

    def barras(self, nome, x, y, w, h, cat, medida, rotulo, titulo, sub=None, cor_med=None, cor=CTX,
               ordenar_cat=False, casas=None, tipo='clusteredBarChart', filtros=None, rotulos=True):
        obj = self._eixos(eixo_valor=False, rotulos=rotulos, casas=casas)
        obj['dataPoint'] = [{'properties': {'fill': COR_MED(cor_med)}, 'selector': {'data': [{'dataViewWildcard': {'matchingOption': 1}}]}}] \
            if cor_med else [{'properties': {'fill': COR(cor)}}]
        if tipo == 'clusteredBarChart': obj['categoryAxis'][0]['properties']['maxMarginFactor'] = D(40)
        obj['categoryAxis'][0]['properties']['axisType'] = S('Categorical')
        sort_f = col(*cat) if ordenar_cat else mea(medida)
        q = {'queryState': {'Category': {'projections': [proj(col(*cat), active=True)]}, 'Y': {'projections': [proj(mea(medida), rotulo)]}},
             'sortDefinition': {'sort': [{'field': sort_f, 'direction': 'Ascending' if ordenar_cat else 'Descending'}], 'isDefaultSort': True}}
        vis = {'visualType': tipo, 'query': q, 'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis, filtros)

    def cascata(self, nome, x, y, w, h, cat, medida, titulo, sub=None, filtros=None):
        obj = self._eixos(eixo_valor=True, rotulos=True, casas=2)
        obj['sentimentColors'] = [{'properties': {'increaseFill': COR(FOCO), 'decreaseFill': COR(CONTRA), 'totalFill': COR(MUT)}}]
        q = {'queryState': {'Category': {'projections': [proj(col(*cat), active=True)]}, 'Y': {'projections': [proj(mea(medida), 'pp')]}},
             'sortDefinition': {'sort': [{'field': col(*cat), 'direction': 'Ascending'}], 'isDefaultSort': True}}
        vis = {'visualType': 'waterfallChart', 'query': q, 'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis, filtros)

    def tabela(self, nome, x, y, w, h, linhas, valores, titulo, sub=None, ordem=None, ordem_cat=False):
        q = {'queryState': {'Rows': {'projections': [proj(col(linhas[0], linhas[1]), linhas[2], active=True)]},
                            'Values': {'projections': [proj(mea(m), r) for m, r in valores]}}}
        if ordem: q['sortDefinition'] = {'sort': [{'field': mea(ordem), 'direction': 'Descending'}], 'isDefaultSort': True}
        if ordem_cat: q['sortDefinition'] = {'sort': [{'field': col(linhas[0], linhas[1]), 'direction': 'Ascending'}], 'isDefaultSort': True}
        obj = {'columnHeaders': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColor': COR(MUT), 'backColor': COR(TINT), 'wordWrap': TRUE, 'bold': TRUE}}],
               'rowHeaders': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColor': COR(INK), 'backColor': COR('#FFFFFF')}}],
               'values': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColorPrimary': COR(INK), 'backColorPrimary': COR('#FFFFFF'),
                                          'fontColorSecondary': COR(INK), 'backColorSecondary': COR('#FAFBFC')}}],
               'grid': [{'properties': {'gridHorizontal': TRUE, 'gridHorizontalColor': COR(GRADE), 'gridVertical': FALSE, 'rowPadding': D(4)}}],
               'subTotals': [{'properties': {'rowSubtotals': FALSE}}],
               'total': [{'properties': {'totals': FALSE}}]}
        vis = {'visualType': 'pivotTable', 'query': q, 'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis)

    def matriz_calor(self, nome, x, y, w, h, linhas, colunas, medida, titulo, sub=None, faixa=(50, 100, 190)):
        """Matriz com fundo divergente: laranja abaixo da média, branco na média, verde acima (padrão Panorama)."""
        q = {'queryState': {'Rows': {'projections': [proj(col(linhas[0], linhas[1]), linhas[2], active=True)]},
                            'Columns': {'projections': [proj(col(*colunas), active=True)]},
                            'Values': {'projections': [proj(mea(medida), 'Índice')]}}}
        ref = '%s.%s' % (MED, medida)
        grad = {'linearGradient3': {
            # dentro de FillRule os literais vão sem 'expr' (senão o visual não renderiza)
            'min': {'color': {'Literal': {'Value': "'#E8A66B'"}}, 'value': {'Literal': {'Value': '%dD' % faixa[0]}}},
            'mid': {'color': {'Literal': {'Value': "'#FFFFFF'"}}, 'value': {'Literal': {'Value': '%dD' % faixa[1]}}},
            'max': {'color': {'Literal': {'Value': "'#5CBFB3'"}}, 'value': {'Literal': {'Value': '%dD' % faixa[2]}}},
            'nullColoringStrategy': {'strategy': {'Literal': {'Value': "'noColor'"}}}}}
        obj = {'columnHeaders': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColor': COR(MUT), 'backColor': COR(TINT), 'bold': TRUE}}],
               'rowHeaders': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColor': COR(INK), 'backColor': COR('#FFFFFF')}}],
               'values': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColorPrimary': COR(INK), 'backColorPrimary': COR('#FFFFFF'),
                                          'fontColorSecondary': COR(INK), 'backColorSecondary': COR('#FFFFFF')}},
                          {'properties': {'backColor': {'solid': {'color': {'expr': {'FillRule': {'Input': {'SelectRef': {'ExpressionName': ref}}, 'FillRule': grad}}}}}},
                           'selector': {'data': [{'dataViewWildcard': {'matchingOption': 1}}], 'metadata': ref}}],
               'grid': [{'properties': {'gridHorizontal': TRUE, 'gridHorizontalColor': COR(GRADE), 'gridVertical': FALSE, 'rowPadding': D(5)}}],
               'subTotals': [{'properties': {'rowSubtotals': FALSE, 'columnSubtotals': FALSE}}],
               'total': [{'properties': {'totals': FALSE}}]}
        vis = {'visualType': 'pivotTable', 'query': q, 'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis)

    def tabela_cols(self, nome, x, y, w, h, campos, titulo, sub=None, ordem=None):
        """Tabela simples (tableEx): campos = [(('col', ent, prop) | ('med', medida), rótulo)]."""
        pj = [proj(col(c[1], c[2]) if c[0] == 'col' else mea(c[1]), r) for c, r in campos]
        q = {'queryState': {'Values': {'projections': pj}}}
        if ordem: q['sortDefinition'] = {'sort': [{'field': mea(ordem), 'direction': 'Descending'}], 'isDefaultSort': True}
        obj = {'columnHeaders': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColor': COR(MUT), 'backColor': COR(TINT), 'wordWrap': TRUE, 'bold': TRUE}}],
               'values': [{'properties': {'fontFamily': S(FONTE), 'fontSize': D(9), 'fontColorPrimary': COR(INK), 'backColorPrimary': COR('#FFFFFF'),
                                          'fontColorSecondary': COR(INK), 'backColorSecondary': COR('#FAFBFB')}}],
               'grid': [{'properties': {'gridHorizontal': TRUE, 'gridHorizontalColor': COR(GRADE), 'gridVertical': FALSE, 'rowPadding': D(4)}}],
               'total': [{'properties': {'totals': FALSE}}]}
        vis = {'visualType': 'tableEx', 'query': q, 'objects': obj, 'visualContainerObjects': caixa(titulo, sub), 'drillFilterOtherVisuals': True}
        return self.add(nome, x, y, w, h, vis)

# ------------------------------------------------------------------ blocos comuns
Y_TIT, Y_FIL, Y_NOTA, Y_KPI = 52, 142, 216, 248
DY = 20  # deslocamento do corpo abaixo dos KPIs
MARCA = [[('Pharma', 15, INK, True), ('Vantage', 15, FOCO, False, 'Segoe UI Light')],
         [('ANALYTICS & MARGIN GOVERNANCE', 7.5, SOFT, True)],
         [('Lucas Delfino  ·  linkedin.com/in/lucasdelfino-', 7.5, SOFT)]]

def cabecalho(p, sobretitulo, t1, t2, lead, filtros, padroes=None):
    k = p.k
    p.texto(k + 'titulo00000000', X0, Y_TIT, LARG, 84, [
        [(sobretitulo.upper(), 8.5, FOCO_TXT, True)],
        [(t1 + ' ', 19, INK, True), (t2, 19, FOCO, True)],
        [(lead, 9, MUT)]])
    p.texto(k + 'marcatopo00000', X0 + 760, Y_TIT, LARG - 760, 70, MARCA, alinha='right')
    x = X0
    for i, (ent, prop, tit, w, desc) in enumerate(filtros):
        p.filtro('%sfil%d0000000000' % (k, i), x, Y_FIL, w, ent, prop, tit, desc=desc, padrao=(padroes or {}).get(prop)); x += w + 16
    p.nota(k + 'nota0000000000', X0, Y_NOTA if filtros else Y_FIL, LARG, 26, 'Nota do Recorte')

def kpis(p, y, itens, h=100, pref='kpi0'):
    n = len(itens); gap = 12; w = (LARG - gap * (n - 1)) // n
    for i, (m, t, s, kw) in enumerate(itens):
        p.cartao('%s%s%02d0000000' % (p.k, pref, i), X0 + i * (w + gap), y, w, h, m, t, s, **kw)

def manchete(p, nome, y, rotulo, medida):
    """Sobretítulo fixo + frase calculada em DAX (a manchete se reescreve com o filtro)."""
    p.texto(p.k + nome + 'r', X0, y, LARG, 22, [[(rotulo.upper(), 8.5, FOCO_TXT, True)]])
    p.nota(p.k + nome + 'm', X0, y + 22, LARG, 30, medida, tam=13, cor=INK, negrito=True)

def rodape(p, y, linhas):
    pars = [[('COMO LER', 8, FOCO_TXT, True)]] + [[(l, 8.5, MUT)] for l in linhas]
    h = 44 + 21 * len(linhas)
    p.texto(p.k + 'comoler0000000', X0, y, LARG, h, pars, fundo=True)
    p.altura = y + p.dy + h + 30

ANO = ('d_periodo', 'ano', 'Ano', 140, True)
MES = ('d_periodo', 'mes', 'Mês', 120, False)
GRUPO = ('d_produto', 'grupo_terapeutico', 'Grupo terapêutico', 260, False)
TURNO = ('d_turno', 'nome_turno', 'Turno', 180, False)
FORN = ('d_fornecedor', 'nome', 'Fornecedor', 260, False)
TIPODIA = ('d_calendario', 'Tipo de Dia', 'Tipo de dia', 200, False)

# ================================================================== 1 · VISÃO GERAL
def pagina_visao():
    p = Pagina('f1visaogeral00000001', 'Visão geral')
    k = p.k
    cabecalho(p, 'Acompanhamento · receita, lucro e meta', 'Como a farmácia está', 'contra a meta',
              'Resultado do recorte escolhido e o atingimento da meta, comparando só os meses que têm meta definida.',
              [ANO, MES, GRUPO, TURNO])
    kpis(p, Y_KPI, [
        ('Receita Líquida', 'Receita líquida', 'depois dos descontos', {}),
        ('Lucro', 'Lucro', 'receita menos custo', {}),
        ('Margem %', 'Margem', 'lucro ÷ receita', {'casas': 1}),
        ('Ticket Médio', 'Ticket médio', 'receita por venda', {'casas': 2}),
        ('% Atingimento (meses com meta)', 'Atingimento da meta', 'só meses com meta', {'casas': 1, 'cor': FOCO}),
    ])
    manchete(p, 'man1', 340, 'Leitura do período', 'Título · Meta')
    p.linha(k + 'linha000000000', X0, 400, LARG, 300, ('d_periodo', 'Mês Ref'),
            [('Receita Líquida', 'Realizado', FOCO), ('Meta Receita', 'Meta', MUT)],
            'Receita mês a mês contra a meta', 'Linha verde acima da tracejada: o mês bateu a meta. Só meses com meta (até set/2019).', tracejada='Meta Receita', so_com='Meta Receita')
    p.barras(k + 'ating000000000', X0, 712, 394, 260, ('d_periodo', 'ano'), '% Atingimento (meses com meta)', 'Atingimento',
             'Atingimento por ano', 'Verde: ano que bateu a meta. 2019 só até setembro.', cor_med='Cor · Meta Batida',
             ordenar_cat=True, casas=1, tipo='clusteredColumnChart')
    p.tabela(k + 'tabela00000000', X0 + 406, 712, LARG - 406, 260, ('d_periodo', 'ano', 'Ano'),
             [('Receita Líquida', 'Receita'), ('Meta Receita', 'Meta'), ('% Atingimento (meses com meta)', 'Atingimento'),
              ('Gap da Meta (meses com meta)', 'Diferença'), ('Margem %', 'Margem'), ('Ticket Médio', 'Ticket')],
             'Resumo por ano', 'Atingimento e diferença só nos meses com meta; a receita inclui out/2019.', ordem_cat=True)
    rodape(p, 984, [
        'Atingimento = receita ÷ meta, somando só os meses com meta maior que zero. Out a dez/2019 não têm meta (a base termina em 08/10/2019).',
        'Filtre o ano pelo filtro desta página: a meta é mensal e só responde ao período (ano e mês), não ao dia.',
        'Fonte: farma_xperiun.db, 85.407 vendas de 02/01/2014 a 08/10/2019, conferidas uma a uma no banco.'])
    return p

# ================================================================== 2 · MARGEM E MIX
def pagina_margem():
    p = Pagina('f2margemmix000000002', 'Margem e mix')
    k = p.k
    cabecalho(p, 'Acompanhamento · margem', 'Para onde vai a margem', 'e por quê',
              'Variação da margem contra 2014, separada em mix de produtos e preço e custo dentro de cada categoria.',
              [ANO, GRUPO, FORN], padroes={'ano': '2019L'})
    kpis(p, Y_KPI, [
        ('Margem %', 'Margem', 'no recorte', {'casas': 1}),
        ('Variação de Margem vs. 2014 (pp)', 'Variação contra 2014', 'pontos percentuais', {'casas': 2}),
        ('Efeito Mix (pp)', 'Efeito do mix', 'troca de peso entre categorias', {'casas': 2, 'cor': FOCO}),
        ('Efeito Preço e Custo (pp)', 'Efeito preço e custo', 'margem dentro da categoria', {'casas': 2}),
        ('% Receita Controlados', 'Venda controlada', '% da receita com receita médica', {'casas': 1}),
    ])
    manchete(p, 'man1', 340, 'Por que a margem mudou', 'Título · Margem')
    p.cascata(k + 'ponte000000000', X0, 400, 594, 300, ('Ponte Margem', 'Etapa'), 'Ponte Margem (pp)',
              'Ponte da margem contra 2014', 'Laranja: o que puxou a margem para baixo; verde, o que puxou para cima. A última barra é a variação total, em pontos percentuais.')
    p.barras(k + 'categ000000000', X0 + 606, 400, 594, 300, ('d_produto', 'categoria'), 'Margem %', 'Margem',
             'Margem por categoria', 'Verde: venda controlada (exige receita). A média da casa é 29,0%.', cor_med='Cor · Controlados', casas=1)
    manchete(p, 'man2', 712, 'O que mudou no mix', 'Título · Controlados')
    p.linha_series(k + 'grupos00000000', X0, 772, LARG, 300, ('d_periodo', 'ano'), ('d_produto', 'grupo_terapeutico'),
                   '% Receita no Grupo', {'Sistema Respiratório': FOCO, 'Sistema Nervoso': CONTRA, 'Analgésicos': CTX, 'Anti-inflamatórios': SOFT},
                   'Participação na receita por grupo terapêutico', 'Todos os anos, sem o filtro de ano. Verde: Sistema Respiratório, o grupo de menor margem que mais cresceu. Laranja: Sistema Nervoso.')
    p.sem_filtro.append((k + 'fil00000000000', k + 'grupos00000000'))
    p.tabela(k + 'tabela00000000', X0, 1084, LARG, 340, ('d_produto', 'categoria', 'Categoria'),
             [('Receita Líquida', 'Receita'), ('% da Receita Total', 'Peso na receita'), ('Margem %', 'Margem'),
              ('Lucro Perdido vs. Média da Casa', 'Lucro abaixo da média da casa')],
             'Resumo por categoria', 'Lucro abaixo da média: quanto a categoria deixaria a mais se tivesse a margem média da casa.', ordem='Receita Líquida')
    manchete(p, 'man3', 1436, 'Produto a produto', 'Título · Produtos')
    p.tabela_cols(k + 'produtos000000', X0, 1496, LARG, 420,
                  [(('col', 'd_produto', 'nome_produto'), 'Produto'), (('col', 'd_produto', 'grupo_terapeutico'), 'Grupo'),
                   (('med', 'Receita Líquida'), 'Receita'), (('med', '% da Receita Total'), 'Peso na receita'), (('med', 'Margem %'), 'Margem'),
                   (('med', 'Lucro Perdido vs. Média da Casa'), 'Lucro abaixo da média da casa')],
                  'Onde a margem escapa', 'Ordenado pelo lucro que o produto deixa de dar por estar abaixo da margem média da casa.',
                  ordem='Lucro Perdido vs. Média da Casa')
    rodape(p, 1928, [
        'Efeito mix = soma, por categoria, de (peso atual − peso em 2014) × margem de 2014. Efeito preço e custo = variação total − efeito mix.',
        'Por grupo terapêutico, em vez de categoria, o mix explica 60% da queda de 2014 a 2019, em vez de 80%. Nos dois casos é a maior parte.',
        'Venda controlada: produtos com exige_receita = 1 (ansiolíticos, antiasmáticos, sedativos e hipnóticos).'])
    return p

# ================================================================== 3 · OPERAÇÃO E COMPRAS
def pagina_operacao():
    p = Pagina('f3operacao0000000003', 'Operação e compras')
    k = p.k
    cabecalho(p, 'Acompanhamento · turnos, dias e fornecedores', 'Onde a operação rende', 'e de quem dependemos',
              'Turnos comparados por hora aberta, receita por tipo de dia e concentração da receita nos fornecedores.',
              [ANO, TIPODIA, GRUPO])
    kpis(p, Y_KPI, [
        ('Receita por Dia Operado', 'Receita por dia', 'média dos dias com venda', {}),
        ('Receita por Hora', 'Receita por hora', 'hora aberta, todos os turnos', {'casas': 2}),
        ('Transações por Hora', 'Vendas por hora', 'hora aberta', {'casas': 2}),
        ('Ticket Médio', 'Ticket médio', 'receita por venda', {'casas': 2}),
        ('Prazo Médio de Entrega', 'Prazo de entrega', 'dias, média dos fornecedores', {'casas': 1}),
    ])
    manchete(p, 'man1', 340, 'Turnos', 'Título · Turno')
    w3 = (LARG - 24) // 3
    p.barras(k + 'turnot00000000', X0, 400, w3, 280, ('d_turno', 'nome_turno'), 'Receita Líquida', 'Receita',
             'Receita total por turno', 'Manhã e tarde têm 5 horas; a noite, 4. Por isso o total engana.', cor=CTX, ordenar_cat=True, tipo='clusteredColumnChart')
    p.barras(k + 'turnoh00000000', X0 + w3 + 12, 400, w3, 280, ('d_turno', 'nome_turno'), 'Receita por Hora', 'Receita por hora',
             'Receita por hora aberta', 'Verde: o turno que mais vende por hora.', cor_med='Cor · Turno Mais Produtivo', ordenar_cat=True, casas=2,
             tipo='clusteredColumnChart')
    p.barras(k + 'tipodia0000000', X0 + 2 * (w3 + 12), 400, w3, 280, ('d_calendario', 'Tipo de Dia'), 'Receita Média por Tipo de Dia', 'Receita por dia',
             'Receita média por tipo de dia', 'Feriado tem poucos dias na base: leia com cuidado.', cor=CTX, tipo='clusteredColumnChart')
    manchete(p, 'man2', 692, 'Fornecedores', 'Título · Fornecedores')
    p.barras(k + 'forn0000000000', X0, 752, 594, 330, ('d_fornecedor', 'nome'), '% da Receita Total', 'Peso na receita',
             'Peso de cada fornecedor na receita', 'Verde: os dois maiores. Nenhum produto tem segundo fornecedor cadastrado.', cor_med='Cor · Top 2 Fornecedores', casas=1)
    p.tabela_cols(k + 'tabforn0000000', X0 + 606, 752, 594, 330,
                  [(('col', 'd_fornecedor', 'nome'), 'Fornecedor'), (('col', 'd_fornecedor', 'Local'), 'Cidade/UF'), (('med', '% da Receita Total'), 'Peso'),
                   (('med', 'Margem %'), 'Margem'), (('med', 'Prazo Médio de Entrega'), 'Prazo (dias)'), (('med', 'Capital Imobilizado em Estoque'), 'Capital parado')],
                  'Região, prazo, margem e capital por fornecedor', 'Neo Química (GO) é a única fora do Sudeste e a de maior prazo. Capital parado = custo médio diário × prazo.',
                  ordem='% da Receita Total')
    manchete(p, 'man3', 1094, 'Teste da hora extra à noite', 'Título · Hora Extra')
    p.barras(k + 'hora0000000000', X0, 1154, 790, 366, ('f_vendas', 'hora'), 'Receita por Dia Operado', 'Receita por dia',
             'Receita média por hora do dia', 'Verde: horas do turno da noite (18h às 21h). Use o filtro Tipo de dia para ver o dia útil.',
             cor_med='Cor · Hora Noite', ordenar_cat=True, tipo='clusteredColumnChart')
    p.filtro(k + 'whatif00000000', X0 + 806, 1154, 394, 'Cenário Hora Extra', 'Horas', 'Horas a mais no fim da noite', h=66, padrao='1L', unica=True)
    p.cartao(k + 'whrec000000000', X0 + 806, 1224, 394, 96, 'Receita Potencial Hora Extra', 'Receita potencial', 'no recorte, com fator de 0,7', tam=16)
    p.cartao(k + 'whluc000000000', X0 + 806, 1324, 394, 96, 'Lucro Potencial Hora Extra', 'Lucro potencial', 'antes do custo da hora trabalhada', tam=16, cor=FOCO)
    p.cartao(k + 'whfec000000000', X0 + 806, 1424, 394, 96, 'Fechamento Simulado', 'Novo horário de fechamento', 'a noite hoje fecha às 22h', tam=16)
    manchete(p, 'man4', 1532, 'Sazonalidade', 'Título · Sazonalidade')
    p.matriz_calor(k + 'sazonal0000000', X0, 1592, LARG, 340, ('d_produto', 'categoria', 'Categoria'), ('d_calendario', 'nome_mes'),
                   'Índice Sazonal vs. Categoria', 'Índice sazonal por categoria e mês (100 = média da própria categoria)',
                   'Verde: mês acima da média da categoria; laranja: abaixo. Base para o plano de compras sazonal.')
    rodape(p, 1944, [
        'Receita por hora = receita ÷ (horas do turno × dias com venda no turno). Compare turnos por hora, não pelo total.',
        'No fim de semana quase não há venda às 21h: hora extra à noite só faz sentido em dia útil.',
        'Peso do fornecedor respeita os filtros da página; com todos os anos, Medley e EMS somam 42,6% da receita.',
        'Hora extra: receita por hora da noite × horas × dias com venda × 0,7 (a hora nova não deve vender como a média). Falta o custo da folha.'])
    return p

# ================================================================== 4 · VENDAS E DESCONTOS
def pagina_vendas():
    p = Pagina('f4vendasdesconto0004', 'Vendas e descontos')
    k = p.k
    cabecalho(p, 'Acompanhamento · pagamento, desconto e volume', 'Como o cliente compra', 'e o que leva',
              'Formas de pagamento, desconto e ticket por turno, os produtos de maior volume e a meta de quantidade.',
              [ANO, TURNO, GRUPO])
    kpis(p, Y_KPI, [
        ('Quantidade Vendida', 'Quantidade vendida', 'unidades', {'casas': 0}),
        ('% Atingimento Quantidade (meses com meta)', 'Meta de quantidade', 'só meses com meta', {'casas': 1, 'cor': FOCO}),
        ('Transações', 'Vendas', 'transações', {}),
        ('Desconto %', 'Desconto médio', 'sobre a receita bruta', {'casas': 2}),
        ('Ticket Médio', 'Ticket médio', 'receita por venda', {'casas': 2}),
    ])
    manchete(p, 'man1', 340, 'Formas de pagamento', 'Título · Pagamento')
    p.barras(k + 'pagto000000000', X0, 400, 594, 280, ('f_vendas', 'forma_pagamento'), '% da Receita Total', 'Peso na receita',
             'Peso de cada forma de pagamento na receita', 'Verde: a forma que mais fatura no recorte.', cor_med='Cor · Forma Líder', casas=1)
    p.tabela_cols(k + 'tabpag00000000', X0 + 606, 400, 594, 280,
                  [(('col', 'f_vendas', 'forma_pagamento'), 'Forma'), (('med', 'Receita Líquida'), 'Receita'), (('med', 'Transações'), 'Vendas'),
                   (('med', 'Ticket Médio'), 'Ticket'), (('med', 'Desconto %'), 'Desconto')],
                  'Ticket e desconto por forma de pagamento', 'Desconto = desconto concedido ÷ receita bruta.', ordem='Receita Líquida')
    manchete(p, 'man2', 692, 'Turnos ao longo dos anos', 'Título · Ticket Turno')
    cores_turno = {'Noite': FOCO, 'Manhã': CTX, 'Tarde': SOFT}
    p.linha_series(k + 'tktturno000000', X0, 752, 594, 300, ('d_periodo', 'ano'), ('d_turno', 'nome_turno'), 'Ticket Médio', cores_turno,
                   'Ticket médio por turno', 'Verde: noite. O ticket da noite foi o que mais subiu desde 2014.')
    p.linha_series(k + 'descturno00000', X0 + 606, 752, 594, 300, ('d_periodo', 'ano'), ('d_turno', 'nome_turno'), 'Desconto %', cores_turno,
                   'Desconto médio por turno', 'Nenhum turno concentra desconto: as linhas ficam perto de 1%.', zero=True)
    manchete(p, 'man3', 1064, 'Produtos por volume', 'Título · Volume')
    p.barras(k + 'volume00000000', X0, 1124, 594, 400, ('d_produto', 'nome_produto'), 'Quantidade Vendida', 'Unidades',
             'Os 12 produtos mais vendidos em unidades', 'Verde: margem igual ou acima da média da casa. Laranja: abaixo.',
             cor_med='Cor · Margem vs Casa', casas=0, filtros=[f_topn(k + 'volume', ('d_produto', 'nome_produto'), 'Quantidade Vendida', 12)])
    p.tabela_cols(k + 'quadrante00000', X0 + 606, 1124, 594, 400,
                  [(('col', 'd_produto', 'nome_produto'), 'Produto'), (('med', 'Quantidade Vendida'), 'Unidades'), (('med', 'Margem %'), 'Margem'),
                   (('med', 'Quadrante Volume x Margem'), 'Papel do produto')],
                  'Volume × margem: o papel de cada produto', 'Âncora de lucro: volume e margem acima da média. Gerador de tráfego: volume alto, margem baixa.',
                  ordem='Quantidade Vendida')
    manchete(p, 'man4', 1536, 'Meta de quantidade', 'Título · Meta Quantidade')
    p.barras(k + 'metaqtd0000000', X0, 1596, 394, 260, ('d_periodo', 'ano'), '% Atingimento Quantidade (meses com meta)', 'Atingimento',
             'Atingimento da meta de quantidade por ano', 'Verde: ano que bateu a meta. 2019 só até setembro.', cor_med='Cor · Meta Qtd Batida',
             ordenar_cat=True, casas=1, tipo='clusteredColumnChart')
    p.tabela(k + 'tabqtd00000000', X0 + 406, 1596, LARG - 406, 260, ('d_periodo', 'ano', 'Ano'),
             [('Quantidade Vendida', 'Unidades'), ('Meta Quantidade', 'Meta'), ('% Atingimento Quantidade (meses com meta)', 'Atingimento'),
              ('Meses Batidos Quantidade', 'Meses batidos')],
             'Quantidade contra a meta, por ano', 'Atingimento e meses batidos só nos meses com meta.', ordem_cat=True)
    rodape(p, 1868, [
        'Desconto % = desconto concedido ÷ receita bruta. O maior desconto de uma venda na base é 15,8%; nenhum meio de pagamento ou turno concentra desconto.',
        'Papel do produto compara unidades e margem com a média dos produtos do recorte.',
        'Meta de quantidade: unidades vendidas ÷ meta de quantidade, só nos meses com meta (out a dez/2019 não têm meta).'])
    return p

# ================================================================== 0 · O CASO (abertura)
# Padrão "Destaques" do Panorama Consórcio: uma faixa por queixa da diretoria, texto à esquerda
# (queixa na voz do cliente, número, resposta, detalhe, onde acompanhar) e o gráfico que comprova à direita.
ANO_2019 = lambda k: f_coluna(k + 'a2019', 'd_periodo', 'ano', 0, '2019L')
ATE_2018 = lambda k: f_coluna(k + 'ate2018', 'd_periodo', 'ano', 4, '2018L')
JAN_SET = lambda k: f_coluna(k + 'mes9', 'd_periodo', 'mes', 4, '9L')

# (tema, queixa na voz da diretoria, número, resposta curta, onde acompanhar, gráfico que comprova)
QUEIXAS = [
    ('Produtos e margem', '"Não sabemos o que sustenta o lucro."', '80%',
     'da queda de margem (−0,61 pp) vem do mix: o Respiratório ganhou peso.', 'Margem e mix',
     lambda p, b, x, y, w, h: p.cascata(b + 'graf', x, y, w, h, ('Ponte Margem', 'Etapa'), 'Ponte Margem (pp)',
                                         'Margem 2019 contra 2014 (pp)', filtros=[ANO_2019(b)])),
    ('Turnos', '"O turno da noite vende menos?"', 'R$ 88,96/h',
     'a noite fatura menos no total, mas é a que mais vende por hora aberta.', 'Operação e compras',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_turno', 'nome_turno'), 'Receita por Hora', 'Receita por hora',
                                        'Receita por hora aberta', cor_med='Cor · Turno Mais Produtivo', ordenar_cat=True, casas=2,
                                        tipo='clusteredColumnChart')),
    ('Metas', '"Quando vemos a meta, o mês já acabou."', '97,5%',
     'da meta em 69 meses: 31 batidos, faltaram R$ 59.698.', 'Visão geral',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_periodo', 'ano'), '% Atingimento (meses com meta)', 'Atingimento',
                                        'Atingimento da meta por ano', cor_med='Cor · Meta Batida', ordenar_cat=True, casas=1,
                                        tipo='clusteredColumnChart')),
    ('Sazonalidade', '"Outubro é alergia? É o Outubro Rosa?"', '+22%',
     'em outubro, puxado por analgésicos e antiasmáticos. Antialérgicos caem.', 'Operação e compras',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_calendario', 'mes'), 'Receita Líquida', 'Receita',
                                        'Receita por mês, 2014 a 2018', cor_med='Cor · Outubro', ordenar_cat=True,
                                        tipo='clusteredColumnChart', filtros=[ATE_2018(b)], rotulos=False)),
    ('Descontos', '"O desconto está corroendo a margem?"', '1,01%',
     'de desconto médio, igual em todas as formas de pagamento e turnos.', 'Vendas e descontos',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('f_vendas', 'forma_pagamento'), '% da Receita Total', 'Peso na receita',
                                        'Receita por forma de pagamento', cor_med='Cor · Forma Líder', casas=1)),
    ('Fornecedores', '"Comprar é um malabarismo constante."', '42,6%',
     'da receita em Medley e EMS, sem segunda fonte para nenhum produto.', 'Operação e compras',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_fornecedor', 'nome'), '% da Receita Total', 'Peso na receita',
                                        'Os 5 maiores fornecedores', cor_med='Cor · Top 2 Fornecedores', casas=1,
                                        filtros=[f_topn(b + 'forn', ('d_fornecedor', 'nome'), '% da Receita Total', 5)])),
    ('2019', '"A receita caiu. Estávamos fechando?"', 'R$ 1.195,97/dia',
     'de janeiro a setembro de 2019, o melhor ritmo. Parou o registro, não a venda.', 'Visão geral',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_periodo', 'ano'), 'Receita por Dia Operado', 'Receita por dia',
                                        'Receita por dia, jan a set', cor_med='Cor · Ano 2019', ordenar_cat=True, casas=0,
                                        tipo='clusteredColumnChart', filtros=[JAN_SET(b)])),
    ('Calendário', '"Fim de semana muda o resultado?"', 'R$ 1.129,05/dia',
     'no fim de semana, contra R$ 1.108,24 no dia útil. Não explica a meta.', 'Operação e compras',
     lambda p, b, x, y, w, h: p.barras(b + 'graf', x, y, w, h, ('d_calendario', 'Tipo de Dia'), 'Receita Média por Tipo de Dia', 'Receita por dia',
                                        'Receita média por tipo de dia', cor=CTX, casas=0, tipo='clusteredColumnChart')),
]

def pagina_caso():
    """Abertura do case numa tela 16:9 (1280×720), sem rolagem: 8 cartões em grade 4×2."""
    p = Pagina('f0caso00000000000000', 'O caso')
    k = p.k
    p.dy, p.altura, p.ajuste = 0, 720, 'FitToPage'
    p.texto(k + 'logo0000000000', X0, 50, 300, 58, [
        [('Pharma', 24, INK, True), ('Vantage', 24, FOCO, False, 'Segoe UI Light')],
        [('ANALYTICS & MARGIN GOVERNANCE', 7, SOFT, True)]])
    p.texto(k + 'titulo00000000', X0 + 320, 48, LARG - 320, 64, [
        [('CASE · DIAGNÓSTICO ENTREGUE À DIRETORIA', 8, FOCO_TXT, True)],
        [('O que a diretoria perguntou ', 16, INK, True), ('e o que os dados mostraram', 16, FOCO, True)],
        [('Oito queixas, oito respostas com o número e o gráfico que comprovam. As páginas seguintes são o painel de acompanhamento.', 8, MUT)]])
    p.texto(k + 'legenda0000000', X0, 110, LARG, 18, [[('■ ', 9, FOCO), ('o número da resposta    ', 8, MUT),
        ('■ ', 9, CONTRA), ('o que puxa para baixo    ', 8, MUT), ('■ ', 9, CTX), ('contexto', 8, MUT)]])
    cols, gap = 4, 10
    w = (LARG - gap * (cols - 1)) // cols          # 292
    h, y0 = 276, 132
    for i, (tema, queixa, numero, resposta, onde, graf) in enumerate(QUEIXAS):
        x = X0 + (i % cols) * (w + gap); cy = y0 + (i // cols) * (h + gap)
        b = '%sq%d' % (k, i + 1)
        p.texto(b + 'moldura', x, cy, w, h, [[(' ', 6, INK)]], cartao=True)
        p.texto(b + 'texto', x + 12, cy + 6, w - 24, 102, [
            [('%d · %s' % (i + 1, tema.upper()), 7.5, FOCO_TXT, True)],
            [(queixa, 9, INK, True)],
            [(numero, 16, FOCO, True)],
            [(resposta, 8, MUT)]])
        graf(p, b, x + 4, cy + 104, w - 8, h - 108)
        # gráfico dentro do cartão: título pequeno, sem subtítulo automático, sem segunda moldura
        vc = p.vis[-1]['visual']['visualContainerObjects']
        vc['title'][0]['properties'].update({'fontSize': D(9), 'fontColor': COR(MUT), 'bold': FALSE})
        vc['subTitle'] = [{'properties': {'show': FALSE}}]
        vc['border'] = [{'properties': {'show': FALSE}}]
        vc['padding'] = [{'properties': {'top': D(2), 'bottom': D(2), 'left': D(8), 'right': D(8)}}]
    p.texto(k + 'autor000000000', X0, 702, LARG, 16, [[
        ('Lucas Delfino · linkedin.com/in/lucasdelfino-   |   85.407 vendas de 02/01/2014 a 08/10/2019, números conferidos no banco.', 7, SOFT)]])
    # mesmos nomes de visuais da 1ª versão da página: o gerador sobrescreve, não apaga
    p.texto(k + 'comoler0000000', X0, 719, 1, 1, [[(' ', 1, FUNDO)]])
    return p

# ================================================================== 5 · APÊNDICE (só na v4)
RESPOSTAS = [
    ('Quais categorias sustentam a receita e quais dão margem?',
     'Respiratório cresce e puxa a margem para baixo.',
     'Formoterol e Budesonida lideram a receita com margem perto de 20%; Paracetamol e Dipirona lideram o volume com 41% a 44%. '
     'De 2014 a 2019 a margem caiu 0,61 pp e 0,49 pp disso (80%) é mudança de mix.', 'Margem e mix · Vendas e descontos'),
    ('Existe sazonalidade? O inverno aumenta os respiratórios?',
     'Existe, mas não no inverno.',
     'Antiasmáticos caem no inverno (julho 0,58 e agosto 0,54 da média, 2014 a 2018). Anti-histamínicos têm o pico em maio (1,89). '
     'Os meses mais fortes são outubro, dezembro e janeiro; os mais fracos, julho e agosto.', 'Operação e compras · Sazonalidade'),
    ('Outubro forte: alergia de primavera ou Outubro Rosa?',
     'Nenhuma das duas.',
     'Em outubro os anti-histamínicos ficam abaixo da média (0,73). Quem puxa o mês é Paracetamol e Derivados (1,46) e Antiasmáticos (1,42). '
     'Não há na base nada que ligue o mês a campanhas.', 'Operação e compras · Sazonalidade'),
    ('O turno da noite vende mais ou menos que a manhã? Com qual ticket?',
     'Menos no total, mais por hora.',
     'A noite fatura R$ 715.626 no período, o menor total, porque tem 4 horas. Por hora aberta é a maior: R$ 88,96, contra R$ 79,70 da manhã '
     'e R$ 74,29 da tarde. O ticket da noite subiu de R$ 24,78 (2014) para R$ 31,40 (2019).', 'Operação e compras · Vendas e descontos'),
    ('A meta foi batida? Por quanto?',
     'Quase: 97,5% da meta de receita.',
     '31 de 69 meses batidos, faltaram R$ 59.698. Só 2017 fechou o ano na meta (100,0%). Em quantidade: 96,9% e 20 de 69 meses.',
     'Visão geral · Vendas e descontos'),
    ('Qual forma de pagamento domina? Isso mexe no desconto?',
     'PIX domina e o desconto não muda.',
     'PIX tem 30,6% da receita, crédito 24,9%, débito 19,5%, dinheiro 15,3% e convênio 9,8%. O desconto médio fica entre 0,95% e 1,06% em todas.',
     'Vendas e descontos'),
    ('Os descontos estão corroendo a margem?',
     'Não.',
     'O desconto médio é de cerca de 1% da receita bruta e nenhum turno concentra desconto (0,96% a 1,04%). A margem cai por mix, não por desconto.',
     'Vendas e descontos · Margem e mix'),
    ('Fornecedores: região, prazo e estoque.',
     'O prazo longo está na Neo Química; o risco está na Medley.',
     'Neo Química (Anápolis/GO) é a única fora do Sudeste e tem o maior prazo, 5 dias, com margem de 22,4%. Medley e EMS somam 42,6% da receita '
     'e nenhum produto tem segundo fornecedor. Cimed tem a pior margem (20,4%).', 'Operação e compras'),
    ('2019 caiu? Por que as metas zeraram? Tem relação com a pandemia?',
     'A captura parou, não a venda.',
     'De janeiro a setembro de 2019 a farmácia vendeu R$ 1.195,97 por dia, o melhor da série. O último registro é de 08/10/2019 e as metas de '
     'outubro a dezembro são zero. A pandemia começa em 2020, depois do fim da base.', 'Apêndice · gráfico abaixo'),
    ('Fins de semana e feriados impactam? E a meta?',
     'O fim de semana rende um pouco mais; os dias úteis não explicam a meta.',
     'Fim de semana: R$ 1.129,05 por dia e margem de 29,60%, contra R$ 1.108,24 e 28,81% no dia útil. Feriado rende menos, mas são poucos dias. '
     'A correlação entre dias úteis do mês e atingimento da meta é de −0,15: fraca.', 'Operação e compras'),
]

def pagina_respostas():
    p = Pagina('f5respostas000000005', 'Respostas do desafio')
    k = p.k
    cabecalho(p, 'Apêndice · perguntas do Data Challenge', 'O que o desafio perguntou', 'e o que os dados responderam',
              'Cada pergunta da diretoria com o veredito, o número que o sustenta e a página onde acompanhar.', [])
    w, gap, h = (LARG - 12) // 2, 12, 150
    p.dy = 0   # sem filtros nem KPIs: nada a deslocar
    for i, (perg, ver, evid, onde) in enumerate(RESPOSTAS):
        x = X0 + (i % 2) * (w + gap); y = 184 + (i // 2) * (h + gap)
        p.texto('%sresp%02d000000' % (k, i), x, y, w, h, [
            [(perg, 10, INK, True)],
            [(ver, 10, FOCO_TXT, True)],
            [(evid, 8.5, MUT)],
            [('Onde acompanhar: ' + onde, 8, SOFT)]], cartao=True)
    y = 184 + 5 * (h + gap)
    p.barras(k + 'dia2019000000', X0, y, LARG, 280, ('d_periodo', 'ano'), 'Receita por Dia Operado', 'Receita por dia',
             'Receita por dia de janeiro a setembro, ano a ano', 'Verde: 2019. Comparar só jan a set deixa os anos iguais, porque a base para em 08/10/2019.',
             cor_med='Cor · Ano 2019', ordenar_cat=True, casas=2, tipo='clusteredColumnChart',
             filtros=[f_coluna(k + 'mes9', 'd_periodo', 'mes', 4, '9L')])
    rodape(p, y + 292, [
        'Números conferidos no banco farma_xperiun.db em 09/12/2026. Índices sazonais: receita do mês ÷ média mensal da categoria, 2014 a 2018.',
        'As 19 hipóteses do Datacast e as 12 hipóteses próprias estão em docs/auditoria_hipoteses.md (com correções registradas no projeto).'])
    return p

# ------------------------------------------------------------------ navegação e gravação
def navegador(nome, y=8):
    o = {'fill': [{'properties': {'fillColor': COR('#FFFFFF'), 'transparency': D(100)}, 'selector': {'id': 'default'}},
                  {'properties': {'fillColor': COR(TINT), 'transparency': D(0)}, 'selector': {'id': 'hover'}},
                  {'properties': {'fillColor': COR(INK), 'transparency': D(0)}, 'selector': {'id': 'selected'}}],
         'outline': [{'properties': {'show': FALSE}}],
         'text': [{'properties': {'fontColor': COR(MUT), 'fontSize': D(9), 'fontFamily': S(FONTE)}, 'selector': {'id': 'default'}},
                  {'properties': {'fontColor': COR(FOCO_TXT)}, 'selector': {'id': 'hover'}},
                  {'properties': {'fontColor': COR('#FFFFFF')}, 'selector': {'id': 'selected'}}],
         'shape': [{'properties': {'tileShape': S('rectangleRounded')}}]}
    return {'$schema': VC, 'name': nome, 'position': {'x': 40, 'y': y, 'z': 20000, 'width': 1200, 'height': 36, 'tabOrder': 0},
            'visual': {'visualType': 'pageNavigator', 'objects': o,
                       'visualContainerObjects': {'background': [{'properties': {'show': FALSE}}], 'border': [{'properties': {'show': FALSE}}],
                                                  'title': [{'properties': {'show': FALSE}}]}, 'drillFilterOtherVisuals': True}}

def grava(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2); f.write('\n')

def escreve_pagina(p):
    d = os.path.join(PAGES, p.nome)
    # sobrescreve no lugar (a pasta conectada não permite apagar); nomes de visuais são fixos
    pg = {'$schema': PG, 'name': p.nome, 'displayName': p.titulo, 'displayOption': getattr(p, 'ajuste', 'FitToWidth'), 'height': p.altura, 'width': 1280,
          'objects': {'background': [{'properties': {'color': COR(FUNDO), 'transparency': D(0)}}],
                      'outspace': [{'properties': {'color': COR(FUNDO)}}]}}
    if p.sem_filtro:
        pg['visualInteractions'] = [{'source': a, 'target': b, 'type': 'NoFilter'} for a, b in p.sem_filtro]
    grava(os.path.join(d, 'page.json'), pg)
    p.vis.append(navegador(p.k + 'nav00000000000'))
    for v in p.vis: grava(os.path.join(d, 'visuals', v['name'], 'visual.json'), v)
    nomes = [v['name'] for v in p.vis]
    assert len(nomes) == len(set(nomes)) and all(len(n) <= 50 for n in nomes), p.nome
    print('%-22s %-20s %2d visuais  altura %d' % (p.nome, p.titulo, len(p.vis), p.altura))

def main():
    novas = [pagina_caso(), pagina_visao(), pagina_margem(), pagina_operacao(), pagina_vendas()]   # v5: abre com o case
    for p in novas: escreve_pagina(p)
    pj_path = os.path.join(PAGES, 'pages.json')
    with open(pj_path, encoding='utf-8') as f: pj = json.load(f)
    ids = [p.nome for p in novas]
    # v4: só as páginas novas. As 6 abas antigas ficam intactas na versão original (powerbi/), nada é apagado.
    pj['pageOrder'] = ids
    pj['activePageName'] = ids[0]
    grava(pj_path, pj)
    print('menu:', ' | '.join(pj['pageOrder']))
    # clique num visual sempre FILTRA os outros (não só realça): padrão do relatório
    rp = os.path.join(os.path.dirname(PAGES), 'report.json')
    with open(rp, encoding='utf-8') as f: rj = json.load(f)
    rj.setdefault('settings', {})['defaultFilterActionIsDataFilter'] = True
    grava(rp, rj)
    print('interação padrão: filtrar')

if __name__ == '__main__':
    main()
