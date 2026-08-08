"""Configurações e constantes do dashboard (thresholds de alerta, paths, cores)."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

HOSPITAIS_CSV = DATA_DIR / "hospitais.csv"
OCUPACAO_CSV = DATA_DIR / "ocupacao_diaria.csv"

# Thresholds de ocupação para classificação de alerta (percentual da capacidade).
LIMIAR_ATENCAO = 0.80
LIMIAR_CRITICO = 0.95

NIVEIS_ALERTA = ("Normal", "Atenção", "Crítico")

CORES_ALERTA = {
    "Normal": "#2E7D32",
    "Atenção": "#F9A825",
    "Crítico": "#C62828",
}

DIAS_PREVISAO = 7
JANELA_HISTORICO_PREVISAO = 35  # dias usados como base para a previsão (Holt-Winters precisa de >=2 ciclos semanais)

REGIOES_ORDEM = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
