"""Elementos de UI compartilhados entre as páginas (cabeçalho com identidade visual)."""
from __future__ import annotations

import streamlit as st

COR_MARINHO = "#0B3B60"
LOGO_SME_URL = (
    "https://educacao.prefeitura.rio/wp-content/uploads/sites/42/2025/01/"
    "RIOPREFEITURA-Educacao-horizontal-monocromatica-branco-1.png"
)


def cabecalho(subtitulo: str) -> None:
    st.markdown(
        f"""
        <div style="background:{COR_MARINHO};padding:14px 20px;border-radius:6px;
                    margin-bottom:18px;display:flex;align-items:center;gap:16px;">
            <img src="{LOGO_SME_URL}" style="height:36px;" alt="SME-Rio">
            <div>
                <span style="color:white;font-size:1.15em;font-weight:600;">Prefeitura do Rio · Educação</span>
                <br><span style="color:#C9D9E8;font-size:0.9em;">{subtitulo}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
