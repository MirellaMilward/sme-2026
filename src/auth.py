"""Login em popup — placeholder para a demo, não é o mecanismo de produção.

Usuário e senha fixos ("admin"/"admin") só servem para simular o gate de
acesso durante o hackathon. Em produção, tanto o Painel Gerencial quanto a
Fila Unidade se autenticariam via login institucional (SSO) da Prefeitura,
não por credencial fixa guardada em código/secrets.
"""
from __future__ import annotations

import streamlit as st

CREDENCIAIS_PADRAO_DEMO = {"admin": "admin"}


def _credenciais_validas() -> dict[str, str]:
    try:
        return dict(st.secrets.get("credenciais_demo", CREDENCIAIS_PADRAO_DEMO))
    except Exception:
        return CREDENCIAIS_PADRAO_DEMO


def exigir_login(chave_sessao: str, titulo: str) -> None:
    """Bloqueia o restante da página com um popup de login até autenticar.

    `chave_sessao` isola o acesso por contexto — por exemplo, uma chave por
    unidade selecionada, pra simular que cada unidade loga separadamente.
    """
    if st.session_state.get(chave_sessao):
        return

    @st.dialog(titulo)
    def _dialogo_login() -> None:
        st.caption(
            "Acesso restrito — nesta demo, usuário e senha são 'admin'. "
            "Em produção seria o login institucional (SSO) da Prefeitura."
        )
        login = st.text_input("Usuário", key=f"{chave_sessao}__login")
        senha = st.text_input("Senha", type="password", key=f"{chave_sessao}__senha")
        if st.button("Entrar", type="primary", key=f"{chave_sessao}__entrar"):
            if _credenciais_validas().get(login) == senha:
                st.session_state[chave_sessao] = True
                st.session_state[f"{chave_sessao}__usuario"] = login
                st.rerun()
            else:
                st.error("Usuário ou senha incorretos.")

    _dialogo_login()
    st.stop()


def usuario_logado(chave_sessao: str) -> str:
    """O usuário que autenticou nessa mesma `chave_sessao` — usado como
    autoria automática (ex.: em observações), sem pedir o nome de novo."""
    return st.session_state.get(f"{chave_sessao}__usuario", "desconhecido")
