"""Painel Gerencial — visão da SME/CRE sobre o que o motor central já processou.

Diferença de propósito em relação ao painel operacional (Fila_Unidade.py):
- Fila_Unidade responde "o que eu, unidade X, preciso fazer agora?" (ação, botão);
- esta página responde "como está a rede como um todo, e onde intervir primeiro?"
  (leitura, sem ação — gestor não opera fila de unidade específica por aqui).

Os números vêm do mesmo motor compartilhado (src/shared_state.py) — não é
um dataset separado, é o estado vivo do que as unidades já registraram.

Acesso restrito por senha simples — placeholder para a demo. Em produção,
isso seria substituído pelo login institucional (SSO) da Prefeitura, não por
uma senha fixa.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from datetime import datetime

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from src.engine.queue_state import recontato_atrasado
from src.models import StatusOpcao
from src.shared_state import CAMINHO_DADOS_REAIS, obter_motor

INTERVALO_SINCRONIZACAO_MIN = 30
SENHA_PADRAO_DEMO = "sme2026"  # só para a demo — produção usaria SSO da Prefeitura

st.set_page_config(page_title="Painel Gerencial — SME-Rio", layout="wide")

COR_MARINHO = "#0B3B60"

st.markdown(
    f"""
    <div style="background:{COR_MARINHO};padding:14px 20px;border-radius:6px;margin-bottom:18px;">
        <span style="color:white;font-size:1.4em;font-weight:600;">Prefeitura do Rio · Educação</span>
        <br><span style="color:#C9D9E8;font-size:0.95em;">Painel Gerencial — Inscrição Creche</span>
    </div>
    """,
    unsafe_allow_html=True,
)


def _exigir_acesso() -> None:
    if st.session_state.get("acesso_painel_gerencial"):
        return
    st.subheader("Acesso restrito")
    st.caption(
        "Este painel é destinado à gestão da SME/CRE. Nesta demo o acesso é por senha simples "
        "— em produção seria integrado ao login institucional (SSO) da Prefeitura, não uma senha fixa."
    )
    senha = st.text_input("Senha de acesso", type="password", key="senha_painel_gerencial")
    if st.button("Entrar"):
        try:
            senha_correta = st.secrets.get("senha_painel_gerencial", SENHA_PADRAO_DEMO)
        except Exception:
            senha_correta = SENHA_PADRAO_DEMO
        if senha == senha_correta:
            st.session_state["acesso_painel_gerencial"] = True
            st.rerun()
        else:
            st.error("Senha incorreta.")
    st.stop()


_exigir_acesso()

st.sidebar.checkbox(
    "Usar processo real 2025 (em vez do exemplo didático)",
    key="usar_dado_real",
    value=True,
    help=f"Lê os CSVs oficiais de '{CAMINHO_DADOS_REAIS}/'. Desmarque para o cenário pequeno de demonstração.",
)

st_autorefresh(interval=INTERVALO_SINCRONIZACAO_MIN * 60_000, key="ciclo_sincronizacao_gestao")

motor = obter_motor()
agora = datetime.now()
motor.varrer_prazos_expirados(agora)
motor.sincronizar_se_necessario(agora, intervalo_minutos=INTERVALO_SINCRONIZACAO_MIN)

ultima = motor.ultima_sincronizacao
st.caption(
    f"Última sincronização com o sistema oficial: {ultima.strftime('%d/%m %H:%M') if ultima else 'ainda não rodou'} "
    f"· próxima automática em até {INTERVALO_SINCRONIZACAO_MIN} min"
)

todas_opcoes = [o for fila in motor.filas.values() for o in fila.opcoes]

if not todas_opcoes:
    st.info("Nenhum dado carregado ainda.")
    st.stop()

# --- KPIs agregados ---------------------------------------------------------
total = len(todas_opcoes)
confirmados = sum(1 for o in todas_opcoes if o.status == StatusOpcao.CONFIRMADO)
cancelados_cascata = sum(1 for o in todas_opcoes if o.status == StatusOpcao.CANCELADO_NA_CONFIRMACAO)
cancelados_sistema = sum(1 for o in todas_opcoes if o.status == StatusOpcao.CANCELADO_PELO_SISTEMA)
em_aberto = sum(
    1
    for o in todas_opcoes
    if o.status in (StatusOpcao.LISTA_DE_ESPERA, StatusOpcao.SELECIONADO, StatusOpcao.CONTATADO)
)

tempos_resposta = [
    (o.timestamp_resposta - o.timestamp_contato).total_seconds() / 3600
    for o in todas_opcoes
    if o.timestamp_resposta and o.timestamp_contato
]
tempo_medio_horas = sum(tempos_resposta) / len(tempos_resposta) if tempos_resposta else None

agora_gestao = datetime.now()
recontatos_atrasados = sum(1 for o in todas_opcoes if recontato_atrasado(o, agora_gestao))

st.subheader("Visão geral da rede")
col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Opções na base", f"{total:,}".replace(",", "."))
col2.metric("Confirmadas", f"{confirmados:,}".replace(",", "."))
col3.metric("Canceladas em cascata", f"{cancelados_cascata:,}".replace(",", "."))
col4.metric("Canceladas (recusa/prazo)", f"{cancelados_sistema:,}".replace(",", "."))
col5.metric("Ainda em aberto", f"{em_aberto:,}".replace(",", "."))
col6.metric("Recontatos atrasados agora", f"{recontatos_atrasados:,}".replace(",", "."))

if tempo_medio_horas is not None:
    st.caption(
        f"Tempo médio entre contato e resposta (dados deste processo, já com o motor rodando): "
        f"~{tempo_medio_horas:.1f}h — só conta quem já teve contato registrado por aqui, "
        "não é retroativo aos anos históricos (esse dado não existe na base anonimizada)."
    )

st.divider()

# --- Ranking de unidades por gargalo (vagas ainda não preenchidas) --------
st.subheader("Unidades com maior gargalo agora")
st.caption("Gargalo = vagas do processo que ainda não foram confirmadas. Ordenado do pior para o melhor.")

linhas = []
for fila in motor.filas.values():
    ocupadas = fila.vagas_ocupadas()
    aguardando_contato = sum(1 for o in fila.opcoes if o.status == StatusOpcao.SELECIONADO)
    em_andamento = sum(1 for o in fila.opcoes if o.status == StatusOpcao.CONTATADO)
    linhas.append(
        {
            "Unidade": fila.unidade,
            "Turno": fila.turno,
            "Grupamento": fila.grupamento,
            "Vagas do processo": fila.vagas_disponiveis,
            "Confirmadas": ocupadas,
            "Aguardando 1º contato": aguardando_contato,
            "Contato em andamento": em_andamento,
            "Gargalo (vagas em aberto)": fila.vagas_disponiveis - ocupadas,
        }
    )

df_ranking = pd.DataFrame(linhas)
df_ranking = df_ranking[df_ranking["Gargalo (vagas em aberto)"] > 0]
df_ranking = df_ranking.sort_values("Gargalo (vagas em aberto)", ascending=False).head(15)

if df_ranking.empty:
    st.success("Nenhuma vaga em aberto no momento — todas as filas carregadas estão com vagas preenchidas.")
else:
    st.dataframe(df_ranking, use_container_width=True, hide_index=True)

with st.expander("Log completo do motor central"):
    for linha in motor.log_eventos[-100:]:
        st.text(linha)
    if not motor.log_eventos:
        st.caption("Nenhum evento ainda.")
