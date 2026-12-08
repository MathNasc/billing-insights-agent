# billing-insights-agent — Faturamento Insights

Pipeline de dados de faturamento + Power BI + agente Claude (MCP).

O projeto responde, com dados, a pergunta que todo time de faturamento faz:
**quanto faturamos, quem deve, e o que está errado nos dados?** Um agente
(Claude, via MCP) responde essas perguntas em linguagem natural — mas só
lê dados: ele nunca altera, corrige ou apaga nada.

> **100% sintético.** Todos os dados são gerados por `data/generate.py`
> (seed determinística `42`). Não há nenhum dado real, de empresa ou de
> cliente. Qualquer número neste README vem do dataset gerado — nada aqui
> é métrica de uma empresa real.

## Arquitetura

```mermaid
flowchart LR
    GEN[data/generate.py<br/>stdlib, seed 42] --> CSV[CSVs em data/raw/]
    CSV --> LOAD[data/load.py] --> DB[(SQLite<br/>data/billing.db)]
    DB --> SQL[SQL views<br/>data/sql/views.sql]
    DB --> MCP[Servidor MCP<br/>server/mcp_server.py]
    MCP --> AGENT[Agente Claude<br/>agent/agent.py]
    DB --> PBI[Power BI<br/>powerbi/MODELO.md]
```

| Camada | Tecnologia | O que faz |
|---|---|---|
| Geração | Python (stdlib) | 120 clientes, 24 produtos, 2.012 faturas em 12 meses |
| Armazenamento | SQLite (+ schema PostgreSQL documentado) | 5 tabelas, integridade referencial |
| Análise | SQL (views) | Receita mensal, top clientes, inadimplência, anomalias |
| Qualidade | pytest (20 testes) | Integridade, consistência e detecção de anomalias |
| Agente | MCP SDK + Claude (Anthropic) | 5 ferramentas somente-leitura |
| Visualização | Power BI | Modelo estrela, medidas DAX, dashboard de 3 páginas |

## Resultados medidos (dataset sintético, seed 42)

| Métrica | Valor |
|---|---|
| Faturas | 2.012 (2.000 base + 12 duplicatas plantadas) |
| Clientes / produtos | 120 / 24 |
| Itens de fatura / pagamentos | 3.915 / 1.818 |
| Receita bruta (sem canceladas) | R$ 13.449.009,30 |
| Total pago | R$ 11.834.186,67 |
| Faturas vencidas | 386 (saldo a receber: R$ 1.701.184,80 — 12,65% da receita) |
| Ticket médio | R$ 6.701,05 |
| Maior cliente | Eduarda Vieira — R$ 241.420,00 |
| Receita mensal | R$ 799.612,00 – R$ 1.342.447,00 |

### Anomalias detectadas pelo pipeline: 254

| Tipo | Detectadas | Origem |
|---|---|---|
| `duplicata` | 24 (12 pares) | 12 pares plantados |
| `total_divergente` | 15 | 15 faturas com total alterado |
| `overpayment` | 13 | 8 plantados + 5 faturas divergentes cujo total foi reduzido após o pagamento |
| `sem_pagamento` | 202 | Faturas vencidas sem nenhum pagamento |

Geração dos dados: ~0,3 s. Carga no SQLite: ~0,8 s. Testes: **20 passed**.
Servidor MCP: 5 ferramentas, verificadas por `scripts/smoke_mcp.py`.

## Como rodar

```bash
# 1. Ambiente
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# 2. Gerar os dados sintéticos e carregar no SQLite
python data/generate.py
python data/load.py

# 3. Rodar os testes de qualidade
python -m pytest -q

# 4. Verificar o servidor MCP (sem chave de API)
python scripts/smoke_mcp.py

# 5. Agente com Claude (opcional — precisa de chave da Anthropic)
export ANTHROPIC_API_KEY="sk-ant-..."
python agent/agent.py "Qual foi a receita de junho de 2025?"
python agent/agent.py   # modo interativo

# Sem a chave, o agente explica como chamar as ferramentas diretamente.
```

### Power BI
Siga `powerbi/MODELO.md` (modelo estrela + como conectar no SQLite/PostgreSQL),
cole as medidas de `powerbi/measures.dax` e monte o dashboard de 3 páginas
descrito em `powerbi/dashboard-spec.md` (Visão geral, Clientes, Anomalias).
O `.pbix` **não está no repositório**: ele é montado no Power BI Desktop
seguindo o guia — o objetivo é mostrar o modelo e o raciocínio, não um
arquivo binário opaco.

## Decisões de arquitetura

- **SQLite como padrão, PostgreSQL documentado.** O dataset é pequeno e o
  projeto precisa rodar em qualquer máquina sem infra. O schema e as views
  usam SQL padrão; as diferenças para PostgreSQL estão documentadas em
  `data/sql/schema.sql` e `data/sql/views.sql`.
- **Dados sintéticos com seed fixa.** Reprodutibilidade: qualquer pessoa
  gera exatamente o mesmo dataset, e os testes travam os números do manifesto.
- **Anomalias plantadas, não aleatórias.** O pipeline é avaliado contra um
  gabarito conhecido (o `manifest.json`): 12 duplicatas, 15 divergentes,
  8 overpayments. Se o detector não acha todos, o teste falha.
- **MCP com FastMCP, ferramentas de leitura apenas.** O servidor não tem
  nenhuma operação de escrita. O agente não tem como alterar dados, mesmo
  que o usuário peça.
- **Separação entre dado e apresentação.** As views SQL são a fonte de
  verdade; o Power BI e o agente consomem as mesmas views — um número não
  muda dependendo de onde você olha.

## Guardrails do agente

1. **Somente leitura.** Não existe ferramenta de escrita no servidor MCP.
2. **Anomalia é suspeita, não veredito.** O agente apresenta anomalias como
   itens a investigar com um humano; nunca afirma fraude.
3. **Sem invenção de números.** O system prompt exige que o agente use só o
   que as ferramentas retornaram; sem o dado, ele diz que não sabe.
4. **Sem credenciais no código.** A chave da Anthropic vem de variável de
   ambiente (`ANTHROPIC_API_KEY`); sem ela, o agente nem tenta chamar a API.
5. **Sem dados reais.** O gerador só produz dados fictícios; nada da empresa
   onde o autor trabalha entra neste repositório.

## Estrutura

```
billing-insights-agent/
├── README.md
├── LICENSE (MIT)
├── requirements.txt / requirements-dev.txt
├── .github/workflows/ci.yml        # pytest + smoke test MCP (Python 3.12)
├── data/
│   ├── generate.py                 # gerador sintético (stdlib, seed 42)
│   ├── load.py                     # carga dos CSVs no SQLite
│   ├── sql/schema.sql              # schema (SQLite + notas p/ PostgreSQL)
│   ├── sql/views.sql               # views analíticas + detecção de anomalias
│   └── raw/                        # CSVs gerados (gitignored) + manifest.json
├── server/mcp_server.py            # 5 ferramentas MCP (somente leitura)
├── agent/agent.py                  # agente Claude via MCP (precisa de chave)
├── scripts/smoke_mcp.py            # verifica o servidor MCP sem chave
├── tests/                          # 20 testes de qualidade + MCP
└── powerbi/
    ├── MODELO.md                   # modelo estrela + como conectar
    ├── measures.dax                # medidas DAX
    └── dashboard-spec.md           # dashboard de 3 páginas
```

## Roadmap

- [ ] **Microsoft Fabric (DP-600):** replicar o pipeline em lakehouse Fabric,
      com o mesmo modelo semântico e as mesmas views.
- [ ] **Azure AI (AI-103):** versão do agente no Microsoft Foundry, com as
      mesmas ferramentas MCP.
- [ ] **Avaliação do agente (CCAR):** golden set de perguntas/respostas para
      medir a precisão do agente antes de cada mudança de prompt ou modelo.
- [ ] Publicar o dashboard e documentar o projeto no LinkedIn.

## English summary

A synthetic billing dataset (2,012 invoices, 12 months), a SQLite/PostgreSQL
pipeline with analytical views and anomaly detection (254 anomalies found),
20 passing pytest tests, a read-only MCP server with 5 tools, a Claude agent
example, and full Power BI documentation (star schema, DAX measures,
3-page dashboard spec). No real data — everything is generated with a fixed
seed. MIT licensed.
