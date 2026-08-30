"""Gera um cenário sintético pequeno e 100% rastreável na mão.

Serve para: (1) testes automatizados do motor, (2) demo local sem precisar
baixar os CSVs reais de 150MB+ enquanto o time ainda está plugando o loader real.

Cenário: 2 unidades (A e B), turno Integral, grupamento Berçário, 1 vaga cada.
5 crianças, algumas com opção em mais de uma unidade — o caso que testa a cascata.

Os telefones abaixo são fictícios, só para a demo: os dados reais anonimizados
do hackathon não trazem telefone (LGPD) — em produção esse campo viria do
cadastro oficial (ICH), não seria digitado aqui.
"""
from __future__ import annotations

from datetime import datetime

from src.engine.queue_state import FilaUnidade, MotorCentral
from src.models import Opcao


def construir_motor_exemplo() -> MotorCentral:
    motor = MotorCentral()

    base = datetime(2026, 8, 1, 9, 0)

    fila_a = FilaUnidade(unidade="UNI-A", turno="Integral", grupamento="Bercario", vagas_disponiveis=1)
    fila_b = FilaUnidade(unidade="UNI-B", turno="Integral", grupamento="Bercario", vagas_disponiveis=1)

    fila_a.opcoes = [
        Opcao("A-1", "aluno_001", "resp_001", "UNI-A", "Creche A", "Integral", "Bercario", 1, 90, base, telefone_contato="(21) 90000-0001"),
        Opcao("A-2", "aluno_002", "resp_002", "UNI-A", "Creche A", "Integral", "Bercario", 2, 70, base, telefone_contato="(21) 90000-0002"),
        Opcao("A-3", "aluno_003", "resp_003", "UNI-A", "Creche A", "Integral", "Bercario", 1, 50, base, telefone_contato="(21) 90000-0003"),
    ]
    fila_b.opcoes = [
        # aluno_001 também escolheu UNI-B como 2a opção — o caso de cascata:
        # se aluno_001 confirmar em UNI-A, a opção dele em UNI-B tem que liberar vaga pro aluno_004.
        Opcao("B-1", "aluno_001", "resp_001", "UNI-B", "Creche B", "Integral", "Bercario", 2, 90, base, telefone_contato="(21) 90000-0001"),
        Opcao("B-2", "aluno_004", "resp_004", "UNI-B", "Creche B", "Integral", "Bercario", 1, 60, base, telefone_contato="(21) 90000-0004"),
    ]

    motor.registrar_fila(fila_a)
    motor.registrar_fila(fila_b)
    motor.inicializar()
    return motor
