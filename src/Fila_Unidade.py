"""Fila Unidade — visão por unidade, uma fila numerada de verdade.

Pensado para quem opera no balcão da creche, não para um analista de dados:
- cada unidade só vê a própria fila, separada por turno + grupamento;
- a fila aparece numerada (1º, 2º, 3º...), como uma fila de verdade;
- o telefone de contato fica visível junto do nome — a ligação continua manual
  (é simulado nesta demo: dado real anonimizado não traz telefone, por LGPD);
- ações principais são botões coloridos por importância (primário = avança a
  fila); observações vivem num popup dedicado, não competindo por espaço;
- observações são APPEND-ONLY: uma vez gravada, nenhuma nota pode ser editada
  ou apagada — fica o autor, a unidade e o horário de cada uma;
- prazos são contados em DIAS, não em horário;
- o motor é COMPARTILHADO entre todas as sessões/unidades (st.cache_resource);
- identidade visual alinhada à Prefeitura do Rio / SME (azul-marinho + branco).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime

import streamlit as st
from streamlit_autorefresh import st_autorefresh

from src.auth import exigir_login, usuario_logado
from src.engine.queue_state import (
    MotorCentral,
    dias_distintos_de_tentativa,
    dias_uteis_entre,
    proxima_tentativa_ate,
    recontato_atrasado,
)
from src.models import Opcao, StatusOpcao
from src.shared_state import CAMINHO_DADOS_REAIS, obter_motor

st.set_page_config(page_title="Fila Unidade | SME-Rio", layout="wide")

COR_MARINHO = "#0B3B60"

BADGE = {
    StatusOpcao.LISTA_DE_ESPERA: ("#8A99A8", "Na fila"),
    StatusOpcao.SELECIONADO: ("#2E8B57", "Vaga aberta — ligar agora"),
    StatusOpcao.CONTATADO: ("#B8860B", "Aguardando resposta"),
    StatusOpcao.CONFIRMADO: ("#1B5E20", "Confirmado"),  # verde escuro — não confundir com o azul da marca
    StatusOpcao.CANCELADO_NA_CONFIRMACAO: ("#5B7FA6", "Confirmou em outra unidade"),  # neutro: não é um problema
    StatusOpcao.CANCELADO_PELO_SISTEMA: ("#EF9A9A", "Cancelado"),  # vermelho claro — cancelamento efetivo (recusa/prazo)
}
COR_TEXTO_CANCELADO_CLARO = "#7A1E1E"  # texto escuro sobre o vermelho claro, pra manter contraste/legibilidade


def badge_html(status: StatusOpcao) -> str:
    cor, rotulo = BADGE[status]
    # fundo claro (cancelamento) precisa de texto escuro pra manter contraste/legibilidade
    cor_texto = COR_TEXTO_CANCELADO_CLARO if status == StatusOpcao.CANCELADO_PELO_SISTEMA else "white"
    return (
        f'<span style="background:{cor};color:{cor_texto};padding:4px 12px;'
        f'border-radius:12px;font-size:0.85em;white-space:nowrap;font-weight:600;">{rotulo}</span>'
    )


def progresso_e_texto_prazo(opcao: Opcao) -> tuple[float, str]:
    """Retorna (fração já decorrida do prazo, texto em DIAS — sem horário)."""
    if not opcao.prazo_limite or not opcao.timestamp_contato:
        return 0.0, ""
    hoje = datetime.now().date()
    inicio = opcao.timestamp_contato.date()

    total_dias = dias_uteis_entre(inicio, opcao.prazo_limite) or 1
    decorridos = dias_uteis_entre(inicio, hoje)
    fracao = max(0.0, min(1.0, decorridos / total_dias))

    dias_restantes = dias_uteis_entre(hoje, opcao.prazo_limite)
    if hoje > opcao.prazo_limite:
        return fracao, "Prazo esgotado — será cancelado na próxima atualização"
    if dias_restantes == 0:
        return fracao, f"Último dia para a família responder (vence hoje, {opcao.prazo_limite.strftime('%d/%m')})"
    return fracao, f"Faltam {dias_restantes} dia(s) útil(eis) (vence em {opcao.prazo_limite.strftime('%d/%m')})"


@st.dialog("Observações")
def abrir_dialogo_observacoes(motor: MotorCentral, opcao: Opcao, autor: str) -> None:
    st.caption(f"Criança {opcao.aluno_anon} — histórico completo. Nenhuma nota pode ser editada ou apagada.")

    if not opcao.observacoes:
        st.info("Nenhuma observação registrada ainda.")
    for registro in opcao.observacoes:
        st.markdown(
            f"**{registro.autor}** · {registro.unidade} · {registro.timestamp.strftime('%d/%m/%Y %H:%M')}"
        )
        st.markdown(registro.texto)
        st.divider()

    st.markdown("**Adicionar nova observação**")
    texto = st.text_area(
        "Texto da observação", key=f"novo_obs_{opcao.id}", label_visibility="collapsed",
        placeholder="Ex.: família informou telefone novo — não altera o cadastro oficial",
    )
    if st.button("Adicionar", key=f"add_obs_{opcao.id}", type="primary"):
        try:
            motor.adicionar_observacao(opcao.id, autor=autor, unidade=opcao.unidade, texto=texto, agora=datetime.now())
            st.rerun()
        except ValueError as erro:
            st.warning(str(erro))


# --- Botões compactos: o padrão do Streamlit é grande demais para uma tela
# com várias ações lado a lado numa fila densa ---------------------------
st.markdown(
    """
    <style>
    div.stButton > button {
        padding: 0.3rem 0.8rem;
        font-size: 0.85rem;
        min-height: 0;
        line-height: 1.3;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- Cabeçalho no padrão visual da SME-Rio ---------------------------------
st.markdown(
    f"""
    <div style="background:{COR_MARINHO};padding:14px 20px;border-radius:6px;margin-bottom:18px;">
        <span style="color:white;font-size:1.4em;font-weight:600;">Prefeitura do Rio · Educação</span>
        <br><span style="color:#C9D9E8;font-size:0.95em;">Fila Unidade — Inscrição Creche</span>
    </div>
    """,
    unsafe_allow_html=True,
)

painel_escolhido = st.pills(
    "Qual painel você quer acessar?",
    ["Painel da Unidade", "Painel Gerencial"],
    default="Painel da Unidade",
    key="painel_escolhido",
)
if painel_escolhido == "Painel Gerencial":
    st.switch_page("pages/1_Painel_Gerencial.py")

st.sidebar.checkbox(
    "Usar processo real 2025 (em vez do exemplo didático)",
    key="usar_dado_real",
    value=True,
    help=f"Lê os CSVs oficiais de '{CAMINHO_DADOS_REAIS}/'. Desmarque para o cenário pequeno de demonstração.",
)

motor = obter_motor()

st.caption("A fila é a mesma pontuação oficial de sempre. O que muda é que ela se atualiza sozinha entre unidades.")

agora = datetime.now()

# Ciclo automático a cada 30 min: sincroniza com o sistema oficial (hoje um
# stub documentado, ver src/integracao.py) e roda de novo mesmo que ninguém
# esteja com a tela aberta nesse exato minuto — st_autorefresh garante o rerun.
INTERVALO_SINCRONIZACAO_MIN = 30
st_autorefresh(interval=INTERVALO_SINCRONIZACAO_MIN * 60_000, key="ciclo_sincronizacao")

for aviso in motor.varrer_prazos_expirados(agora):
    st.toast(aviso)
motor.sincronizar_se_necessario(agora, intervalo_minutos=INTERVALO_SINCRONIZACAO_MIN)

col_unidade, col_atualizar = st.columns([4, 1.3])
unidades = motor.unidades()
unidade_selecionada = col_unidade.selectbox(
    "Sua unidade", unidades, index=None, placeholder="Selecione a unidade..."
)
col_atualizar.markdown("<br>", unsafe_allow_html=True)
if col_atualizar.button("Atualizar agora", use_container_width=True):
    motor.sincronizar_se_necessario(datetime.now(), intervalo_minutos=0)
    st.rerun()

if not unidade_selecionada:
    st.info("Selecione a unidade acima para continuar.")
    st.stop()

chave_login_unidade = f"acesso_unidade__{unidade_selecionada}"
exigir_login(chave_login_unidade, titulo=f"Login — {unidade_selecionada}")

ultima = motor.ultima_sincronizacao
st.caption(
    f"Última sincronização com o sistema oficial: {ultima.strftime('%d/%m %H:%M') if ultima else 'ainda não rodou'} "
    f"· próxima automática em até {INTERVALO_SINCRONIZACAO_MIN} min"
)

modo_visualizacao = st.pills(
    "Visualização",
    ["Fila de convocação", "Já matriculados nesta unidade"],
    default="Fila de convocação",
    key="modo_visualizacao",
)

filas = motor.filas_da_unidade(unidade_selecionada)
rotulos_turma = [f"{fila.grupamento} · {fila.turno}" for fila in filas]
fila_por_rotulo = {f"{fila.grupamento} · {fila.turno}": fila for fila in filas}

turma_selecionada = None
if rotulos_turma:
    turma_selecionada = st.pills(
        "Turma",
        rotulos_turma,
        default=rotulos_turma[0],
        key=f"turma_selecionada_{unidade_selecionada}",
    )

if not filas:
    st.info("Esta unidade não tem fila registrada neste processo.")
elif turma_selecionada is None:
    st.info("Selecione uma turma acima para ver a fila.")

if modo_visualizacao == "Fila de convocação" and turma_selecionada:
    fila = fila_por_rotulo[turma_selecionada]
    ocupadas = fila.vagas_ocupadas()
    st.caption(f"{ocupadas} de {fila.vagas_disponiveis} vaga(s) preenchida(s) neste processo")

    opcoes_ordenadas = fila.listar_ordenado()

    for posicao, opcao in enumerate(opcoes_ordenadas, start=1):
        col_pos, col_info, col_status, col_acao, col_obs = st.columns([0.5, 2.3, 1.7, 3.0, 1.1])

        col_pos.markdown(f"### {posicao}º")

        col_info.markdown(
            f"**Criança {opcao.aluno_anon}**  \n"
            f"Pontuação: {opcao.pontuacao}  \n"
            f"Tel.: {opcao.telefone_contato or '—'} *(simulado)*"
        )

        col_status.markdown(badge_html(opcao.status), unsafe_allow_html=True)

        with col_acao:
            if opcao.status == StatusOpcao.SELECIONADO:
                if st.button("📞 Marcar como contatado", key=f"contatar_{opcao.id}", type="primary"):
                    motor.marcar_contatado(opcao.id, datetime.now())
                    st.rerun()

            elif opcao.status == StatusOpcao.CONTATADO:
                fracao, texto_restante = progresso_e_texto_prazo(opcao)
                st.progress(fracao, text=texto_restante)

                n_registros = len(opcao.tentativas_contato)
                dias = dias_distintos_de_tentativa(opcao)
                hoje = datetime.now()
                if recontato_atrasado(opcao, hoje):
                    st.error(
                        f"Recontato atrasado — última tentativa foi em {dias[-1].strftime('%d/%m')}. "
                        "Obrigatório tentar de novo hoje (não cancela a vaga, mas fica registrado)."
                    )
                else:
                    prox = proxima_tentativa_ate(opcao)
                    st.caption(
                        f"Tentativas: {len(dias)}/3 dias distintos ({n_registros} registro(s) no total) "
                        f"— próximo dia obrigatório até {prox.strftime('%d/%m') if prox else '—'}"
                    )

                ja_e_dia_contabilizado = hoje.date() in dias
                limite_de_dias_atingido = len(dias) >= 3
                if limite_de_dias_atingido and not ja_e_dia_contabilizado:
                    st.caption("Já houve tentativa em 3 dias distintos — só falta a resposta ou o prazo final vencer.")
                elif st.button("☎️ Registrar nova tentativa hoje", key=f"tentativa_{opcao.id}"):
                    try:
                        motor.registrar_nova_tentativa(opcao.id, hoje)
                    except ValueError as erro:
                        st.warning(str(erro))
                    st.rerun()

                sub_col1, sub_col2 = st.columns(2)
                if sub_col1.button("✅ Aceitou", key=f"aceitou_{opcao.id}", type="primary"):
                    resultado = motor.registrar_resposta(opcao.id, aceitou=True, agora=datetime.now())
                    if resultado and resultado[0].startswith("⚠️ CONFLITO"):
                        st.error(resultado[0])
                    st.rerun()
                if sub_col2.button("❌ Não aceitou", key=f"recusou_{opcao.id}"):
                    motor.registrar_resposta(opcao.id, aceitou=False, agora=datetime.now())
                    st.rerun()

        with col_obs:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button(f"🗒 Obs ({len(opcao.observacoes)})", key=f"obs_btn_{opcao.id}", use_container_width=True):
                abrir_dialogo_observacoes(motor, opcao, autor=usuario_logado(chave_login_unidade))

elif modo_visualizacao == "Já matriculados nesta unidade" and turma_selecionada:
    fila = fila_por_rotulo[turma_selecionada]
    matriculados = [o for o in fila.opcoes if o.status == StatusOpcao.CONFIRMADO]
    st.subheader(f"Crianças confirmadas — {fila.grupamento} · {fila.turno}")
    if not matriculados:
        st.caption("Nenhuma matrícula confirmada ainda nesta turma.")
    for opcao in matriculados:
        linha = f"- Criança {opcao.aluno_anon} — pontuação {opcao.pontuacao}"
        if opcao.observacoes:
            linha += f" — {len(opcao.observacoes)} observação(ões) registrada(s)"
        st.markdown(linha)

with st.expander("Log do motor central (auditoria)"):
    for linha in motor.log_eventos[-40:]:
        st.text(linha)
    if not motor.log_eventos:
        st.caption("Nenhum evento ainda.")
