# MoSCoW — Fila Viva de Convocação (Eixo 2/3 operacional)

Priorização em ondas: cada onda só começa depois da anterior estar **rodando e testada**.
Regra de corte: ninguém entra na próxima onda sem checar quanto tempo falta pro prazo (16h30).

---

## 🔴 Must — Onda 0 (o que decide se o projeto existe)

Sem isso não há pitch. É o núcleo que responde às perguntas do edital para o nosso eixo.

| Item | Por quê é Must |
|---|---|
| Motor de cascata (`src/engine/queue_state.py`) | Responde direto "em que ordem chamar a fila" e "garantir que a família chegue a tempo" — sem isso não tem produto |
| Painel por unidade, só botão (`src/app.py`) | Rubrica de Produto exige "servidor não técnico opera de primeira" — sem UI navegável é só script |
| `ingest.py` com dado real plugado (Query A + Query C) | Rodar só com dado sintético não conta como "usaria em produção" |
| Testes do motor passando (`tests/test_cascade.py`) | Prova de "auditável" / "lida com dado ruidoso" da rubrica de Engenharia |

**Status atual:** motor, painel e testes já escritos e rodando com dado sintético. Falta plugar dado real.

---

## 🟡 Should — Onda 1 (só depois da Onda 0 rodando ponta a ponta)

Não quebra o projeto se faltar, mas separa nota 3 de nota 4-5 em Impacto Real.

| Item | Por quê vale o esforço |
|---|---|
| Gráfico de evidência: cancelamento × distância bairro-unidade | Prova com dado real que o problema existe — muda o pitch de "achamos que" pra "os dados mostram que" |
| `replay.py` com fila real de um processo/unidade específicos | Jurado vê o motor rodando com gente de verdade (anonimizada), não exemplo de brinquedo |
| Mensagem de "por que essa criança está aqui" (pontuação + posição) na UI | Reforça transparência sem mexer em critério legal — soma no quesito Produto |

---

## 🟢 Could — Onda 2 (só se Onda 1 estiver pronta com folga real de tempo)

Ganho marginal; risco de consumir tempo que falta pra ensaiar o pitch.

| Item | Ressalva |
|---|---|
| Distância como critério de desempate dentro de mesma pontuação | Não é o core — pode confundir a mensagem "não mexemos em critério legal" se malfeito |
| Mini-mapa (unidade + bairro) | Bonito, mas o que os jurados avaliam é navegação simples por botão |
| Exportar log de eventos em CSV | Baixo esforço, baixo impacto — só se alguém estiver ocioso |

---

## ⚪ Won't — vira "Roadmap" no README, não se constrói hoje

| Item | Por que fica de fora hoje |
|---|---|
| Eixo 1 — Planejamento territorial de vagas | Fora do eixo escolhido; série histórica curta (5 anos) pra forecasting confiável |
| Painel de tempo de espera por status | **A base não tem timestamp de mudança de status** — só `data_criacao`. Não dá pra extrair isso do dado real |
| Copilot RAG (IA conversacional pro gestor) | Não responde nenhuma das 3 perguntas do edital; escopo grande pra 1 dia |
| Portal público pra família (status da inscrição) | Fora do escopo operacional (CRE/unidade); não muda o gargalo identificado |
| Relatório executivo em PDF | Ninguém pediu; não pontua em Impacto Real |
| Automação de WhatsApp/SMS | Sem dado histórico de convocação pra validar; contato continua manual pela unidade, como hoje |

Manter essa lista no README mostra ambição (ajuda na nota de Ideia) sem gastar hora de build hoje.
