"""Motor central: fila por unidade/turno/grupamento + cascata entre unidades.

Regra de negócio (não mexe em pontuação, só orquestra o que já é oficial):
1. A ordem da fila é só pontuação oficial (desempate por ordem de inscrição).
2. Uma opção só pode ser contatada quando está SELECIONADO (é a vez dela).
3. O prazo de resposta da família começa a contar do CONTATO, não da abertura da vaga.
4. Quando uma opção é CONFIRMADA, todas as outras opções abertas do mesmo aluno
   (em outras unidades) são canceladas em cascata, liberando vaga para o próximo.
5. Uma varredura periódica expira quem passou do prazo sem responder.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from src.feriados import dia_nao_util
from src.models import ABERTOS, Opcao, RegistroObservacao, StatusOpcao

# O prazo é por DIA, não por horário — a própria orientação é ligar em horários
# diferentes a cada tentativa, então a hora exata do contato não deve gerar
# "atraso" artificial. Toda comparação de prazo aqui é feita em granularidade
# de dia (.date()), nunca de datetime completo.
#
# "Dia útil" aqui pula sábado, domingo, feriado nacional, o feriado municipal
# do Rio e pontos facultativos do funcionalismo municipal (ver src/feriados.py
# — este último é mantido manualmente, não existe fonte aberta pra isso).


def adicionar_dias_uteis(inicio: date, dias: int) -> date:
    atual = inicio
    adicionados = 0
    while adicionados < dias:
        atual += timedelta(days=1)
        if not dia_nao_util(atual):
            adicionados += 1
    return atual


def dias_uteis_entre(inicio: date, fim: date) -> int:
    """Quantos dias úteis existem entre duas datas (exclusive-inclusive)."""
    if fim <= inicio:
        return 0
    dias = 0
    atual = inicio
    while atual < fim:
        atual += timedelta(days=1)
        if not dia_nao_util(atual):
            dias += 1
    return dias


def dias_distintos_de_tentativa(opcao: Opcao) -> list[date]:
    """Dias (não cliques) em que houve pelo menos uma tentativa de contato."""
    return sorted({t.date() for t in opcao.tentativas_contato})


def proxima_tentativa_ate(opcao: Opcao) -> date | None:
    """Dia (não horário) até quando a próxima tentativa de recontato é
    obrigatória — 1 dia útil após a última tentativa registrada."""
    if not opcao.tentativas_contato:
        return None
    return adicionar_dias_uteis(opcao.tentativas_contato[-1].date(), 1)


def recontato_atrasado(opcao: Opcao, agora: datetime) -> bool:
    """Só um alerta visual — nunca cancela a vaga por conta disso. O
    vencimento que de fato encerra a opção é sempre `prazo_limite`."""
    if opcao.status != StatusOpcao.CONTATADO:
        return False
    dia_limite = proxima_tentativa_ate(opcao)
    if dia_limite is None:
        return False
    return agora.date() > dia_limite


@dataclass
class FilaUnidade:
    unidade: str
    turno: str
    grupamento: str
    vagas_disponiveis: int
    opcoes: list[Opcao] = field(default_factory=list)

    def _ordenar(self) -> None:
        self.opcoes.sort(key=lambda o: (-o.pontuacao, o.data_criacao))

    def listar_ordenado(self) -> list[Opcao]:
        """A fila, na ordem oficial (pontuação, desempate por inscrição mais antiga)."""
        self._ordenar()
        return self.opcoes

    def vagas_ocupadas(self) -> int:
        return sum(1 for o in self.opcoes if o.status == StatusOpcao.CONFIRMADO)

    def recomputar_selecionados(self) -> list[Opcao]:
        """Promove os próximos da fila a SELECIONADO até preencher as vagas livres.

        Retorna quem acabou de ser promovido, para a unidade ser notificada.
        """
        self._ordenar()
        ocupadas_ou_em_andamento = sum(
            1
            for o in self.opcoes
            if o.status in (StatusOpcao.CONFIRMADO, StatusOpcao.SELECIONADO, StatusOpcao.CONTATADO)
        )
        vagas_livres = max(0, self.vagas_disponiveis - ocupadas_ou_em_andamento)
        promovidas: list[Opcao] = []
        for opcao in self.opcoes:
            if vagas_livres <= 0:
                break
            if opcao.status == StatusOpcao.LISTA_DE_ESPERA:
                opcao.status = StatusOpcao.SELECIONADO
                promovidas.append(opcao)
                vagas_livres -= 1
        return promovidas


class MotorCentral:
    """Mantém todas as filas e aplica a cascata entre unidades.

    É central de propósito: a retroalimentação de uma unidade (família aceitou)
    precisa liberar vaga em OUTRAS unidades imediatamente, então não pode viver
    isolada por unidade — cada unidade só enxerga a sua fatia através de
    `fila_da_unidade`.
    """

    def __init__(self) -> None:
        self.filas: dict[tuple[str, str, str], FilaUnidade] = {}
        self.opcoes_por_aluno: dict[str, list[Opcao]] = defaultdict(list)
        self.ultima_sincronizacao: datetime | None = None
        self.log_eventos: list[str] = []

    def registrar_fila(self, fila: FilaUnidade) -> None:
        self.filas[(fila.unidade, fila.turno, fila.grupamento)] = fila
        for opcao in fila.opcoes:
            self.opcoes_por_aluno[opcao.aluno_anon].append(opcao)

    def inicializar(self) -> list[str]:
        notificacoes = []
        for fila in self.filas.values():
            for opcao in fila.recomputar_selecionados():
                notificacoes.append(self._mensagem_promocao(fila, opcao))
        return notificacoes

    def marcar_contatado(self, opcao_id: str, agora: datetime) -> None:
        """1ª tentativa de contato: dispara o prazo final (3 dias úteis) E já
        conta como a tentativa do dia 1 das 3 obrigatórias (também dias úteis,
        pra manter as duas contagens na mesma régua)."""
        opcao = self._buscar(opcao_id)
        if opcao.status != StatusOpcao.SELECIONADO:
            raise ValueError("Só é possível contatar quem está com vaga selecionada.")
        opcao.status = StatusOpcao.CONTATADO
        opcao.timestamp_contato = agora
        opcao.prazo_limite = adicionar_dias_uteis(agora.date(), 3)
        opcao.tentativas_contato = [agora]
        self.log_eventos.append(
            f"{agora.isoformat()} — contato iniciado: {opcao_id} (prazo final até {opcao.prazo_limite.isoformat()})"
        )

    MAX_DIAS_TENTATIVA = 3

    def registrar_nova_tentativa(self, opcao_id: str, agora: datetime) -> None:
        """Ligar várias vezes no mesmo dia pode — fica tudo registrado no
        histórico — mas isso NÃO desobriga o contato no dia seguinte. O limite
        de 3 é em DIAS distintos com tentativa, não em número de cliques."""
        opcao = self._buscar(opcao_id)
        if opcao.status != StatusOpcao.CONTATADO:
            raise ValueError("Só é possível registrar nova tentativa de quem já está em contato.")
        dias_existentes = {t.date() for t in opcao.tentativas_contato}
        if agora.date() not in dias_existentes and len(dias_existentes) >= self.MAX_DIAS_TENTATIVA:
            raise ValueError(
                f"Já houve tentativa em {self.MAX_DIAS_TENTATIVA} dias distintos. "
                "Aguarde o prazo final ou a resposta da família."
            )
        opcao.tentativas_contato.append(agora)
        dias_apos = {t.date() for t in opcao.tentativas_contato}
        self.log_eventos.append(
            f"{agora.isoformat()} — nova tentativa de contato: {opcao_id} "
            f"({len(dias_apos)} dia(s) distinto(s), {len(opcao.tentativas_contato)} registro(s) no total)"
        )

    def adicionar_observacao(self, opcao_id: str, autor: str, unidade: str, texto: str, agora: datetime) -> None:
        """Append-only por design — não existe update nem delete aqui. Cada
        nota fica marcada com quem gravou e de qual unidade, pra auditoria."""
        opcao = self._buscar(opcao_id)
        texto = texto.strip()
        if not texto:
            raise ValueError("A observação não pode ser vazia.")
        opcao.observacoes.append(
            RegistroObservacao(autor=autor or "desconhecido", unidade=unidade, texto=texto, timestamp=agora)
        )
        self.log_eventos.append(
            f"{agora.isoformat()} — observação adicionada em {opcao_id} por {autor} ({unidade})"
        )

    def registrar_resposta(self, opcao_id: str, aceitou: bool, agora: datetime) -> list[str]:
        opcao = self._buscar(opcao_id)
        if opcao.status != StatusOpcao.CONTATADO:
            raise ValueError("Só é possível registrar resposta de quem já foi contatado.")

        chaves_afetadas: set[tuple[str, str, str]] = {(opcao.unidade, opcao.turno, opcao.grupamento)}

        if aceitou and self._ja_confirmado_em_outra_unidade(opcao):
            # Duas unidades tentaram confirmar a mesma criança quase ao mesmo tempo.
            # A retroalimentação de quem confirmou primeiro pode não ter chegado ainda
            # nesta tela — o motor central é a fonte da verdade, então esta opção
            # (mais lenta) é cancelada automaticamente em vez de criar dupla matrícula.
            opcao.status = StatusOpcao.CANCELADO_NA_CONFIRMACAO
            opcao.timestamp_resposta = agora
            self.log_eventos.append(
                f"{agora.isoformat()} — conflito: {opcao_id} tentou confirmar, mas "
                f"{opcao.aluno_anon} já tinha vaga confirmada em outra unidade"
            )
            notificacoes = self._recomputar(chaves_afetadas)
            aviso = (
                f"⚠️ CONFLITO: {opcao.aluno_anon} já havia sido confirmado em outra unidade "
                "enquanto esta ficha estava aberta. Esta opção foi cancelada automaticamente."
            )
            return [aviso, *notificacoes]

        opcao.timestamp_resposta = agora
        if aceitou:
            opcao.status = StatusOpcao.CONFIRMADO
            self.log_eventos.append(f"{agora.isoformat()} — confirmado: {opcao_id}")
            chaves_afetadas |= self._cascata_cancelar_outras_opcoes(opcao, agora)
        else:
            opcao.status = StatusOpcao.CANCELADO_PELO_SISTEMA
            self.log_eventos.append(f"{agora.isoformat()} — recusa registrada: {opcao_id}")

        return self._recomputar(chaves_afetadas)

    def _ja_confirmado_em_outra_unidade(self, opcao: Opcao) -> bool:
        return any(
            outra.status == StatusOpcao.CONFIRMADO and outra.id != opcao.id
            for outra in self.opcoes_por_aluno[opcao.aluno_anon]
        )

    def varrer_prazos_expirados(self, agora: datetime) -> list[str]:
        """Chamado periodicamente ('de tempos em tempos'). Expira quem passou do prazo."""
        chaves_afetadas: set[tuple[str, str, str]] = set()
        for fila in self.filas.values():
            for opcao in fila.opcoes:
                if (
                    opcao.status == StatusOpcao.CONTATADO
                    and opcao.prazo_limite is not None
                    and agora.date() > opcao.prazo_limite
                ):
                    opcao.status = StatusOpcao.CANCELADO_PELO_SISTEMA
                    self.log_eventos.append(
                        f"{agora.isoformat()} — prazo expirado, cancelado automaticamente: {opcao.id}"
                    )
                    chaves_afetadas.add((fila.unidade, fila.turno, fila.grupamento))
        return self._recomputar(chaves_afetadas)

    def sincronizar_se_necessario(self, agora: datetime, intervalo_minutos: int = 30) -> bool:
        """Roda a sincronização com o sistema oficial no máximo a cada
        `intervalo_minutos` — independe de quantas vezes a tela é recarregada,
        porque compara contra o relógio, não contra o rerun da página."""
        if (
            self.ultima_sincronizacao is not None
            and (agora - self.ultima_sincronizacao).total_seconds() < intervalo_minutos * 60
        ):
            return False
        from src.integracao import sincronizar_com_sistema_oficial

        sincronizar_com_sistema_oficial(self, agora)
        self.ultima_sincronizacao = agora
        return True

    def fila_da_unidade(self, unidade: str) -> list[Opcao]:
        resultado = []
        for fila in self.filas.values():
            if fila.unidade == unidade:
                resultado.extend(fila.opcoes)
        return resultado

    def filas_da_unidade(self, unidade: str) -> list[FilaUnidade]:
        """Cada (turno, grupamento) é uma fila própria, com sua própria vaga —
        é assim que a unidade precisa enxergar, não como uma lista única misturada.
        """
        filas = [fila for fila in self.filas.values() if fila.unidade == unidade]
        return sorted(filas, key=lambda f: (f.grupamento, f.turno))

    def unidades(self) -> list[str]:
        return sorted({fila.unidade for fila in self.filas.values()})

    def _cascata_cancelar_outras_opcoes(
        self, opcao_confirmada: Opcao, agora: datetime
    ) -> set[tuple[str, str, str]]:
        afetadas: set[tuple[str, str, str]] = set()
        for outra in self.opcoes_por_aluno[opcao_confirmada.aluno_anon]:
            if outra.id == opcao_confirmada.id:
                continue
            if outra.esta_aberta():
                outra.status = StatusOpcao.CANCELADO_NA_CONFIRMACAO
                afetadas.add((outra.unidade, outra.turno, outra.grupamento))
                self.log_eventos.append(
                    f"{agora.isoformat()} — cascata: opção {outra.id} cancelada "
                    f"({opcao_confirmada.aluno_anon} confirmou em {opcao_confirmada.unidade})"
                )
        return afetadas

    def _recomputar(self, chaves: set[tuple[str, str, str]]) -> list[str]:
        notificacoes = []
        for chave in chaves:
            fila = self.filas.get(chave)
            if not fila:
                continue
            for opcao in fila.recomputar_selecionados():
                notificacoes.append(self._mensagem_promocao(fila, opcao))
        return notificacoes

    @staticmethod
    def _mensagem_promocao(fila: FilaUnidade, opcao: Opcao) -> str:
        return (
            f"Unidade {fila.unidade} ({fila.turno}/{fila.grupamento}): "
            f"vaga liberada para {opcao.aluno_anon} — pontuação {opcao.pontuacao}"
        )

    def _buscar(self, opcao_id: str) -> Opcao:
        for fila in self.filas.values():
            for opcao in fila.opcoes:
                if opcao.id == opcao_id:
                    return opcao
        raise KeyError(opcao_id)
