# 🏥 Dashboard de Saúde — Ocupação de Leitos Hospitalares

Dashboard interativo em **Python + Dash** para monitoramento de ocupação hospitalar: leitos de UTI e enfermaria, demanda vs. capacidade por região, alertas automáticos de sobrecarga e **previsão de ocupação para os próximos 7 dias** — com mapa geográfico dos níveis de alerta.

Projeto de portfólio construído para demonstrar competência em **BI com Python**: modelagem de dados, cálculo de indicadores, visualização interativa e um modelo simples de séries temporais aplicado a um problema de gestão em saúde.

> ⚠️ **Dados fictícios.** Todo o dataset usado neste projeto é sintético/gerado para fins demonstrativos (ver [`scripts/gerar_dados_demo.py`](scripts/gerar_dados_demo.py)). Não representa hospitais, pacientes ou secretarias de saúde reais.

---

## Índice

- [Demonstração rápida](#-demonstração-rápida-dados-já-inclusos)
- [Funcionalidades](#-funcionalidades)
- [Tecnologias utilizadas](#-tecnologias-utilizadas)
- [Estrutura do projeto](#-estrutura-do-projeto)
- [Como executar localmente](#-como-executar-localmente)
- [Publicando uma demo pública (deploy)](#-publicando-uma-demo-pública-deploy)
- [Testes automatizados](#-testes-automatizados)
- [Metodologia](#-metodologia)
- [Contribuição](#-contribuição)
- [Contato](#-contato)

---

## 🚀 Demonstração rápida (dados já inclusos)

Este repositório já vem com uma **base de dados pré-preparada** em [`data/`](data/) — não é preciso configurar banco de dados, API ou credenciais para ver o dashboard funcionando. Basta clonar e rodar (veja [Como executar localmente](#-como-executar-localmente)) que a aplicação sobe imediatamente com:

- **10 hospitais fictícios** distribuídos nas 5 regiões do Brasil;
- **45 dias de histórico diário** de ocupação de UTI e enfermaria;
- Hospitais deliberadamente configurados com diferentes perfis de ocupação (alguns tranquilos, outros já em nível de alerta), para que os alertas de sobrecarga e a previsão de 7 dias tenham algo interessante para mostrar assim que o app abre.

Se preferir gerar uma base nova (outra seed, outro período), rode `python scripts/gerar_dados_demo.py` — ele sobrescreve os CSVs em `data/` com uma nova amostra sintética.

---

## ✨ Funcionalidades

- **Ocupação de leitos por UTI/enfermaria** — indicadores (KPIs) e gráficos por hospital e por região, com filtro por região.
- **Demanda vs. capacidade por região** — leitos ocupados vs. leitos totais, com linhas de referência para os limiares de atenção e crítico.
- **Alerta de sobrecarga (thresholds configuráveis)** — cada hospital é classificado em `Normal` / `Atenção` / `Crítico` com base na maior taxa de ocupação entre UTI e enfermaria (uma UTI lotada nunca fica "escondida" atrás de uma enfermaria com folga).
- **Previsão de ocupação para 7 dias** — modelo Holt-Winters (tendência + sazonalidade semanal) por hospital (UTI ou enfermaria), com destaque para dias previstos em nível de atenção/crítico e **métricas de erro do modelo via backtest** (MAE/RMSE/MAPE), para não mostrar a previsão sem noção de confiabilidade.
- **Mapa geográfico com níveis de alerta** — todos os hospitais plotados no mapa do Brasil, coloridos pelo nível de alerta atual.
- **Exportação de relatórios** — botões para baixar o KPIs + ranking de hospitais (já considerando o filtro de região aplicado) em **Excel** ou **PDF**.

---

## 🛠 Tecnologias utilizadas

| Categoria | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Framework de dashboard | [Dash](https://dash.plotly.com/) (Plotly) + [Dash Bootstrap Components](https://dash-bootstrap-components.opensource.faculty.ai/) |
| Visualização | Plotly Express / Plotly Graph Objects (gráficos + mapa `scatter_map`, sem necessidade de token Mapbox) |
| Dados | Pandas, NumPy |
| Previsão | Holt-Winters (`statsmodels`) — tendência + sazonalidade semanal, com backtest de erro (MAE/RMSE/MAPE) |
| Relatórios | `openpyxl` (Excel) e `reportlab` (PDF) |
| Testes | Pytest |
| Deploy | Gunicorn (WSGI) — compatível com Render, Railway, Heroku-like PaaS |

---

## 📁 Estrutura do projeto

```
Dashboard_Saude/
├── app.py                       # Aplicação Dash (layout + callbacks)
├── src/
│   ├── config.py                 # Thresholds de alerta, paths, cores
│   ├── data_loader.py            # Carregamento e preparação dos dados
│   ├── metrics.py                # KPIs, agregações por região, ranking
│   ├── forecast.py               # Previsão de ocupação (7 dias) + backtest
│   ├── export.py                 # Geração de relatórios Excel/PDF
│   └── components.py             # Componentes de UI reutilizáveis
├── scripts/
│   └── gerar_dados_demo.py       # Gera o dataset sintético em data/
├── data/
│   ├── hospitais.csv             # Metadados dos hospitais (capacidade, geolocalização)
│   └── ocupacao_diaria.csv       # Série histórica diária de ocupação
├── assets/
│   └── estilo.css                # Estilos visuais do dashboard
├── tests/                        # Testes automatizados (pytest)
├── docs/
│   └── DOCUMENTACAO_TECNICA.md   # Documentação técnica detalhada
├── requirements.txt
├── Procfile                      # Deploy via Gunicorn
├── render.yaml                   # Blueprint de deploy no Render (1 clique)
└── .gitignore
```

---

## ▶️ Como executar localmente

Pré-requisitos: **Python 3.10+**.

```bash
git clone https://github.com/leandrobonato/Dashboard_Saude.git
cd Dashboard_Saude

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt

# (opcional — o repositório já vem com data/*.csv gerado)
python scripts/gerar_dados_demo.py

python app.py
```

Acesse **http://127.0.0.1:8060** no navegador.

---

## ☁️ Publicando uma demo pública (deploy)

O projeto já está pronto para deploy em qualquer PaaS compatível com Gunicorn/WSGI (Render, Railway, Fly.io etc.) — **sem nenhuma variável de ambiente obrigatória**, já que os dados de demonstração já estão versionados no repositório.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/leandrobonato/Dashboard_Saude)

- O botão acima usa o blueprint [`render.yaml`](render.yaml) já incluso no repositório (build `pip install -r requirements.txt`, start `gunicorn app:server`, plano gratuito) — o Render detecta tudo automaticamente.
- **Passo a passo manual (Render, camada gratuita), caso prefira configurar à mão:**
  1. Crie um novo *Web Service* apontando para este repositório;
  2. Build command: `pip install -r requirements.txt`;
  3. Start command: `gunicorn app:server`;
  4. Deploy — a URL pública gerada já mostra o dashboard com os dados de demonstração.

---

## ✅ Testes automatizados

```bash
pytest -q
```

Cobertura atual: carregamento/validação dos dados, cálculo de KPIs e classificação de alertas, e previsão de 7 dias (formato, limites de capacidade, consistência do alerta previsto).

---

## 📐 Metodologia

- **Alerta de sobrecarga:** `Normal` (< 80%), `Atenção` (80%–95%), `Crítico` (≥ 95%) — limiares configuráveis em [`src/config.py`](src/config.py). O alerta geral de um hospital é o **pior caso** entre UTI e enfermaria.
- **Previsão de 7 dias:** suavização exponencial Holt-Winters (tendência + sazonalidade semanal), via `statsmodels`, treinada sobre os últimos 35 dias de histórico. Cada previsão vem acompanhada de um **backtest**: o modelo é re-treinado escondendo os últimos 7 dias reais, prevê esse período "no escuro" e mede o erro (MAE/RMSE/MAPE) contra o que de fato aconteceu — uma medida honesta de confiabilidade, não só o número da previsão. Ainda assim, é um método adequado para fins demonstrativos de portfólio, **não para uso clínico/operacional real**.

Detalhes completos em [`docs/DOCUMENTACAO_TECNICA.md`](docs/DOCUMENTACAO_TECNICA.md).

---

## 🤝 Contribuição

Sugestões, issues e pull requests são bem-vindos:

1. Faça um fork do repositório;
2. Crie uma branch para sua alteração (`git checkout -b feature/minha-melhoria`);
3. Rode os testes (`pytest -q`) antes de abrir o PR;
4. Descreva claramente o que foi alterado e por quê.

Ideias de evolução: modelo de previsão ainda mais robusto (ex.: Prophet/SARIMA com validação cruzada), fonte de dados em tempo real via API, autenticação para múltiplos hospitais/tenants.

---

## 📬 Contato

**Leandro Miozzo Bonato** — Desenvolvedor de sistemas e dados, 14 anos de experiência (Oracle/PL-SQL, ERPs, Python, análise e ciência de dados).

- 💼 GitHub: [github.com/leandrobonato](https://github.com/leandrobonato)
- 🔗 LinkedIn: [linkedin.com/in/leandro-miozzo-bonato](https://linkedin.com/in/leandro-miozzo-bonato)
- ✉️ E-mail: bonato16@gmail.com

---

## 📄 Licença

Este projeto é disponibilizado para fins de portfólio e estudo. Sinta-se à vontade para usar como referência, respeitando a atribuição ao autor.
