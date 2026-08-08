import pandas as pd
import pytest

from src.data_loader import classificar_alerta, load_dataset, load_hospitais, load_ocupacao, ultimo_dia


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_load_hospitais_tem_colunas_esperadas():
    df = load_hospitais()
    esperadas = {"hospital_id", "nome", "regiao", "uf", "cidade", "lat", "lon", "leitos_uti", "leitos_enfermaria"}
    assert esperadas.issubset(df.columns)
    assert len(df) == df["hospital_id"].nunique()


def test_load_ocupacao_datas_sao_datetime():
    df = load_ocupacao()
    assert pd.api.types.is_datetime64_any_dtype(df["data"])


def test_dataset_combinado_tem_taxas_entre_0_e_1(dataset):
    for coluna in ["taxa_uti", "taxa_enfermaria", "taxa_geral"]:
        assert dataset[coluna].between(0, 1).all()


def test_dataset_combinado_tem_alertas_validos(dataset):
    niveis_validos = {"Normal", "Atenção", "Crítico"}
    assert set(dataset["alerta_geral"].unique()).issubset(niveis_validos)


@pytest.mark.parametrize(
    "taxa, esperado",
    [(0.10, "Normal"), (0.79, "Normal"), (0.80, "Atenção"), (0.94, "Atenção"), (0.95, "Crítico"), (1.0, "Crítico")],
)
def test_classificar_alerta_thresholds(taxa, esperado):
    assert classificar_alerta(taxa) == esperado


def test_ultimo_dia_retorna_apenas_data_mais_recente(dataset):
    filtrado = ultimo_dia(dataset)
    assert filtrado["data"].nunique() == 1
    assert filtrado["data"].iloc[0] == dataset["data"].max()
    assert len(filtrado) == dataset["hospital_id"].nunique()
