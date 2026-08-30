"""Feriados que devem ser pulados no cálculo de dias úteis, além de sábado/domingo.

Não existe no data.rio (nem em nenhum outro data lake público da Prefeitura)
um dataset de feriados ou pontos facultativos do funcionalismo municipal —
eles são publicados por decreto/portaria a cada ano, sem API estruturada.
Verificado por busca no catálogo do data.rio em 30/08/2026.

Por isso:
- Feriados NACIONAIS vêm da BrasilAPI (gratuita, sem chave), com fallback
  fixo para 2026 caso não haja internet no ambiente da demo.
- O feriado MUNICIPAL do Rio (São Sebastião, 20/01) é fixo, não muda de ano.
- PONTOS FACULTATIVOS do funcionalismo municipal são mantidos manualmente
  abaixo — é uma limitação conhecida, não uma automação real. Precisa ser
  atualizado todo ano a partir do decreto/portaria oficial.
"""
from __future__ import annotations

import functools
from datetime import date

FERIADO_MUNICIPAL_RIO_MM_DD = "01-20"  # São Sebastião, padroeiro do Rio — fixo todo ano

# Mantido manualmente — sem fonte aberta estruturada. Atualizar por decreto/portaria a cada ano.
# Fontes (decretos municipais do Rio, conferidos em 30/08/2026):
#   Decreto 57505/2026 (02/02/2026): ponto facultativo 13, 16 e 18/02 (Carnaval), dia inteiro.
#   Decreto 57867/2026 (13/04/2026): ponto facultativo 24/04, dia inteiro (decreto não restringe horário).
# Limitação conhecida: o Decreto 58121/2026 (03/06/2026) estabelece ponto facultativo
# em 24/06/2026 só a partir das 15h (parcial) — não incluído aqui porque o modelo de
# dias úteis deste sistema trabalha em granularidade de DIA inteiro, não meio-período.
PONTOS_FACULTATIVOS_MUNICIPAIS: dict[int, set[date]] = {
    2026: {date(2026, 2, 13), date(2026, 2, 16), date(2026, 2, 18), date(2026, 4, 24)},
}

_FALLBACK_NACIONAIS_2026 = {
    date(2026, 1, 1), date(2026, 2, 16), date(2026, 2, 17), date(2026, 4, 3),
    date(2026, 4, 5), date(2026, 4, 21), date(2026, 5, 1), date(2026, 6, 4),
    date(2026, 9, 7), date(2026, 10, 12), date(2026, 11, 2), date(2026, 11, 15),
    date(2026, 11, 20), date(2026, 12, 25),
}


@functools.lru_cache(maxsize=8)
def feriados_nacionais(ano: int) -> frozenset[date]:
    try:
        import requests

        resposta = requests.get(f"https://brasilapi.com.br/api/feriados/v1/{ano}", timeout=1.5)
        resposta.raise_for_status()
        return frozenset(date.fromisoformat(item["date"]) for item in resposta.json())
    except Exception:
        # sem internet, API fora do ar, ou pacote `requests` ausente — cai no fallback
        return frozenset(_FALLBACK_NACIONAIS_2026) if ano == 2026 else frozenset()


def dia_nao_util(dia: date) -> bool:
    if dia.weekday() >= 5:  # sábado ou domingo
        return True
    if dia in feriados_nacionais(dia.year):
        return True
    if f"{dia.month:02d}-{dia.day:02d}" == FERIADO_MUNICIPAL_RIO_MM_DD:
        return True
    if dia in PONTOS_FACULTATIVOS_MUNICIPAIS.get(dia.year, set()):
        return True
    return False
