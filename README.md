# Fila Viva — Inscrição Creche (SME-Rio)

Hackathon SME-Rio + Rio Impact Lab 2026 — Claude Impact Lab.

## Nome da equipe

`[PREENCHER]`

## Membros da equipe

`[PREENCHER — nomes e e-mails/GitHub de cada integrante]`

## Resumo

A Inscrição Creche da SME-Rio tem vagas ociosas em algumas unidades e listas de espera em outras — não por falta de vaga, mas porque o processo de convocação é manual: quando uma criança confirma matrícula em uma unidade, ninguém avisa automaticamente as outras unidades onde ela também estava na fila, então essas vagas ficam paradas até alguém notar manualmente.

O **Fila Viva** ataca esse ponto específico (Eixo 2/3 do desafio): um motor central que, assim que uma unidade confirma uma matrícula, cancela automaticamente as demais opções daquela criança em outras unidades e promove o próximo da fila — sem esperar checagem manual. Não mexe na régua de pontuação oficial da SME (é legislação, não é nosso escopo mudar); só automatiza a burocracia de bastidor que hoje é feita à mão.

Duas telas:
- **Fila Unidade**: visão operacional, por unidade e turma (turno + grupamento), pensada para quem opera no balcão da creche — poucos cliques, sem formulário, telefone de contato visível, prazo de resposta da família em contagem regressiva por dia.
- **Painel Gerencial**: visão agregada para SME/CRE — KPIs da rede e ranking de unidades com mais vaga em aberto (gargalo).

## Arquitetura / abordagem

```
src/
├── Fila_Unidade.py          # painel operacional (Streamlit)
├── pages/1_Painel_Gerencial.py  # painel analítico (Streamlit multipage)
├── auth.py                  # login em popup (placeholder — produção usaria SSO da Prefeitura)
├── ui.py                    # cabeçalho com identidade visual compartilhado
├── shared_state.py          # motor central compartilhado entre todas as sessões (st.cache_resource)
├── ingest.py                # carrega os CSVs reais oficiais e monta as filas
├── sample_data.py           # cenário sintético pequeno, rastreável na mão, para testes/demo
├── feriados.py              # feriados nacionais (BrasilAPI) + calendário municipal do Rio
├── integracao.py            # stub documentado do ponto de integração com o sistema oficial (ICH)
└── engine/
    ├── models.py            # Opcao, StatusOpcao, RegistroObservacao
    ├── scoring.py           # aplica a régua de pontuação oficial (Query C) — não decide pesos
    └── queue_state.py        # o motor: fila por unidade/turno/grupamento + cascata + prazos
tests/test_cascade.py        # 17 testes automatizados do motor
data/raw/                    # dados reais anonimizados (2021–2025), já incluídos no repositório
```

**Como o Claude foi usado:** o projeto inteiro foi construído em par com o Claude (Claude Code, modelo Sonnet 5), de forma conversacional ao longo do dia do hackathon — não só geração de código, mas parte do processo de decisão:
- Leitura e análise dos documentos do desafio (briefing, apresentação, dicionário de dados) para mapear os três eixos e decidir qual atacar dado o tempo disponível.
- Investigação direta nos dados reais (rodando Python/pandas) para validar hipóteses antes de decidir a arquitetura — por exemplo, descobrir que a base não tem timestamp de mudança de status (o que descartou construir uma automação de convocação baseada em histórico), e que faltava tratamento de feriados no cálculo de dias úteis.
- Implementação do motor, testes automatizados (TDD leve: escrever o teste, rodar, corrigir) e das duas telas em Streamlit, iterando a cada rodada de feedback de uso real.
- Pesquisa web para dados que não estavam nos arquivos fornecidos (calendário de feriados/pontos facultativos do Rio, logotipo oficial da SME), sempre citando a fonte.
- Revisão de UI/UX (hierarquia de botões, paleta de cores, navegação) a partir de capturas de tela e descrições do uso real da aplicação.

## Como rodar

```bash
git clone https://github.com/MirellaMilward/sme-2026.git
cd sme-2026
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
streamlit run src/Fila_Unidade.py
```

Os dados reais anonimizados (2021–2025) já estão em `data/raw/` — o app abre com eles marcados por padrão. Login de demonstração nas duas telas: usuário `admin`, senha `admin`.

Rodar os testes:

```bash
python -m pytest tests/ -v
```

## Decisões conscientes e limitações conhecidas

| Decisão | Por quê |
|---|---|
| Não mexemos na régua de pontuação | É definida por resolução/legislação da SME — automatizar a cascata não depende disso |
| Telefone de contato é **simulado** (hash determinístico) | Dado real anonimizado não traz telefone (LGPD); em produção viria do cadastro oficial (ICH) |
| `vagas_disponiveis` por turma é um proxy (nº de `Confirmado` histórico) | Não existe coluna de capacidade pronta na base; é a melhor aproximação sem inventar número |
| Sincronização com o sistema oficial (`integracao.py`) é um **stub documentado** | Não temos acesso à API do ICH; a cada 30 min o ciclo roda, mas hoje só registra no log |
| Prazos contam em **dias úteis**, considerando feriados nacionais + calendário municipal do Rio | Sem isso, Carnaval e São Sebastião contariam como dia normal de prazo |
| Ponto facultativo de 24/06/2026 (parcial, a partir das 15h) **não** está no calendário | O modelo trabalha em granularidade de dia inteiro, não meio período |
| Pontos facultativos municipais são mantidos manualmente em `feriados.py` | Não existe dataset aberto no data.rio para isso — é publicado por decreto, ano a ano |
| Login é usuário/senha fixos (`admin`/`admin`) | Placeholder de demonstração — produção usaria SSO institucional da Prefeitura |

Essas limitações são deliberadas e documentadas no código — não são bugs esquecidos.

## Próximos passos

Ver [MOSCOW.md](MOSCOW.md) para a priorização completa (o que foi construído no dia vs. o que fica como roadmap: planejamento territorial, automação real de WhatsApp/SMS, integração de fato com o ICH, banco de dados em produção).

## Links

- Repositório: https://github.com/MirellaMilward/sme-2026
- Aplicação publicada: `[PREENCHER]`

## Vídeo demo

`[PREENCHER — obrigatório caso a aplicação não esteja publicamente acessível]`
