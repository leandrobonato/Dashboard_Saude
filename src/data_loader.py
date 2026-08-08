"""Carregamento e preparação dos dados de ocupação hospitalar."""

from __future__ import annotations

import pandas as pd

from . import config


_SEVERIDADE = {"Normal": 0, "Atenção": 1, "Crítico": 2}


def classificar_alerta(taxa: float) -> str:
    """Classifica uma taxa de ocupação (0-1) em Normal / Atenção / Crítico."""
    if taxa >= config.LIMIAR_CRITICO:
        return "Crítico"
    if taxa >= config.LIMIAR_ATENCAO:
        return "Atenção"
    return "Normal"


def pior_alerta(*niveis: str) -> str:
    """Retorna o nível de alerta mais grave entre os informados.

    Usado para o alerta geral: um hospital com UTI lotada deve aparecer
    como Crítico mesmo que a enfermaria esteja com folga — uma média
    ponderada entre os dois esconderia a sobrecarga na UTI.
    """
    return max(niveis, key=lambda n: _SEVERIDADE[n])


def load_hospitais() -> pd.DataFrame:
    return pd.read_csv(config.HOSPITAIS_CSV)


def load_ocupacao() -> pd.DataFrame:
    df = pd.read_csv(config.OCUPACAO_CSV, parse_dates=["data"])
    return df.sort_values(["hospital_id", "data"]).reset_index(drop=True)


def load_dataset() -> pd.DataFrame:
    """Retorna o dataset combinado (ocupação diária + metadados do hospital),
    já com taxas de ocupação e nível de alerta calculados.
    """
    hospitais = load_hospitais()
    ocupacao = load_ocupacao()

    df = ocupacao.merge(hospitais, on="hospital_id", how="left")

    df["taxa_uti"] = (df["uti_ocupados"] / df["leitos_uti"]).clip(upper=1.0)
    df["taxa_enfermaria"] = (df["enfermaria_ocupados"] / df["leitos_enfermaria"]).clip(upper=1.0)
    df["taxa_geral"] = (
        (df["uti_ocupados"] + df["enfermaria_ocupados"])
        / (df["leitos_uti"] + df["leitos_enfermaria"])
    ).clip(upper=1.0)

    df["alerta_uti"] = df["taxa_uti"].apply(classificar_alerta)
    df["alerta_enfermaria"] = df["taxa_enfermaria"].apply(classificar_alerta)
    # Alerta geral = pior caso entre UTI e enfermaria (não a média/taxa combinada),
    # para que uma UTI lotada nunca fique mascarada por uma enfermaria com folga.
    df["alerta_geral"] = [
        pior_alerta(u, e) for u, e in zip(df["alerta_uti"], df["alerta_enfermaria"])
    ]

    return df


def ultimo_dia(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra o dataset apenas para a data mais recente disponível."""
    data_max = df["data"].max()
    return df[df["data"] == data_max].copy()
