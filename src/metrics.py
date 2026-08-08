"""Cálculo de KPIs, agregações por região e rankings de alerta."""

from __future__ import annotations

import pandas as pd

from . import config
from .data_loader import classificar_alerta, ultimo_dia


def kpis_gerais(df: pd.DataFrame) -> dict:
    """KPIs agregados do dia mais recente, considerando todos os hospitais."""
    atual = ultimo_dia(df)

    total_leitos_uti = atual["leitos_uti"].sum()
    total_leitos_enf = atual["leitos_enfermaria"].sum()
    total_ocup_uti = atual["uti_ocupados"].sum()
    total_ocup_enf = atual["enfermaria_ocupados"].sum()

    return {
        "data_referencia": atual["data"].max(),
        "taxa_uti": total_ocup_uti / total_leitos_uti if total_leitos_uti else 0.0,
        "taxa_enfermaria": total_ocup_enf / total_leitos_enf if total_leitos_enf else 0.0,
        "leitos_uti_livres": int(total_leitos_uti - total_ocup_uti),
        "leitos_enfermaria_livres": int(total_leitos_enf - total_ocup_enf),
        "tempo_espera_medio": float(atual["tempo_espera_medio_min"].mean()),
        "hospitais_criticos": int((atual["alerta_geral"] == "Crítico").sum()),
        "hospitais_atencao": int((atual["alerta_geral"] == "Atenção").sum()),
        "total_hospitais": int(atual["hospital_id"].nunique()),
    }


def ocupacao_por_regiao(df: pd.DataFrame) -> pd.DataFrame:
    """Demanda (ocupados) vs. capacidade (leitos) agregada por região, no dia mais recente."""
    atual = ultimo_dia(df)

    agrupado = (
        atual.groupby("regiao", as_index=False)
        .agg(
            uti_ocupados=("uti_ocupados", "sum"),
            leitos_uti=("leitos_uti", "sum"),
            enfermaria_ocupados=("enfermaria_ocupados", "sum"),
            leitos_enfermaria=("leitos_enfermaria", "sum"),
        )
    )
    agrupado["taxa_uti"] = agrupado["uti_ocupados"] / agrupado["leitos_uti"]
    agrupado["taxa_enfermaria"] = agrupado["enfermaria_ocupados"] / agrupado["leitos_enfermaria"]
    agrupado["alerta_regiao"] = agrupado["taxa_uti"].apply(classificar_alerta)

    ordem = {r: i for i, r in enumerate(config.REGIOES_ORDEM)}
    agrupado["_ordem"] = agrupado["regiao"].map(ordem)
    return agrupado.sort_values("_ordem").drop(columns="_ordem").reset_index(drop=True)


def ranking_hospitais(df: pd.DataFrame) -> pd.DataFrame:
    """Lista de hospitais no dia mais recente, ordenada por taxa geral de ocupação (desc)."""
    atual = ultimo_dia(df)
    colunas = [
        "hospital_id", "nome", "regiao", "uf", "cidade",
        "taxa_uti", "taxa_enfermaria", "taxa_geral",
        "tempo_espera_medio_min", "alerta_geral", "lat", "lon",
    ]
    return atual[colunas].sort_values("taxa_geral", ascending=False).reset_index(drop=True)


def serie_temporal_hospital(df: pd.DataFrame, hospital_id: str) -> pd.DataFrame:
    """Série histórica completa de um hospital específico, ordenada por data."""
    return df[df["hospital_id"] == hospital_id].sort_values("data").reset_index(drop=True)
