"""Dashboard de Saúde — Análise de Leitos Hospitalares.

Aplicação Dash que apresenta ocupação de leitos (UTI/enfermaria), demanda vs.
capacidade por região, alertas de sobrecarga e previsão de ocupação para os
próximos 7 dias, com um mapa geográfico dos níveis de alerta.

Dataset: sintético/demonstrativo (ver scripts/gerar_dados_demo.py), gerado
apenas para fins de portfólio — não representa dados reais.
"""

from __future__ import annotations

import dash
import dash_bootstrap_components as dbc
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, State, dash_table, dcc, html

from src import config
from src.components import badge_alerta, cartao_kpi, cor_alerta
from src.data_loader import load_dataset
from src.export import gerar_excel_relatorio, gerar_pdf_relatorio
from src.forecast import avaliar_previsao_hospital, prever_ocupacao_hospital
from src.metrics import kpis_gerais, ocupacao_por_regiao, ranking_hospitais, serie_temporal_hospital

# ---------------------------------------------------------------------------
# Dados (carregados uma vez na inicialização — dataset estático/demo)
# ---------------------------------------------------------------------------
df = load_dataset()
hospitais_opcoes = [
    {"label": f"{row.nome} ({row.uf})", "value": row.hospital_id}
    for row in ranking_hospitais(df).sort_values("nome").itertuples()
]
regioes_opcoes = [{"label": r, "value": r} for r in config.REGIOES_ORDEM]

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.FLATLY],
    title="Dashboard de Saúde — Ocupação Hospitalar",
)
server = app.server  # exposto para WSGI (gunicorn/render/etc.)


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
def cabecalho() -> html.Div:
    data_ref = df["data"].max().strftime("%d/%m/%Y")
    return html.Div(
        [
            html.H1("🏥 Dashboard de Saúde — Ocupação de Leitos Hospitalares"),
            html.P(
                f"Dados demonstrativos (sintéticos) • {df['hospital_id'].nunique()} hospitais "
                f"em {df['regiao'].nunique()} regiões • última atualização: {data_ref}"
            ),
        ],
        className="cabecalho-app",
    )


def rodape() -> html.Div:
    return html.Div(
        [
            html.Span("Dashboard de Saúde — projeto de portfólio de BI. "),
            html.Span("Dados fictícios, gerados para fins demonstrativos."),
        ],
        className="rodape-app",
    )


aba_visao_geral = dbc.Tab(
    label="Visão Geral",
    tab_id="tab-visao-geral",
    children=[
        dbc.Row(
            [
                dbc.Col(
                    [
                        dbc.Label("Filtrar por região:", className="mt-3"),
                        dcc.Dropdown(
                            id="filtro-regiao",
                            options=regioes_opcoes,
                            value=None,
                            placeholder="Todas as regiões",
                            clearable=True,
                            style={"maxWidth": "320px"},
                        ),
                    ],
                    md=8,
                ),
                dbc.Col(
                    [
                        html.Div(className="mt-3 d-none d-md-block"),
                        dbc.ButtonGroup(
                            [
                                dbc.Button("⬇ Excel", id="btn-exportar-excel", color="secondary", outline=True, size="sm"),
                                dbc.Button("⬇ PDF", id="btn-exportar-pdf", color="secondary", outline=True, size="sm"),
                            ],
                            className="mt-3",
                        ),
                        dcc.Download(id="download-excel"),
                        dcc.Download(id="download-pdf"),
                    ],
                    md=4,
                    className="text-md-end",
                ),
            ]
        ),
        html.Div(id="cartoes-kpi", className="mt-3"),
        dbc.Row(
            [
                dbc.Col(dcc.Graph(id="grafico-demanda-capacidade"), md=6),
                dbc.Col(dcc.Graph(id="grafico-alertas-regiao"), md=6),
            ],
            className="mt-2",
        ),
        html.H5("Ranking de hospitais por ocupação", className="mt-4"),
        html.Div(id="tabela-hospitais"),
    ],
)

aba_mapa = dbc.Tab(
    label="Mapa de Alertas",
    tab_id="tab-mapa",
    children=[
        html.P(
            "Cada ponto representa um hospital; a cor indica o nível de alerta "
            "de ocupação geral (UTI + enfermaria) no dia mais recente.",
            className="mt-3 text-muted",
        ),
        dcc.Graph(id="grafico-mapa", style={"height": "70vh"}),
    ],
)

aba_previsao = dbc.Tab(
    label="Previsão (7 dias)",
    tab_id="tab-previsao",
    children=[
        dbc.Row(
            [
                dbc.Col(
                    [
                        dbc.Label("Hospital:", className="mt-3"),
                        dcc.Dropdown(
                            id="filtro-hospital-previsao",
                            options=hospitais_opcoes,
                            value=hospitais_opcoes[0]["value"],
                            clearable=False,
                        ),
                    ],
                    md=6,
                ),
                dbc.Col(
                    [
                        dbc.Label("Tipo de leito:", className="mt-3"),
                        dcc.RadioItems(
                            id="filtro-tipo-leito",
                            options=[
                                {"label": " UTI", "value": "uti"},
                                {"label": " Enfermaria", "value": "enfermaria"},
                            ],
                            value="uti",
                            inline=True,
                            inputStyle={"marginRight": "6px", "marginLeft": "18px"},
                        ),
                    ],
                    md=6,
                    className="mt-3",
                ),
            ]
        ),
        dcc.Graph(id="grafico-previsao", className="mt-2"),
        html.Div(id="resumo-previsao", className="mt-2"),
        html.Div(id="metricas-previsao", className="mt-2"),
    ],
)

app.layout = html.Div(
    [
        cabecalho(),
        dbc.Container(
            [
                dbc.Tabs(
                    [aba_visao_geral, aba_mapa, aba_previsao],
                    id="abas-principais",
                    active_tab="tab-visao-geral",
                ),
            ],
            fluid=True,
        ),
        rodape(),
    ]
)


# ---------------------------------------------------------------------------
# Callbacks — Visão Geral
# ---------------------------------------------------------------------------
def _filtrar_regiao(dataframe, regiao):
    if regiao:
        return dataframe[dataframe["regiao"] == regiao]
    return dataframe


@app.callback(Output("cartoes-kpi", "children"), Input("filtro-regiao", "value"))
def atualizar_kpis(regiao):
    dados = _filtrar_regiao(df, regiao)
    kpis = kpis_gerais(dados)

    nivel_uti = "Crítico" if kpis["taxa_uti"] >= config.LIMIAR_CRITICO else (
        "Atenção" if kpis["taxa_uti"] >= config.LIMIAR_ATENCAO else "Normal"
    )
    nivel_enf = "Crítico" if kpis["taxa_enfermaria"] >= config.LIMIAR_CRITICO else (
        "Atenção" if kpis["taxa_enfermaria"] >= config.LIMIAR_ATENCAO else "Normal"
    )

    cartoes = [
        cartao_kpi("Ocupação UTI", f"{kpis['taxa_uti']*100:.1f}%", nivel_uti),
        cartao_kpi("Ocupação Enfermaria", f"{kpis['taxa_enfermaria']*100:.1f}%", nivel_enf),
        cartao_kpi("Leitos UTI livres", str(kpis["leitos_uti_livres"])),
        cartao_kpi("Tempo médio de espera", f"{kpis['tempo_espera_medio']:.0f} min"),
        cartao_kpi(
            "Hospitais em alerta",
            f"{kpis['hospitais_criticos']} críticos / {kpis['hospitais_atencao']} atenção",
            "Crítico" if kpis["hospitais_criticos"] else ("Atenção" if kpis["hospitais_atencao"] else "Normal"),
        ),
    ]
    return dbc.Row([dbc.Col(c, md=True, className="mb-2") for c in cartoes])


@app.callback(Output("grafico-demanda-capacidade", "figure"), Input("filtro-regiao", "value"))
def atualizar_grafico_demanda(regiao):
    dados = ocupacao_por_regiao(_filtrar_regiao(df, regiao) if regiao else df)

    fig = go.Figure()
    fig.add_bar(name="UTI ocupados", x=dados["regiao"], y=dados["uti_ocupados"], marker_color="#1976d2")
    fig.add_bar(name="UTI capacidade", x=dados["regiao"], y=dados["leitos_uti"], marker_color="#c5cae9", opacity=0.6)
    fig.update_layout(
        title="Demanda vs. Capacidade — UTI por região",
        barmode="overlay",
        template="plotly_white",
        legend=dict(orientation="h", y=-0.2),
        margin=dict(t=50, b=10),
    )
    return fig


@app.callback(Output("grafico-alertas-regiao", "figure"), Input("filtro-regiao", "value"))
def atualizar_grafico_alertas(regiao):
    dados = ocupacao_por_regiao(_filtrar_regiao(df, regiao) if regiao else df)
    fig = px.bar(
        dados,
        x="regiao",
        y="taxa_uti",
        color="alerta_regiao",
        color_discrete_map=config.CORES_ALERTA,
        text=dados["taxa_uti"].apply(lambda v: f"{v*100:.0f}%"),
        title="Nível de alerta de ocupação (UTI) por região",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        template="plotly_white",
        yaxis_tickformat=".0%",
        yaxis_title="Taxa de ocupação UTI",
        xaxis_title=None,
        margin=dict(t=50, b=10),
    )
    fig.add_hline(y=config.LIMIAR_ATENCAO, line_dash="dot", line_color="#F9A825")
    fig.add_hline(y=config.LIMIAR_CRITICO, line_dash="dot", line_color="#C62828")
    return fig


@app.callback(Output("tabela-hospitais", "children"), Input("filtro-regiao", "value"))
def atualizar_tabela(regiao):
    dados = ranking_hospitais(_filtrar_regiao(df, regiao) if regiao else df)

    linhas = []
    for row in dados.itertuples():
        linhas.append(
            html.Tr(
                [
                    html.Td(row.nome),
                    html.Td(f"{row.regiao} ({row.uf})"),
                    html.Td(f"{row.taxa_uti*100:.1f}%"),
                    html.Td(f"{row.taxa_enfermaria*100:.1f}%"),
                    html.Td(f"{row.tempo_espera_medio_min:.0f} min"),
                    html.Td(badge_alerta(row.alerta_geral)),
                ]
            )
        )

    return dbc.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Hospital"),
                        html.Th("Região"),
                        html.Th("Taxa UTI"),
                        html.Th("Taxa Enfermaria"),
                        html.Th("Espera média"),
                        html.Th("Alerta"),
                    ]
                )
            ),
            html.Tbody(linhas),
        ],
        bordered=False,
        striped=True,
        hover=True,
        responsive=True,
        className="bg-white rounded shadow-sm",
    )


# ---------------------------------------------------------------------------
# Callbacks — Exportação (Excel / PDF)
# ---------------------------------------------------------------------------
@app.callback(
    Output("download-excel", "data"),
    Input("btn-exportar-excel", "n_clicks"),
    State("filtro-regiao", "value"),
    prevent_initial_call=True,
)
def exportar_excel(_n_clicks, regiao):
    dados = _filtrar_regiao(df, regiao) if regiao else df
    conteudo = gerar_excel_relatorio(dados)
    nome_arquivo = f"dashboard_saude_{regiao or 'todas_regioes'}.xlsx".lower().replace(" ", "_")
    return dcc.send_bytes(conteudo, nome_arquivo)


@app.callback(
    Output("download-pdf", "data"),
    Input("btn-exportar-pdf", "n_clicks"),
    State("filtro-regiao", "value"),
    prevent_initial_call=True,
)
def exportar_pdf(_n_clicks, regiao):
    dados = _filtrar_regiao(df, regiao) if regiao else df
    conteudo = gerar_pdf_relatorio(dados, titulo_filtro=regiao or "Todas as regiões")
    nome_arquivo = f"dashboard_saude_{regiao or 'todas_regioes'}.pdf".lower().replace(" ", "_")
    return dcc.send_bytes(conteudo, nome_arquivo)


# ---------------------------------------------------------------------------
# Callback — Mapa
# ---------------------------------------------------------------------------
@app.callback(Output("grafico-mapa", "figure"), Input("abas-principais", "active_tab"))
def atualizar_mapa(_aba_ativa):
    dados = ranking_hospitais(df)

    fig = px.scatter_map(
        dados,
        lat="lat",
        lon="lon",
        color="alerta_geral",
        size="taxa_geral",
        size_max=28,
        color_discrete_map=config.CORES_ALERTA,
        hover_name="nome",
        hover_data={
            "regiao": True,
            "taxa_uti": ":.1%",
            "taxa_enfermaria": ":.1%",
            "tempo_espera_medio_min": ":.0f",
            "lat": False,
            "lon": False,
            "taxa_geral": False,
            "alerta_geral": False,
        },
        zoom=3,
        center={"lat": -14.2, "lon": -51.9},
        map_style="open-street-map",
    )
    fig.update_layout(margin=dict(t=10, b=10, l=0, r=0), legend_title_text="Alerta")
    return fig


# ---------------------------------------------------------------------------
# Callbacks — Previsão
# ---------------------------------------------------------------------------
@app.callback(
    Output("grafico-previsao", "figure"),
    Output("resumo-previsao", "children"),
    Output("metricas-previsao", "children"),
    Input("filtro-hospital-previsao", "value"),
    Input("filtro-tipo-leito", "value"),
)
def atualizar_previsao(hospital_id, tipo):
    historico = serie_temporal_hospital(df, hospital_id).tail(21)
    previsao = prever_ocupacao_hospital(df, hospital_id, tipo=tipo)
    metricas = avaliar_previsao_hospital(df, hospital_id, tipo=tipo)

    coluna_ocupados = "uti_ocupados" if tipo == "uti" else "enfermaria_ocupados"
    coluna_leitos = "leitos_uti" if tipo == "uti" else "leitos_enfermaria"
    capacidade = int(historico[coluna_leitos].iloc[-1])
    nome_hospital = historico["nome"].iloc[-1]

    fig = go.Figure()
    fig.add_scatter(
        x=historico["data"], y=historico[coluna_ocupados],
        mode="lines+markers", name="Histórico", line=dict(color="#1976d2"),
    )
    fig.add_scatter(
        x=previsao["data"], y=previsao["previsto"],
        mode="lines+markers", name="Previsão (7 dias)",
        line=dict(color="#6a1b9a", dash="dash"),
        marker=dict(color=[cor_alerta(a) for a in previsao["alerta_previsto"]], size=9),
    )
    fig.add_hline(y=capacidade, line_dash="dot", line_color="#616161", annotation_text="Capacidade total")
    fig.add_hline(
        y=capacidade * config.LIMIAR_CRITICO,
        line_dash="dot", line_color="#C62828", annotation_text="Limiar crítico",
    )
    fig.update_layout(
        title=f"{nome_hospital} — Ocupação {'UTI' if tipo == 'uti' else 'Enfermaria'}: histórico e previsão",
        template="plotly_white",
        yaxis_title="Leitos ocupados",
        legend=dict(orientation="h", y=-0.2),
        margin=dict(t=50, b=10),
    )

    dias_criticos = int((previsao["alerta_previsto"] == "Crítico").sum())
    dias_atencao = int((previsao["alerta_previsto"] == "Atenção").sum())
    if dias_criticos:
        texto = f"⚠️ Previsão indica {dias_criticos} dia(s) em nível CRÍTICO nos próximos 7 dias."
        cor = "danger"
    elif dias_atencao:
        texto = f"Previsão indica {dias_atencao} dia(s) em nível de ATENÇÃO nos próximos 7 dias."
        cor = "warning"
    else:
        texto = "Previsão dentro da normalidade para os próximos 7 dias."
        cor = "success"

    resumo = dbc.Alert(texto, color=cor, className="mt-2")

    if metricas["disponivel"]:
        bloco_metricas = html.Small(
            f"Erro do modelo (backtest nos últimos {metricas['dias_avaliados']} dias reais): "
            f"MAE {metricas['mae_leitos']:.1f} leitos • RMSE {metricas['rmse_leitos']:.1f} leitos • "
            f"MAPE {metricas['mape_pct']:.1f}%.",
            className="text-muted",
        )
    else:
        bloco_metricas = html.Small(
            "Histórico insuficiente para calcular o erro do modelo (backtest) deste hospital.",
            className="text-muted",
        )

    return fig, resumo, bloco_metricas


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=8060)
