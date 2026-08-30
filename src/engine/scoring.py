"""Aplica a régua de pontuação OFICIAL da SME (Query C) — não decide pesos.

Isolado num módulo próprio de propósito: é o único ponto do código que toca
critério legal de priorização. Se algo aqui mudar de ano para ano (e muda —
a régua foi redesenhada em 2024 e 2025), o resto do motor não precisa mudar.
"""
from __future__ import annotations

import pandas as pd


def calcular_pontuacao(
    respostas_inscricao: pd.DataFrame,
    catalogo_perguntas_do_ano: pd.DataFrame,
) -> int:
    """Soma a pontuação de uma inscrição para o ano do processo.

    respostas_inscricao: linhas da Query B de UMA inscrição (prm_id, plm_id, ipl_id fixos),
        colunas mínimas: ich_perg_id, resposta ('Sim'/'Nao').
    catalogo_perguntas_do_ano: linhas da Query C do mesmo ano,
        colunas mínimas: ich_perg_id, perg_pontuacao.
    """
    pesos = catalogo_perguntas_do_ano.set_index("ich_perg_id")["perg_pontuacao"]
    total = 0
    for _, resposta in respostas_inscricao.iterrows():
        if resposta["resposta"] == "Sim":
            total += int(pesos.get(resposta["ich_perg_id"], 0))
    return total
