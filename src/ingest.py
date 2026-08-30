"""Carrega os CSVs reais do repositório oficial (CIT-SME-RJ/dadoscreche) e monta
as FilaUnidade do motor central — sem inventar nenhum dado que não exista.

Uso típico (rápido, para demo — filtra por ano e opcionalmente por unidade):

    from src.ingest import carregar_motor_real
    motor = carregar_motor_real(caminho_base="/tmp/dadoscreche/Bases IC_ ClassificadoseFila",
                                  ano=2025, unidades=["101601", "102502"])

Decisões conscientes, documentadas para não serem esquecidas na pressa do dia:

1. `vagas_disponiveis` por (unidade, turno, grupamento) não existe como coluna pronta.
   Usamos como proxy o número de opções com situacao == "Confirmado" naquele grupo
   no processo real — é a contagem de vagas que de fato foram ocupadas historicamente,
   a melhor aproximação disponível sem inventar número.
2. A pontuação é somada só a partir de Query B (respostas == 'Sim') × Query C
   (peso vigente NAQUELE ano) — nunca um valor fixo entre anos.
3. Query B tem 4,3M linhas — lida em blocos (chunksize) e filtrada por ano
   antes de qualquer merge, para não estourar memória em notebook comum.
4. Telefone é SIMULADO (hash determinístico do responsavel_anon) — o dado real
   anonimizado não traz esse campo (LGPD). A UI deixa isso explícito.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from src.engine.queue_state import FilaUnidade, MotorCentral
from src.engine.scoring import calcular_pontuacao
from src.models import Opcao, StatusOpcao


def _telefone_simulado(responsavel_anon: str) -> str:
    digitos = str(int(hashlib.sha256(responsavel_anon.encode()).hexdigest(), 16))[-8:]
    return f"(21) 9{digitos[:4]}-{digitos[4:]}"

NOME_QUERY_A = "01_QueryA_InscricoesPorAno.csv.gz"
NOME_QUERY_B = "02_QueryB_RespostasSocioEconomicas.csv.gz"
NOME_QUERY_C = "03_QueryC_PerguntasComDescricao.csv"


def _carregar_query_a(caminho_base: Path, ano: int, unidades: list[str] | None) -> pd.DataFrame:
    df = pd.read_csv(caminho_base / NOME_QUERY_A, sep=";", encoding="utf-8-sig")
    df = df[df["ano"] == ano]
    if unidades:
        df = df[df["unidade"].astype(str).isin(unidades)]
    df["data_criacao"] = pd.to_datetime(df["data_criacao"])
    # dado real vem com espaço sobrando em alguns valores (ex.: "Maternal II ")
    # — sem isso, vira um grupamento "diferente" por acidente de digitação na origem.
    for coluna in ("grupamento", "horario", "nome_unidade"):
        df[coluna] = df[coluna].str.strip()
    return df


def _pontuacao_por_inscricao(caminho_base: Path, ano: int, ipl_ids: set[int]) -> pd.Series:
    """Soma pontuação por (prm_id, plm_id, ipl_id), lendo Query B em blocos."""
    catalogo = pd.read_csv(caminho_base / NOME_QUERY_C, sep=";", encoding="utf-8-sig")
    catalogo_do_ano = catalogo[catalogo["ano"] == ano]
    pesos = catalogo_do_ano.set_index("ich_perg_id")["perg_pontuacao"]

    acumulado: dict[tuple[int, int, int], int] = {}
    for bloco in pd.read_csv(
        caminho_base / NOME_QUERY_B, sep=";", encoding="utf-8-sig", chunksize=500_000
    ):
        bloco = bloco[(bloco["ano"] == ano) & (bloco["ipl_id"].isin(ipl_ids)) & (bloco["resposta"] == "Sim")]
        if bloco.empty:
            continue
        bloco["peso"] = bloco["ich_perg_id"].map(pesos).fillna(0).astype(int)
        for chave, peso in zip(
            zip(bloco["prm_id"], bloco["plm_id"], bloco["ipl_id"]), bloco["peso"]
        ):
            acumulado[chave] = acumulado.get(chave, 0) + int(peso)

    return pd.Series(acumulado, name="pontuacao")


def carregar_motor_real(
    caminho_base: str | Path,
    ano: int,
    unidades: list[str] | None = None,
) -> MotorCentral:
    caminho_base = Path(caminho_base)
    query_a = _carregar_query_a(caminho_base, ano, unidades)

    pontuacoes = _pontuacao_por_inscricao(caminho_base, ano, set(query_a["ipl_id"]))
    query_a["chave_inscricao"] = list(zip(query_a["prm_id"], query_a["plm_id"], query_a["ipl_id"]))
    query_a["pontuacao"] = query_a["chave_inscricao"].map(pontuacoes).fillna(0).astype(int)

    motor = MotorCentral()
    agrupado = query_a.groupby(["unidade", "nome_unidade", "horario", "grupamento"])
    for (unidade, nome_unidade, turno, grupamento), grupo in agrupado:
        vagas = int((grupo["situacao"] == "Confirmado").sum())
        if vagas == 0:
            continue  # sem vaga confirmada historicamente, não há o que simular aqui
        fila = FilaUnidade(unidade=str(unidade), turno=turno, grupamento=grupamento, vagas_disponiveis=vagas)
        for _, linha in grupo.iterrows():
            fila.opcoes.append(
                Opcao(
                    id=f"{linha['prm_id']}-{linha['plm_id']}-{linha['ipl_id']}-{linha['opcao']}",
                    aluno_anon=linha["aluno_anon"],
                    responsavel_anon=linha["responsavel_anon"],
                    unidade=str(unidade),
                    nome_unidade=nome_unidade,
                    turno=turno,
                    grupamento=grupamento,
                    ordem_opcao=int(linha["opcao"]),
                    pontuacao=int(linha["pontuacao"]),
                    data_criacao=linha["data_criacao"],
                    status=StatusOpcao.LISTA_DE_ESPERA,
                    telefone_contato=_telefone_simulado(linha["responsavel_anon"]),
                )
            )
        motor.registrar_fila(fila)

    motor.inicializar()
    return motor


if __name__ == "__main__":
    import sys

    caminho = sys.argv[1] if len(sys.argv) > 1 else "/tmp/dadoscreche/Bases IC_ ClassificadoseFila"
    ano = int(sys.argv[2]) if len(sys.argv) > 2 else 2025
    motor = carregar_motor_real(caminho, ano=ano)
    print(f"Unidades carregadas: {len(motor.unidades())}")
    print(f"Total de opções: {sum(len(f.opcoes) for f in motor.filas.values())}")
