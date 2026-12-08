# Especificação do dashboard — Power BI

3 páginas. Filtros globais (todas as páginas): **ano/mês** (Calendário),
**segmento do cliente** e **status da fatura**. Data de referência: 2026-01-31.

## Página 1 — Visão geral
Objetivo: responder "como está o faturamento?" em 10 segundos.

| Visual | Medida / campo | Observação |
|---|---|---|
| Cartões (KPI) | Receita Total, Receita Paga, Saldo Vencido a Receber, Inadimplência % | 4 cartões no topo |
| Gráfico de linhas | Receita Total por mês (Calendário) | Com linha de Receita Acumulada no Ano |
| Gráfico de colunas | Receita por status (`pago`, `pendente`, `vencido`) | Exclui `cancelado` |
| Gráfico de barras | Receita por categoria de produto | Top 8 categorias |
| Tabela | Top 10 clientes por Receita Total | Cliente, segmento, nº de faturas, ticket médio |

## Página 2 — Clientes
Objetivo: quem são os clientes que mais importam — e os que mais devem.

| Visual | Medida / campo | Observação |
|---|---|---|
| Cartões (KPI) | Qtd Faturas, Ticket Médio, maior cliente (Receita Total) | |
| Gráfico de barras | Top 15 clientes por Receita Total | Ordenado desc. |
| Matriz | Segmento × status da fatura, com Receita Total | Mostra onde está a inadimplência por segmento |
| Dispersão | Ticket Médio (X) × Qtd Faturas (Y), tamanho = Receita Total | Um ponto por cliente |
| Tabela | Clientes com faturas vencidas | Cliente, fatura, vencimento, dias de atraso, saldo |

## Página 3 — Anomalias
Objetivo: o que precisa de investigação humana (nada aqui é corrigido sozinho).

| Visual | Medida / campo | Observação |
|---|---|---|
| Cartões (KPI) | Total Anomalias, Qtd Duplicatas, Qtd Divergências, Qtd Overpayments, Qtd Sem Pagamento | |
| Gráfico de colunas | Anomalias por tipo | Fonte: `vw_anomalies` |
| Tabela | Duplicatas detectadas | Cliente, data de emissão, valor, nº das faturas envolvidas |
| Tabela | Totais divergentes | Fatura, total da fatura, soma dos itens, diferença em R$ |
| Tabela | Overpayments e sem pagamento | Fatura, total, valor pago, diferença |
| Filtro | Tipo de anomalia (segmentação de dados) | Afeta todas as tabelas da página |

## Regras de apresentação
- Valores monetários em **R$** com 2 casas decimais.
- Inadimplência % com 1 casa decimal.
- Anomalias são **suspeitas a investigar**, não fraudes confirmadas:
  inclua um rodapé na página 3: *"Anomalias detectadas automaticamente;
  validação humana obrigatória antes de qualquer ação."*
- Cores: use o tema padrão do Power BI; destaque anomalias em vermelho/âmbar.
