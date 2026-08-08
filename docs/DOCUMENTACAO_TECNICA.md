# Documentação Técnica — Dashboard de Saúde

## 1. Visão geral

Aplicação [Dash](https://dash.plotly.com/) (Python) de página única, com três abas, que lê um dataset local em CSV (`data/`), calcula indicadores e alertas de ocupação hospitalar e projeta ocupação para os próximos 7 dias por hospital.

Não há backend/API externa nem banco de dados — os dados são carregados em memória a partir dos CSVs na inicialização do processo (`app.py`, variável global `df`). Isso é uma decisão deliberada de escopo para um projeto de portfólio/demo: simplicidade de deploy (nenhuma variável de ambiente obrigatória) em troca de não refletir alterações nos dados sem reiniciar o processo.

## 2. Modelo de dados

### 2.1 `data/hospitais.csv` — metadados (dimensão)

| Coluna | Tipo | Descrição |
|---|---|---|
| `hospital_id` | string | Identificador único (`H01`..`H10`) |
| `nome` | string | Nome do hospital |
| `regiao` | string | Uma das 5 regiões do Brasil |
| `uf` | string | Sigla do estado |
| `cidade` | string | Cidade sede |
| `lat`, `lon` | float | Coordenadas para o mapa |
| `leitos_uti` | int | Capacidade total de UTI |
| `leitos_enfermaria` | int | Capacidade total de enfermaria |

### 2.2 `data/ocupacao_diaria.csv` — fatos (série temporal)

| Coluna | Tipo | Descrição |
|---|---|---|
| `data` | date (`YYYY-MM-DD`) | Dia de referência |
| `hospital_id` | string | FK para `hospitais.csv` |
| `uti_ocupados` | int | Leitos de UTI ocupados no dia |
| `enfermaria_ocupados` | int | Leitos de enfermaria ocupados no dia |
| `tempo_espera_medio_min` | float | Tempo médio de espera por atendimento (minutos) |
| `medicos_plantao` | int | Médicos escalados no dia |
| `enfermeiros_plantao` | int | Enfermeiros escalados no dia |

Ambos os arquivos são gerados por [`scripts/gerar_dados_demo.py`](../scripts/gerar_dados_demo.py), com seed fixa (`SEED = 42`) para reprodutibilidade. O gerador aplica, por hospital, um "perfil" de ocupação-base + volatilidade, uma leve tendência de alta ao longo do período e um efeito de fim de semana — o suficiente para que hospitais e regiões tenham comportamentos visivelmente diferentes no dashboard.

## 3. Arquitetura de código

```
app.py            → layout Dash + callbacks (camada de apresentação)
src/config.py     → constantes: thresholds, paths, cores, janelas de tempo
src/data_loader.py→ leitura dos CSVs, merge, cálculo de taxas e classificação de alerta
src/metrics.py    → agregações: KPIs gerais, por região, ranking, série por hospital
src/forecast.py   → previsão de 7 dias + backtest de erro (por hospital ou por região)
src/export.py     → geração de relatórios Excel/PDF a partir do dataset filtrado
src/components.py → helpers de UI (cartão de KPI, badge de alerta)
```

Fluxo de dados: `data_loader.load_dataset()` é chamado **uma vez**, na inicialização de `app.py`, produzindo um único DataFrame combinado (`df`) com todas as taxas e alertas já calculados. Os callbacks apenas filtram/agregam esse DataFrame — não há I/O de disco depois do startup.

## 4. Cálculo de taxas e alertas

Para cada linha (hospital + dia):

```
taxa_uti        = uti_ocupados / leitos_uti
taxa_enfermaria = enfermaria_ocupados / leitos_enfermaria
```

Classificação (`src/data_loader.classificar_alerta`):

| Taxa | Nível |
|---|---|
| `< 80%` | Normal |
| `80% – 95%` | Atenção |
| `≥ 95%` | Crítico |

Limiares definidos em `src/config.py` (`LIMIAR_ATENCAO = 0.80`, `LIMIAR_CRITICO = 0.95`).

**Alerta geral do hospital = pior caso entre UTI e enfermaria** (`src/data_loader.pior_alerta`), não uma média ponderada. Essa escolha é intencional: uma UTI lotada é uma situação crítica por si só, mesmo que a enfermaria do mesmo hospital tenha vagas — uma taxa combinada (ocupados totais / leitos totais) mascararia esse cenário, classificando como "Atenção" um hospital com UTI em 100%. O gráfico regional "Nível de alerta de ocupação (UTI) por região" é intencionalmente específico de UTI (não usa o alerta geral), pois o objetivo ali é comparar regiões pela pressão sobre leitos críticos.

## 5. Previsão de 7 dias (`src/forecast.py`)

Modelo **Holt-Winters** (suavização exponencial com tendência + sazonalidade), via `statsmodels.tsa.holtwinters.ExponentialSmoothing`:

1. Toma os últimos `JANELA_HISTORICO_PREVISAO` dias (padrão: 35) da série de ocupados (UTI ou enfermaria) do hospital/região;
2. Se houver pelo menos `2 × SEASONAL_PERIODS` (14) dias — o mínimo que o `statsmodels` exige para 2 ciclos completos de 7 dias —, ajusta Holt-Winters com `trend="add"` e `seasonal="add", seasonal_periods=7` (sazonalidade semanal); com séries mais curtas, cai automaticamente para Holt simples (`seasonal=None`, só tendência);
3. `resultado.forecast(7)` projeta os 7 dias seguintes;
4. Clipa o resultado entre `0` e a capacidade do hospital;
5. Classifica cada dia previsto com o mesmo threshold de alerta usado no histórico.

### 5.1 Backtest (avaliação de erro do modelo)

`avaliar_previsao_hospital`/`_avaliar_serie` fazem uma validação simples de **holdout**: dos últimos `JANELA_HISTORICO_PREVISAO` dias, os **últimos 7 são escondidos do treino** (`treino = y[:-7]`, `teste = y[-7:]`); o modelo treina só em `treino`, prevê 7 dias "no escuro" e o resultado é comparado ao `teste` real. Métricas retornadas:

- **MAE** (erro absoluto médio, em leitos);
- **RMSE** (raiz do erro quadrático médio, em leitos — penaliza mais os erros grandes que o MAE);
- **MAPE** (erro percentual médio absoluto).

Se não houver histórico suficiente (`len(serie) < 7 + 14`), `avaliar_previsao_hospital` retorna `{"disponivel": False}` em vez de forçar um cálculo com poucos pontos — a UI trata esse caso mostrando uma mensagem em vez do bloco de métricas.

**Limitações conhecidas (aceitáveis para o escopo de portfólio):**
- Não captura sazonalidade de médio/longo prazo (ex.: épocas do ano) — só o padrão semanal, dentro da janela de 35 dias disponível no dataset demo;
- O backtest é um único holdout (últimos 7 dias), não uma validação cruzada com múltiplas janelas — dá uma noção de erro típico, não uma garantia estatística;
- **Não deve ser usado para decisões operacionais/clínicas reais**, apenas para ilustrar a funcionalidade e a ideia de acompanhar o erro do modelo junto da previsão.

### 5.2 Exportação de relatórios (`src/export.py`)

Dois formatos, ambos construídos a partir do mesmo par de funções auxiliares (`_dataframe_kpis`, `_dataframe_ranking`) para garantir que Excel e PDF mostrem exatamente os mesmos números:

- **Excel** (`gerar_excel_relatorio`): `pandas.ExcelWriter` (engine `openpyxl`) escrevendo em memória (`io.BytesIO`), duas abas — `KPIs` e `Ranking Hospitais`;
- **PDF** (`gerar_pdf_relatorio`): `reportlab.platypus` (`SimpleDocTemplate` + `Table`), também em memória — título, KPIs em tabela, ranking de hospitais com a coluna "Alerta" colorida conforme `config.CORES_ALERTA`.

Os callbacks `exportar_excel`/`exportar_pdf` em `app.py` recebem o clique do botão (`Input`) e o filtro de região atual (`State`), geram os bytes e devolvem via `dcc.send_bytes` — o relatório reflete o filtro aplicado no momento do clique, não o dataset inteiro.

## 6. Mapa geográfico (`app.py::atualizar_mapa`)

Usa `plotly.express.scatter_map` (Plotly ≥ 5.24, baseado em MapLibre) com `map_style="open-street-map"` — **não requer token do Mapbox**, ao contrário do antigo `scatter_mapbox`. Cada ponto é um hospital; cor = `alerta_geral`; tamanho = `taxa_geral` (taxa combinada UTI+enfermaria, usada aqui só para dar uma noção visual de "carga total", não para classificação de alerta — ver seção 4).

## 7. Interface (Dash)

- **Layout:** `dash_bootstrap_components` (tema `FLATLY`) + CSS customizado em `assets/estilo.css`.
- **Abas** (`dbc.Tabs`): Visão Geral, Mapa de Alertas, Previsão (7 dias).
- **Callbacks principais:**
  - `atualizar_kpis`, `atualizar_grafico_demanda`, `atualizar_grafico_alertas`, `atualizar_tabela` — todos com `Input("filtro-regiao", "value")`;
  - `atualizar_mapa` — dispara ao trocar de aba (`Input("abas-principais", "active_tab")`), já que o mapa não depende do filtro de região;
  - `atualizar_previsao` — `Input`s de hospital e tipo de leito (UTI/enfermaria); também popula o bloco de métricas de backtest;
  - `exportar_excel`/`exportar_pdf` — `Input` do clique do botão + `State` do filtro de região (`prevent_initial_call=True`, já que só devem rodar quando o usuário clica).
- `server = app.server` é exposto no módulo para permitir deploy via WSGI (Gunicorn) sem depender do servidor de desenvolvimento do Dash.

## 8. Testes

`pytest` cobre os três módulos de lógica (não a camada de apresentação/callbacks do Dash, que é validada manualmente via browser):

- `tests/test_data_loader.py` — schema dos CSVs, taxas entre 0 e 1, thresholds de classificação, filtro do dia mais recente;
- `tests/test_metrics.py` — chaves dos KPIs, agregação por região, ranking ordenado, série temporal por hospital;
- `tests/test_forecast.py` — tamanho da previsão (7 dias), datas sequenciais/futuras, limites de capacidade, consistência entre taxa prevista e alerta previsto, métricas de backtest (disponíveis/indisponíveis conforme tamanho do histórico);
- `tests/test_export.py` — Excel e PDF gerados têm assinatura de arquivo válida (`PK\x03\x04` / `%PDF-`) e não quebram com dataset filtrado.

```bash
pytest -q
```

## 9. Deploy

O projeto expõe `server` (Flask/WSGI) em `app.py`, então qualquer PaaS que rode `gunicorn app:server` funciona (ver `Procfile`). Não há variáveis de ambiente obrigatórias — os dados de demonstração já estão versionados em `data/`.

Para Render especificamente, `render.yaml` na raiz do repositório já descreve o serviço completo (build, start, plano gratuito) como um *blueprint* — o botão "Deploy to Render" no README aponta para esse arquivo, então o deploy fica em poucos cliques sem precisar preencher formulário manualmente.

## 10. Extensões futuras (fora do escopo atual)

- Fonte de dados real via API (hoje é só CSV estático, carregado uma vez no boot);
- Backtest com validação cruzada (múltiplas janelas de holdout, não só os últimos 7 dias) e/ou modelo alternativo (Prophet, SARIMA) para comparação;
- Autenticação/multi-tenant para múltiplas redes hospitalares.
