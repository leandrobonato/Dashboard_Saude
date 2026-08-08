"""Componentes de UI reutilizáveis (cartões de KPI, badges de alerta)."""

from __future__ import annotations

from dash import html

from . import config

_CLASSE_ALERTA = {
    "Normal": "alerta-normal",
    "Atenção": "alerta-atencao",
    "Crítico": "alerta-critico",
}


def cartao_kpi(rotulo: str, valor: str, nivel_alerta: str | None = None) -> html.Div:
    classe_extra = _CLASSE_ALERTA.get(nivel_alerta, "")
    return html.Div(
        [
            html.Div(valor, className="valor-kpi"),
            html.Div(rotulo, className="rotulo-kpi"),
        ],
        className=f"cartao-kpi {classe_extra}".strip(),
    )


def badge_alerta(nivel: str) -> html.Span:
    return html.Span(nivel, className=f"badge-alerta badge-{nivel}")


def cor_alerta(nivel: str) -> str:
    return config.CORES_ALERTA.get(nivel, "#999999")
