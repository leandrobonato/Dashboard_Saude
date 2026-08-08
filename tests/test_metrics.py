import pytest

from src.data_loader import load_dataset
from src.metrics import kpis_gerais, ocupacao_por_regiao, ranking_hospitais, serie_temporal_hospital


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_kpis_gerais_tem_chaves_esperadas(dataset):
    kpis = kpis_gerais(dataset)
    esperadas = {
        "data_referencia", "taxa_uti", "taxa_enfermaria", "leitos_uti_livres",
        "leitos_enfermaria_livres", "tempo_espera_medio", "hospitais_criticos",
        "hospitais_atencao", "total_hospitais",
    }
    assert esperadas.issubset(kpis.keys())
    assert kpis["total_hospitais"] == dataset["hospital_id"].nunique()
    assert 0 <= kpis["taxa_uti"] <= 1


def test_ocupacao_por_regiao_cobre_todas_regioes(dataset):
    agrupado = ocupacao_por_regiao(dataset)
    assert set(agrupado["regiao"]) == set(dataset["regiao"].unique())
    assert (agrupado["uti_ocupados"] <= agrupado["leitos_uti"]).all()


def test_ranking_hospitais_ordenado_desc(dataset):
    ranking = ranking_hospitais(dataset)
    assert list(ranking["taxa_geral"]) == sorted(ranking["taxa_geral"], reverse=True)
    assert ranking["hospital_id"].nunique() == len(ranking)


def test_serie_temporal_hospital_filtra_corretamente(dataset):
    hospital_id = dataset["hospital_id"].iloc[0]
    serie = serie_temporal_hospital(dataset, hospital_id)
    assert (serie["hospital_id"] == hospital_id).all()
    assert serie["data"].is_monotonic_increasing
