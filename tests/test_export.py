import pytest

from src.data_loader import load_dataset
from src.export import gerar_excel_relatorio, gerar_pdf_relatorio


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_gerar_excel_relatorio_produz_xlsx_valido(dataset):
    conteudo = gerar_excel_relatorio(dataset)
    assert len(conteudo) > 0
    assert conteudo[:2] == b"PK"  # assinatura de arquivo zip (xlsx é um zip)


def test_gerar_pdf_relatorio_produz_pdf_valido(dataset):
    conteudo = gerar_pdf_relatorio(dataset, titulo_filtro="Todas as regiões")
    assert len(conteudo) > 0
    assert conteudo[:5] == b"%PDF-"


def test_gerar_excel_relatorio_filtrado_por_regiao(dataset):
    filtrado = dataset[dataset["regiao"] == dataset["regiao"].iloc[0]]
    conteudo = gerar_excel_relatorio(filtrado)
    assert conteudo[:2] == b"PK"
