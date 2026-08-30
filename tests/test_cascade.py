"""Testes do motor com o cenário sintético rastreável na mão (src/sample_data.py).

Cenário:
  UNI-A (1 vaga): aluno_001 (90) > aluno_002 (70) > aluno_003 (50)
  UNI-B (1 vaga): aluno_001 (90, é a 2a opção dele) > aluno_004 (60)

Esperado após inicializar: aluno_001 é SELECIONADO em A e em B (é o topo dos dois).
"""
from datetime import datetime, timedelta

import pytest

from src.engine.queue_state import dias_distintos_de_tentativa, proxima_tentativa_ate, recontato_atrasado
from src.models import StatusOpcao
from src.sample_data import construir_motor_exemplo


def test_inicializacao_seleciona_o_topo_de_cada_fila():
    motor = construir_motor_exemplo()
    fila_a = motor.fila_da_unidade("UNI-A")
    fila_b = motor.fila_da_unidade("UNI-B")

    selecionado_a = next(o for o in fila_a if o.id == "A-1")
    selecionado_b = next(o for o in fila_b if o.id == "B-1")
    assert selecionado_a.status == StatusOpcao.SELECIONADO
    assert selecionado_b.status == StatusOpcao.SELECIONADO

    # os demais continuam esperando
    assert next(o for o in fila_a if o.id == "A-2").status == StatusOpcao.LISTA_DE_ESPERA
    assert next(o for o in fila_b if o.id == "B-2").status == StatusOpcao.LISTA_DE_ESPERA


def test_confirmar_em_uma_unidade_libera_vaga_na_outra_via_cascata():
    motor = construir_motor_exemplo()
    agora = datetime(2026, 8, 1, 10, 0)

    motor.marcar_contatado("A-1", agora)
    notificacoes = motor.registrar_resposta("A-1", aceitou=True, agora=agora + timedelta(hours=1))

    opcao_a1 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    opcao_b1 = next(o for o in motor.fila_da_unidade("UNI-B") if o.id == "B-1")
    opcao_b2 = next(o for o in motor.fila_da_unidade("UNI-B") if o.id == "B-2")
    opcao_a2 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-2")

    # a única vaga de UNI-A fica ocupada pela confirmação — não sobra vaga livre para promover A-2
    assert opcao_a1.status == StatusOpcao.CONFIRMADO
    assert opcao_a2.status == StatusOpcao.LISTA_DE_ESPERA

    # a opção do aluno_001 em UNI-B foi cancelada em cascata...
    assert opcao_b1.status == StatusOpcao.CANCELADO_NA_CONFIRMACAO
    # ...e o próximo (aluno_004) foi promovido automaticamente, sem intervenção manual
    assert opcao_b2.status == StatusOpcao.SELECIONADO
    assert any("UNI-B" in n and "aluno_004" in n for n in notificacoes)


def test_nao_pode_contatar_quem_nao_esta_selecionado():
    motor = construir_motor_exemplo()
    with pytest.raises(ValueError):
        motor.marcar_contatado("A-2", datetime(2026, 8, 1, 10, 0))  # A-2 está em Lista de espera


def test_recusa_libera_a_propria_unidade_mas_nao_mexe_nas_outras():
    motor = construir_motor_exemplo()
    agora = datetime(2026, 8, 1, 10, 0)

    motor.marcar_contatado("A-1", agora)
    motor.registrar_resposta("A-1", aceitou=False, agora=agora + timedelta(hours=1))

    opcao_a1 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    opcao_a2 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-2")
    opcao_b1 = next(o for o in motor.fila_da_unidade("UNI-B") if o.id == "B-1")

    assert opcao_a1.status == StatusOpcao.CANCELADO_PELO_SISTEMA
    assert opcao_a2.status == StatusOpcao.SELECIONADO  # promovido em UNI-A
    assert opcao_b1.status == StatusOpcao.SELECIONADO  # intocado: aluno_001 ainda pode ser chamado em B


def test_prazo_comeca_a_contar_do_contato_nao_da_selecao():
    motor = construir_motor_exemplo()
    momento_selecao = datetime(2026, 8, 1, 9, 0)
    momento_contato_real = datetime(2026, 8, 3, 14, 0)  # unidade só ligou 2 dias depois

    motor.marcar_contatado("A-1", momento_contato_real)
    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")

    assert opcao.timestamp_contato == momento_contato_real
    assert opcao.prazo_limite > momento_contato_real.date()
    assert opcao.prazo_limite != momento_selecao.date()


def test_conflito_de_confirmacao_dupla_e_autocorrigido():
    """Em uso normal, a cascata já cancela a opção em B assim que A confirma —
    então essa checagem só importa quando duas telas ficam dessincronizadas por
    um instante (ex.: duas unidades num app com múltiplas sessões, cada uma com
    sua própria cópia da tela, contatando a mesma criança quase ao mesmo tempo).
    Simulamos esse instante de dessincronia manipulando o estado diretamente,
    como se a tela de UNI-B ainda não tivesse recebido a retroalimentação."""
    motor = construir_motor_exemplo()
    agora = datetime(2026, 8, 1, 10, 0)

    motor.marcar_contatado("A-1", agora)
    motor.marcar_contatado("B-1", agora)
    motor.registrar_resposta("A-1", aceitou=True, agora=agora)  # cascata já cancela B-1

    opcao_b1 = next(o for o in motor.fila_da_unidade("UNI-B") if o.id == "B-1")
    assert opcao_b1.status == StatusOpcao.CANCELADO_NA_CONFIRMACAO  # cascata já resolveu

    # Simula a tela de UNI-B ainda desatualizada (não recebeu a retroalimentação a tempo)
    opcao_b1.status = StatusOpcao.CONTATADO

    notificacoes = motor.registrar_resposta("B-1", aceitou=True, agora=agora)

    assert opcao_b1.status == StatusOpcao.CANCELADO_NA_CONFIRMACAO
    assert any("CONFLITO" in n for n in notificacoes)

    # só uma confirmação de fato existe para o aluno_001 em todo o sistema
    confirmacoes = [
        o for o in motor.opcoes_por_aluno["aluno_001"] if o.status == StatusOpcao.CONFIRMADO
    ]
    assert len(confirmacoes) == 1


def test_primeiro_contato_ja_conta_como_tentativa_1_de_3():
    motor = construir_motor_exemplo()
    momento = datetime(2026, 8, 3, 9, 0)  # segunda-feira
    motor.marcar_contatado("A-1", momento)

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    assert opcao.tentativas_contato == [momento]
    # próxima tentativa obrigatória: 1 dia útil depois (terça) — só o dia, sem horário
    assert proxima_tentativa_ate(opcao) == datetime(2026, 8, 4).date()


def test_recontato_atrasado_e_so_alerta_nao_cancela_a_opcao():
    motor = construir_motor_exemplo()
    segunda = datetime(2026, 8, 3, 9, 0)
    motor.marcar_contatado("A-1", segunda)
    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")

    # ainda dentro do dia útil seguinte: não está atrasado
    assert recontato_atrasado(opcao, datetime(2026, 8, 4, 8, 0)) is False
    # passou da terça sem nova tentativa: atrasado
    assert recontato_atrasado(opcao, datetime(2026, 8, 5, 9, 0)) is True
    # mas a opção continua CONTATADO — o atraso não cancela nada sozinho
    assert opcao.status == StatusOpcao.CONTATADO


def test_registrar_nova_tentativa_atualiza_a_proxima_obrigatoria():
    motor = construir_motor_exemplo()
    segunda = datetime(2026, 8, 3, 9, 0)
    motor.marcar_contatado("A-1", segunda)

    terca = datetime(2026, 8, 4, 10, 0)
    motor.registrar_nova_tentativa("A-1", terca)

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    assert opcao.tentativas_contato == [segunda, terca]
    assert proxima_tentativa_ate(opcao) == datetime(2026, 8, 5).date()
    # com a tentativa em dia, não está mais atrasado
    assert recontato_atrasado(opcao, datetime(2026, 8, 4, 15, 0)) is False


def test_horario_da_tentativa_nao_importa_so_o_dia():
    """A orientação é variar o horário a cada tentativa — então ligar mais
    cedo no dia seguinte não pode contar como atraso."""
    motor = construir_motor_exemplo()
    motor.marcar_contatado("A-1", datetime(2026, 8, 3, 18, 0))  # segunda à noite

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    # terça de manhã (horário BEM mais cedo que a tentativa anterior) — mesmo assim, não é atraso
    assert recontato_atrasado(opcao, datetime(2026, 8, 4, 7, 0)) is False


def test_ligar_varias_vezes_no_mesmo_dia_fica_registrado_mas_nao_dispensa_amanha():
    """Ligar 10x no mesmo dia pode — fica tudo no histórico — mas isso não
    dispensa a obrigação de tentar de novo no dia seguinte."""
    motor = construir_motor_exemplo()
    segunda_manha = datetime(2026, 8, 3, 9, 0)
    motor.marcar_contatado("A-1", segunda_manha)  # já é a 1ª tentativa (dia 1)

    for hora in (11, 14, 17, 20):
        motor.registrar_nova_tentativa("A-1", datetime(2026, 8, 3, hora, 0))

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    assert len(opcao.tentativas_contato) == 5  # tudo ficou registrado
    assert dias_distintos_de_tentativa(opcao) == [datetime(2026, 8, 3).date()]  # mas é só 1 dia
    # continua exigindo tentativa amanhã, terça — ligar hoje várias vezes não adianta
    assert proxima_tentativa_ate(opcao) == datetime(2026, 8, 4).date()


def test_nao_registra_mais_que_3_dias_distintos_de_tentativa():
    motor = construir_motor_exemplo()
    motor.marcar_contatado("A-1", datetime(2026, 8, 3, 9, 0))  # dia 1 (segunda)
    motor.registrar_nova_tentativa("A-1", datetime(2026, 8, 4, 9, 0))  # dia 2 (terça)
    motor.registrar_nova_tentativa("A-1", datetime(2026, 8, 5, 9, 0))  # dia 3 (quarta)

    # repetir tentativa AINDA na quarta (um dos 3 dias já contabilizados) continua permitido
    motor.registrar_nova_tentativa("A-1", datetime(2026, 8, 5, 16, 0))

    with pytest.raises(ValueError, match="3 dias distintos"):
        motor.registrar_nova_tentativa("A-1", datetime(2026, 8, 6, 9, 0))  # tentaria um 4º dia

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    assert len(opcao.tentativas_contato) == 4  # 4 registros...
    assert len(dias_distintos_de_tentativa(opcao)) == 3  # ...mas só 3 dias distintos


def test_nao_pode_registrar_tentativa_sem_estar_em_contato():
    motor = construir_motor_exemplo()
    with pytest.raises(ValueError):
        motor.registrar_nova_tentativa("A-2", datetime(2026, 8, 3, 9, 0))  # A-2 está em Lista de espera


def test_observacoes_sao_append_only_com_autoria():
    motor = construir_motor_exemplo()
    t1 = datetime(2026, 8, 3, 9, 0)
    t2 = datetime(2026, 8, 3, 14, 0)

    motor.adicionar_observacao("A-1", autor="Maria", unidade="UNI-A", texto="Telefone novo: (21) 99999-0000", agora=t1)
    motor.adicionar_observacao("A-1", autor="João", unidade="UNI-A", texto="Família confirmou por WhatsApp", agora=t2)

    opcao = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    assert len(opcao.observacoes) == 2
    assert opcao.observacoes[0].autor == "Maria"
    assert opcao.observacoes[0].texto == "Telefone novo: (21) 99999-0000"
    assert opcao.observacoes[1].autor == "João"
    # nada no motor permite editar ou remover uma observação já gravada
    assert not hasattr(motor, "editar_observacao")
    assert not hasattr(motor, "remover_observacao")


def test_nao_permite_observacao_vazia():
    motor = construir_motor_exemplo()
    with pytest.raises(ValueError):
        motor.adicionar_observacao("A-1", autor="Maria", unidade="UNI-A", texto="   ", agora=datetime(2026, 8, 3, 9, 0))


def test_sincronizacao_respeita_intervalo_independente_de_reruns():
    motor = construir_motor_exemplo()
    t0 = datetime(2026, 8, 3, 9, 0)

    assert motor.sincronizar_se_necessario(t0, intervalo_minutos=30) is True
    assert motor.ultima_sincronizacao == t0

    # a tela recarrega várias vezes nos minutos seguintes — não deve sincronizar de novo
    assert motor.sincronizar_se_necessario(t0 + timedelta(minutes=5), intervalo_minutos=30) is False
    assert motor.sincronizar_se_necessario(t0 + timedelta(minutes=29), intervalo_minutos=30) is False

    # passou dos 30 minutos — sincroniza de novo
    assert motor.sincronizar_se_necessario(t0 + timedelta(minutes=31), intervalo_minutos=30) is True


def test_varredura_periodica_expira_quem_estourou_o_prazo_e_promove_o_proximo():
    motor = construir_motor_exemplo()
    agora = datetime(2026, 8, 3, 9, 0)  # segunda-feira
    motor.marcar_contatado("A-1", agora)

    depois_do_prazo = agora + timedelta(days=5)  # bem depois de 3 dias úteis
    notificacoes = motor.varrer_prazos_expirados(depois_do_prazo)

    opcao_a1 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-1")
    opcao_a2 = next(o for o in motor.fila_da_unidade("UNI-A") if o.id == "A-2")
    assert opcao_a1.status == StatusOpcao.CANCELADO_PELO_SISTEMA
    assert opcao_a2.status == StatusOpcao.SELECIONADO
    assert any("aluno_002" in n for n in notificacoes)
