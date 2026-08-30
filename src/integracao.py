"""Ponto de integração com o sistema oficial (ICH) — hoje é um stub documentado.

Em produção, a cada ciclo (proposto: 30 min) este módulo faria duas coisas:

1. PUXAR do ICH: novas inscrições e mudanças de cadastro feitas fora deste painel
   (ex.: a CRE corrigiu um telefone direto no sistema oficial).
2. ENVIAR ao ICH: as confirmações e cancelamentos que o motor central já
   processou, para o sistema oficial refletir o mesmo estado — sem isso, este
   painel vira uma ilha desincronizada da fonte de verdade real da SME.

Hoje não temos acesso à API do ICH, então esta função é um stub: não faz
nenhuma chamada de rede, só documenta e registra no log o ponto exato onde a
integração entraria. A lógica de fila/cascata do motor central não depende
disso para funcionar no protótipo — ela já é instantânea internamente.
"""
from __future__ import annotations

from datetime import datetime


def sincronizar_com_sistema_oficial(motor, agora: datetime) -> str:
    # TODO produção: GET no ICH — novas inscrições / alterações de cadastro
    # TODO produção: POST no ICH — confirmações e cancelamentos já processados aqui
    mensagem = (
        f"{agora.isoformat()} — sincronização periódica com o sistema oficial "
        "(stub: sem integração real nesta demo)"
    )
    motor.log_eventos.append(mensagem)
    return mensagem
