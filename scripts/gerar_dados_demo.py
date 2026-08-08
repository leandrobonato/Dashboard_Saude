"""
Gera o dataset demonstrativo (genérico e fictício) de ocupação hospitalar
usado pelo dashboard. Não representa dados reais de nenhum hospital ou
secretaria de saúde — apenas uma base plausível para fins de portfólio.

Uso:
    python scripts/gerar_dados_demo.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pathlib import Path

SEED = 42
DIAS_HISTORICO = 45
DATA_FINAL = pd.Timestamp("2026-08-06")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Hospitais fictícios distribuídos pelas 5 regiões do Brasil (coordenadas
# aproximadas das capitais, apenas para plotar o mapa de forma plausível).
HOSPITAIS = [
    dict(hospital_id="H01", nome="Hospital Regional Norte I", regiao="Norte", uf="AM", cidade="Manaus", lat=-3.1190, lon=-60.0217, leitos_uti=20, leitos_enfermaria=80),
    dict(hospital_id="H02", nome="Hospital Regional Norte II", regiao="Norte", uf="PA", cidade="Belém", lat=-1.4558, lon=-48.4902, leitos_uti=15, leitos_enfermaria=60),
    dict(hospital_id="H03", nome="Hospital Regional Nordeste I", regiao="Nordeste", uf="BA", cidade="Salvador", lat=-12.9777, lon=-38.5016, leitos_uti=30, leitos_enfermaria=120),
    dict(hospital_id="H04", nome="Hospital Regional Nordeste II", regiao="Nordeste", uf="PE", cidade="Recife", lat=-8.0476, lon=-34.8770, leitos_uti=25, leitos_enfermaria=100),
    dict(hospital_id="H05", nome="Hospital Regional Centro-Oeste I", regiao="Centro-Oeste", uf="GO", cidade="Goiânia", lat=-16.6869, lon=-49.2648, leitos_uti=18, leitos_enfermaria=70),
    dict(hospital_id="H06", nome="Hospital Regional Centro-Oeste II", regiao="Centro-Oeste", uf="DF", cidade="Brasília", lat=-15.7939, lon=-47.8828, leitos_uti=22, leitos_enfermaria=90),
    dict(hospital_id="H07", nome="Hospital Regional Sudeste I", regiao="Sudeste", uf="SP", cidade="São Paulo", lat=-23.5505, lon=-46.6333, leitos_uti=40, leitos_enfermaria=160),
    dict(hospital_id="H08", nome="Hospital Regional Sudeste II", regiao="Sudeste", uf="RJ", cidade="Rio de Janeiro", lat=-22.9068, lon=-43.1729, leitos_uti=35, leitos_enfermaria=140),
    dict(hospital_id="H09", nome="Hospital Regional Sul I", regiao="Sul", uf="SC", cidade="Florianópolis", lat=-27.5954, lon=-48.5480, leitos_uti=16, leitos_enfermaria=65),
    dict(hospital_id="H10", nome="Hospital Regional Sul II", regiao="Sul", uf="RS", cidade="Porto Alegre", lat=-30.0346, lon=-51.2177, leitos_uti=24, leitos_enfermaria=95),
]

# Perfil de ocupação-base por hospital (0-1) e volatilidade, para dar
# personalidade a cada unidade (algumas mais sobrecarregadas que outras).
PERFIL_OCUPACAO = {
    "H01": (0.78, 0.10), "H02": (0.65, 0.08),
    "H03": (0.88, 0.07),  # tende a alertas de sobrecarga
    "H04": (0.70, 0.09),
    "H05": (0.60, 0.10), "H06": (0.72, 0.08),
    "H07": (0.92, 0.06),  # tende a alertas de sobrecarga
    "H08": (0.75, 0.09),
    "H09": (0.55, 0.10), "H10": (0.68, 0.09),
}


def gerar_hospitais() -> pd.DataFrame:
    return pd.DataFrame(HOSPITAIS)


def gerar_ocupacao_diaria(rng: np.random.Generator) -> pd.DataFrame:
    datas = pd.date_range(end=DATA_FINAL, periods=DIAS_HISTORICO, freq="D")
    linhas = []

    for hosp in HOSPITAIS:
        base, volatilidade = PERFIL_OCUPACAO[hosp["hospital_id"]]
        # leve tendência de alta ao longo do período (~+8 p.p. no total)
        tendencia = np.linspace(0, 0.08, DIAS_HISTORICO)

        for i, data in enumerate(datas):
            efeito_fds = 0.04 if data.dayofweek >= 5 else 0.0
            ruido = rng.normal(0, volatilidade)
            taxa_uti = np.clip(base + tendencia[i] + efeito_fds + ruido, 0.20, 1.0)

            ruido_enf = rng.normal(0, volatilidade * 0.8)
            taxa_enf = np.clip(base - 0.10 + tendencia[i] * 0.7 + efeito_fds + ruido_enf, 0.15, 1.0)

            uti_ocupados = int(round(taxa_uti * hosp["leitos_uti"]))
            enfermaria_ocupados = int(round(taxa_enf * hosp["leitos_enfermaria"]))

            # tempo de espera cresce de forma não-linear conforme a UTI se aproxima da lotação
            tempo_espera = max(5, (taxa_uti ** 3) * 240 + rng.normal(0, 8))

            medicos = max(3, int(round(hosp["leitos_uti"] / 5 + rng.normal(0, 1))))
            enfermeiros = max(6, int(round(hosp["leitos_uti"] / 2 + rng.normal(0, 2))))

            linhas.append(dict(
                data=data.date().isoformat(),
                hospital_id=hosp["hospital_id"],
                uti_ocupados=min(uti_ocupados, hosp["leitos_uti"]),
                enfermaria_ocupados=min(enfermaria_ocupados, hosp["leitos_enfermaria"]),
                tempo_espera_medio_min=round(float(tempo_espera), 1),
                medicos_plantao=medicos,
                enfermeiros_plantao=enfermeiros,
            ))

    return pd.DataFrame(linhas)


def main() -> None:
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    df_hospitais = gerar_hospitais()
    df_ocupacao = gerar_ocupacao_diaria(rng)

    caminho_hospitais = DATA_DIR / "hospitais.csv"
    caminho_ocupacao = DATA_DIR / "ocupacao_diaria.csv"

    df_hospitais.to_csv(caminho_hospitais, index=False, encoding="utf-8")
    df_ocupacao.to_csv(caminho_ocupacao, index=False, encoding="utf-8")

    print(f"Gerado: {caminho_hospitais} ({len(df_hospitais)} hospitais)")
    print(f"Gerado: {caminho_ocupacao} ({len(df_ocupacao)} registros diários)")


if __name__ == "__main__":
    main()
