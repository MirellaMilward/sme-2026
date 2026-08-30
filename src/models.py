"""Modelos de dados do motor de fila viva.

Uma Opcao é uma linha de fila: uma opção de creche escolhida por uma
criança dentro de uma inscrição (equivalente a uma linha da Query A).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class StatusOpcao(str, Enum):
    LISTA_DE_ESPERA = "Lista de espera"
    SELECIONADO = "Selecionado"  # é a vez, aguardando a unidade contatar
    CONTATADO = "Contatado"  # unidade já ligou, prazo de 3 dias úteis correndo
    CONFIRMADO = "Confirmado"  # família aceitou
    CANCELADO_NA_CONFIRMACAO = "Cancelado na confirmacao"  # outra opção do mesmo aluno foi confirmada
    CANCELADO_PELO_SISTEMA = "Cancelado pelo sistema"  # recusou explicitamente, ou prazo estourado

    @property
    def rotulo_botao(self) -> str:
        return {
            StatusOpcao.LISTA_DE_ESPERA: "Na fila de espera",
            StatusOpcao.SELECIONADO: "Aguardando contato da unidade",
            StatusOpcao.CONTATADO: "Contatado — aguardando resposta da família",
            StatusOpcao.CONFIRMADO: "Vaga confirmada",
            StatusOpcao.CANCELADO_NA_CONFIRMACAO: "Cancelado — família confirmou outra unidade",
            StatusOpcao.CANCELADO_PELO_SISTEMA: "Cancelado",
        }[self]


ABERTOS = (StatusOpcao.LISTA_DE_ESPERA, StatusOpcao.SELECIONADO, StatusOpcao.CONTATADO)


@dataclass(frozen=True)
class RegistroObservacao:
    """Uma nota de auditoria — append-only por design: não existe método em
    lugar nenhum do motor para editar ou apagar um registro já gravado."""
    autor: str
    unidade: str
    texto: str
    timestamp: datetime


@dataclass
class Opcao:
    id: str  # chave sintética: f"{prm_id}-{plm_id}-{ipl_id}-{opcao}"
    aluno_anon: str
    responsavel_anon: str
    unidade: str
    nome_unidade: str
    turno: str
    grupamento: str
    ordem_opcao: int  # 1a, 2a ... escolha da família
    pontuacao: int
    data_criacao: datetime
    status: StatusOpcao = StatusOpcao.LISTA_DE_ESPERA
    timestamp_contato: datetime | None = None  # 1º contato — dispara o prazo final
    prazo_limite: date | None = None  # DIA final (3 dias úteis do 1º contato) — não tem horário
    timestamp_resposta: datetime | None = None  # quando a opção saiu de CONTATADO (resposta ou expiração)
    tentativas_contato: list[datetime] = field(default_factory=list)  # uma por dia corrido é obrigatório
    observacoes: list[RegistroObservacao] = field(default_factory=list)  # append-only, nunca editado/apagado
    # Não existe nos dados anonimizados do hackathon (LGPD) — em produção viria
    # do cadastro oficial (ICH) no momento em que a unidade abre a ficha.
    telefone_contato: str | None = None

    def esta_aberta(self) -> bool:
        return self.status in ABERTOS
