"""Geração de relatórios exportáveis (Excel e PDF) a partir do dataset filtrado.

Usados pelos botões "Exportar" da aba Visão Geral do dashboard — o relatório
reflete o filtro de região aplicado no momento do clique.
"""

from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import CORES_ALERTA
from .metrics import kpis_gerais, ranking_hospitais


def _dataframe_kpis(dados: pd.DataFrame) -> pd.DataFrame:
    kpis = kpis_gerais(dados)
    linhas = [
        ("Data de referência", kpis["data_referencia"].strftime("%d/%m/%Y")),
        ("Ocupação UTI", f"{kpis['taxa_uti'] * 100:.1f}%"),
        ("Ocupação Enfermaria", f"{kpis['taxa_enfermaria'] * 100:.1f}%"),
        ("Leitos UTI livres", kpis["leitos_uti_livres"]),
        ("Leitos Enfermaria livres", kpis["leitos_enfermaria_livres"]),
        ("Tempo médio de espera (min)", f"{kpis['tempo_espera_medio']:.0f}"),
        ("Hospitais em nível crítico", kpis["hospitais_criticos"]),
        ("Hospitais em nível de atenção", kpis["hospitais_atencao"]),
        ("Total de hospitais considerados", kpis["total_hospitais"]),
    ]
    return pd.DataFrame(linhas, columns=["Indicador", "Valor"])


def _dataframe_ranking(dados: pd.DataFrame) -> pd.DataFrame:
    ranking = ranking_hospitais(dados)
    return pd.DataFrame({
        "Hospital": ranking["nome"],
        "Região": ranking["regiao"] + " (" + ranking["uf"] + ")",
        "Taxa UTI": (ranking["taxa_uti"] * 100).round(1).astype(str) + "%",
        "Taxa Enfermaria": (ranking["taxa_enfermaria"] * 100).round(1).astype(str) + "%",
        "Espera média (min)": ranking["tempo_espera_medio_min"].round(0).astype(int),
        "Alerta": ranking["alerta_geral"],
    })


def gerar_excel_relatorio(dados: pd.DataFrame) -> bytes:
    """Gera um relatório em Excel (aba de KPIs + aba de ranking de hospitais)."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _dataframe_kpis(dados).to_excel(writer, sheet_name="KPIs", index=False)
        _dataframe_ranking(dados).to_excel(writer, sheet_name="Ranking Hospitais", index=False)
    return buffer.getvalue()


def gerar_pdf_relatorio(dados: pd.DataFrame, titulo_filtro: str = "Todas as regiões") -> bytes:
    """Gera um relatório em PDF (resumo executivo: KPIs + ranking de hospitais)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    estilos = getSampleStyleSheet()
    elementos = []

    elementos.append(Paragraph("Dashboard de Saúde — Relatório de Ocupação Hospitalar", estilos["Title"]))
    elementos.append(Paragraph(
        f"Filtro: {titulo_filtro} • Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}",
        estilos["Normal"],
    ))
    elementos.append(Spacer(1, 0.5 * cm))

    kpis_df = _dataframe_kpis(dados)
    tabela_kpis = Table([kpis_df.columns.tolist()] + kpis_df.values.tolist(), hAlign="LEFT")
    tabela_kpis.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d47a1")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f8")]),
    ]))
    elementos.append(Paragraph("Indicadores gerais", estilos["Heading2"]))
    elementos.append(tabela_kpis)
    elementos.append(Spacer(1, 0.7 * cm))

    ranking_df = _dataframe_ranking(dados)
    tabela_ranking = Table(
        [ranking_df.columns.tolist()] + ranking_df.values.tolist(), hAlign="LEFT", repeatRows=1
    )
    estilo_ranking = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d47a1")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
    ]
    for i, alerta in enumerate(ranking_df["Alerta"], start=1):
        cor = colors.HexColor(CORES_ALERTA.get(alerta, "#999999"))
        estilo_ranking.append(("TEXTCOLOR", (5, i), (5, i), cor))
        estilo_ranking.append(("FONTNAME", (5, i), (5, i), "Helvetica-Bold"))
    tabela_ranking.setStyle(TableStyle(estilo_ranking))

    elementos.append(Paragraph("Ranking de hospitais por ocupação", estilos["Heading2"]))
    elementos.append(tabela_ranking)
    elementos.append(Spacer(1, 0.7 * cm))
    elementos.append(Paragraph(
        "Dados fictícios/sintéticos, gerados para fins demonstrativos de portfólio "
        "— não representam hospitais ou pacientes reais.",
        estilos["Italic"],
    ))

    doc.build(elementos)
    return buffer.getvalue()
