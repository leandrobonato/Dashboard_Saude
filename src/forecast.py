"""Previsão de ocupação para os próximos 7 dias, com avaliação de erro.

Método: Holt-Winters (suavização exponencial com tendência + sazonalidade
semanal), via `statsmodels`. Com séries curtas demais para sazonalidade
(menos de 2 ciclos completos de 7 dias), cai automaticamente para Holt
simples (só tendência).

A previsão vem acompanhada de um **backtest**: o modelo é re-treinado
escondendo os últimos 7 dias reais, prevê esse período "no escuro" e
compara com o que de fato aconteceu — dando uma medida honesta de erro
(MAE/RMSE/MAPE) em vez de mostrar a previsão sem nenhuma noção de quão
confiável ela costuma ser. Ainda assim, é um método simples, adequado para
fins demonstrativos de portfólio — não para uso clínico/operacional real.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from . import config

SEASONAL_PERIODS = 7
MIN_PONTOS_SAZONAL = 2 * SEASONAL_PERIODS  # statsmodels exige >= 2 ciclos completos


def _ajustar_modelo(y: np.ndarray):
    """Ajusta Holt-Winters (tendência + sazonalidade semanal) quando há dados
    suficientes; cai para Holt simples (só tendência) em séries curtas.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if len(y) >= MIN_PONTOS_SAZONAL:
            modelo = ExponentialSmoothing(
                y, trend="add", seasonal="add", seasonal_periods=SEASONAL_PERIODS,
                initialization_method="estimated",
            )
        else:
            modelo = ExponentialSmoothing(
                y, trend="add", seasonal=None, initialization_method="estimated",
            )
        return modelo.fit(optimized=True)


def _prever_valores(y: np.ndarray, passos: int) -> np.ndarray:
    resultado = _ajustar_modelo(y)
    return np.asarray(resultado.forecast(passos), dtype=float)


def _classificar(taxa: float) -> str:
    if taxa >= config.LIMIAR_CRITICO:
        return "Crítico"
    if taxa >= config.LIMIAR_ATENCAO:
        return "Atenção"
    return "Normal"


def _prever_serie(serie: pd.Series, datas: pd.Series, capacidade: int) -> pd.DataFrame:
    janela = min(config.JANELA_HISTORICO_PREVISAO, len(serie))
    y = serie.tail(janela).to_numpy(dtype=float)
    datas_janela = datas.tail(janela).reset_index(drop=True)

    previsto = np.clip(_prever_valores(y, config.DIAS_PREVISAO), 0, capacidade)

    ultima_data = datas_janela.iloc[-1]
    datas_futuras = pd.date_range(
        start=ultima_data + pd.Timedelta(days=1), periods=config.DIAS_PREVISAO, freq="D"
    )

    df_previsto = pd.DataFrame({
        "data": datas_futuras,
        "previsto": previsto,
        "taxa_prevista": previsto / capacidade if capacidade else 0.0,
    })
    df_previsto["alerta_previsto"] = df_previsto["taxa_prevista"].apply(_classificar)
    return df_previsto


def _avaliar_serie(serie: pd.Series, capacidade: int) -> dict:
    """Backtest: esconde os últimos DIAS_PREVISAO dias reais, prevê esse
    período com o modelo treinado só nos dias anteriores, e mede o erro
    contra o que de fato aconteceu.
    """
    dias = config.DIAS_PREVISAO
    janela = min(config.JANELA_HISTORICO_PREVISAO, len(serie))
    y = serie.tail(janela).to_numpy(dtype=float)

    if len(y) < dias + MIN_PONTOS_SAZONAL:
        return {"disponivel": False}

    treino, teste = y[:-dias], y[-dias:]
    previsto = np.clip(_prever_valores(treino, dias), 0, capacidade)
    erro = previsto - teste

    mae = float(np.mean(np.abs(erro)))
    rmse = float(np.sqrt(np.mean(erro ** 2)))
    denom = np.where(teste == 0, np.nan, teste)
    mape = float(np.nanmean(np.abs(erro) / denom) * 100)

    return {
        "disponivel": True,
        "mae_leitos": mae,
        "rmse_leitos": rmse,
        "mape_pct": mape,
        "dias_avaliados": dias,
    }


def prever_ocupacao_hospital(df: pd.DataFrame, hospital_id: str, tipo: str = "uti") -> pd.DataFrame:
    """Previsão de ocupação para os próximos 7 dias de um hospital.

    `tipo`: "uti" ou "enfermaria".
    """
    coluna_ocupados = "uti_ocupados" if tipo == "uti" else "enfermaria_ocupados"
    coluna_leitos = "leitos_uti" if tipo == "uti" else "leitos_enfermaria"

    historico = df[df["hospital_id"] == hospital_id].sort_values("data")
    capacidade = int(historico[coluna_leitos].iloc[-1])

    return _prever_serie(historico[coluna_ocupados], historico["data"], capacidade)


def avaliar_previsao_hospital(df: pd.DataFrame, hospital_id: str, tipo: str = "uti") -> dict:
    """Métricas de erro (MAE/RMSE/MAPE) do modelo para um hospital, via backtest."""
    coluna_ocupados = "uti_ocupados" if tipo == "uti" else "enfermaria_ocupados"
    coluna_leitos = "leitos_uti" if tipo == "uti" else "leitos_enfermaria"

    historico = df[df["hospital_id"] == hospital_id].sort_values("data")
    capacidade = int(historico[coluna_leitos].iloc[-1])

    return _avaliar_serie(historico[coluna_ocupados], capacidade)


def prever_ocupacao_regiao(df: pd.DataFrame, regiao: str, tipo: str = "uti") -> pd.DataFrame:
    """Previsão agregada (soma de todos os hospitais) para uma região."""
    coluna_ocupados = "uti_ocupados" if tipo == "uti" else "enfermaria_ocupados"
    coluna_leitos = "leitos_uti" if tipo == "uti" else "leitos_enfermaria"

    hist_regiao = df[df["regiao"] == regiao]
    agregado = hist_regiao.groupby("data", as_index=False).agg(
        ocupados=(coluna_ocupados, "sum"),
        leitos=(coluna_leitos, "sum"),
    ).sort_values("data")

    capacidade = int(agregado["leitos"].iloc[-1])
    return _prever_serie(agregado["ocupados"], agregado["data"], capacidade)
