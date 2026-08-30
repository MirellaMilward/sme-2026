"""Acesso ao motor central compartilhado entre TODAS as páginas e sessões.

Isolado num módulo próprio (em vez de dentro de app.py) porque o painel
operacional (src/app.py) e o painel de gestão (src/pages/1_Painel_de_Gestao.py)
precisam enxergar exatamente o mesmo motor — se cada página definisse sua
própria função @st.cache_resource, o Streamlit trataria como caches
diferentes e a gestão nunca veria o que a unidade acabou de registrar.
"""
from __future__ import annotations

import streamlit as st

from src.engine.queue_state import MotorCentral
from src.ingest import carregar_motor_real
from src.sample_data import construir_motor_exemplo

CAMINHO_DADOS_REAIS = "data/raw/Bases IC_ ClassificadoseFila"


@st.cache_resource
def _motor_sintetico() -> MotorCentral:
    return construir_motor_exemplo()


@st.cache_resource
def _motor_real(ano: int) -> MotorCentral:
    return carregar_motor_real(CAMINHO_DADOS_REAIS, ano=ano)


def obter_motor() -> MotorCentral:
    if st.session_state.get("usar_dado_real", False):
        with st.spinner("Carregando processo real de 2025 (leva alguns segundos)..."):
            return _motor_real(2025)
    return _motor_sintetico()
