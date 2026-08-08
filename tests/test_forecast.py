import pandas as pd
import pytest

from src import config
from src.data_loader import load_dataset
from src.forecast import avaliar_previsao_hospital, prever_ocupacao_hospital, prever_ocupacao_regiao


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_previsao_hospital_tem_7_dias(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    previsao = prever_ocupacao_hospital(dataset, hospital_id, tipo="uti")
    assert len(previsao) == config.DIAS_PREVISAO


def test_previsao_hospital_datas_sao_futuras_e_sequenciais(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    ultimo_dia_historico = dataset[dataset["hospital_id"] == hospital_id]["data"].max()
    previsao = prever_ocupacao_hospital(dataset, hospital_id, tipo="uti")

    assert (previsao["data"] > ultimo_dia_historico).all()
    diffs = previsao["data"].diff().dropna()
    assert (diffs == pd.Timedelta(days=1)).all()


def test_previsao_respeita_limites_de_capacidade(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    capacidade = dataset[dataset["hospital_id"] == hospital_id]["leitos_uti"].iloc[-1]
    previsao = prever_ocupacao_hospital(dataset, hospital_id, tipo="uti")

    assert (previsao["previsto"] >= 0).all()
    assert (previsao["previsto"] <= capacidade).all()


def test_previsao_alerta_e_consistente_com_taxa(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    previsao = prever_ocupacao_hospital(dataset, hospital_id, tipo="enfermaria")

    for taxa, alerta in zip(previsao["taxa_prevista"], previsao["alerta_previsto"]):
        if taxa >= config.LIMIAR_CRITICO:
            assert alerta == "Crítico"
        elif taxa >= config.LIMIAR_ATENCAO:
            assert alerta == "Atenção"
        else:
            assert alerta == "Normal"


def test_previsao_regiao_agrega_hospitais(dataset):
    regiao = dataset["regiao"].iloc[0]
    previsao = prever_ocupacao_regiao(dataset, regiao, tipo="uti")
    assert len(previsao) == config.DIAS_PREVISAO
    assert (previsao["previsto"] >= 0).all()


def test_avaliar_previsao_hospital_retorna_metricas_de_erro(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    metricas = avaliar_previsao_hospital(dataset, hospital_id, tipo="uti")

    assert metricas["disponivel"] is True
    for chave in ("mae_leitos", "rmse_leitos", "mape_pct"):
        assert metricas[chave] >= 0
    assert metricas["dias_avaliados"] == config.DIAS_PREVISAO


def test_avaliar_previsao_hospital_indisponivel_com_serie_curta_demais(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    curto = dataset[dataset["hospital_id"] == hospital_id].sort_values("data").head(10)
    metricas = avaliar_previsao_hospital(curto, hospital_id, tipo="uti")
    assert metricas["disponivel"] is False
