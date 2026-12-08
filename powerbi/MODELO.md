# Modelo de dados — Power BI

Fonte: `data/billing.db` (SQLite, gerado por `data/generate.py` + `data/load.py`)
ou o mesmo schema em PostgreSQL (ver `data/sql/schema.sql`).
Data de referência: **2026-01-31** (todas as análises de vencimento usam essa data).

## Diagrama (modelo estrela)

```mermaid
erDiagram
    customers ||--o{ invoices : "emite"
    invoices ||--o{ invoice_items : "contém"
    products ||--o{ invoice_items : "vendido em"
    invoices ||--o{ payments : "recebe"
    customers {
        int customer_id PK
        string name
        string segment
        string city
        string state
        date created_at
    }
    products {
        int product_id PK
        string name
        string category
        decimal unit_price
    }
    invoices {
        int invoice_id PK
        int customer_id FK
        date issue_date
        date due_date
        string status
        decimal total_amount
    }
    invoice_items {
        int item_id PK
        int invoice_id FK
        int product_id FK
        int quantity
        decimal unit_price
        decimal line_total
    }
    payments {
        int payment_id PK
        int invoice_id FK
        date payment_date
        decimal amount
        string method
    }
```

## Tabelas e relacionamentos

| Tabela | Papel | Relacionamento |
|---|---|---|
| `customers` | Dimensão | 1:N com `invoices` (`customer_id`) |
| `products` | Dimensão | 1:N com `invoice_items` (`product_id`) |
| `invoices` | Fato | 1:N com `invoice_items` e `payments` (`invoice_id`) |
| `invoice_items` | Fato (detalhe) | N:1 com `invoices` e `products` |
| `payments` | Fato | N:1 com `invoices` (`invoice_id`) |

- Todos os relacionamentos são **unidirecionais** (dimensão → fato), cardinalidade 1:N.
- Tabela de datas: crie uma **tabela Calendário** no Power BI (`Calendário = CALENDAR(DATE(2025,1,1), DATE(2026,1,31))`)
  e relacione com `invoices[issue_date]` (ativa) e `invoices[due_date]` (inativa,
  ativada com `USERELATIONSHIP` quando necessário).
- Faturas `cancelado` são **excluídas da receita** nas medidas (ver `measures.dax`).
  A coluna `status` tem os valores: `pago`, `pendente`, `vencido`, `cancelado`.

## Importar os dados no Power BI Desktop

### Opção A — SQLite (recomendada para este projeto)
1. Instale o driver ODBC do SQLite (https://www.sqlite.org — "SQLite ODBC Driver").
2. No Power BI Desktop: **Obter Dados → ODBC → DSN do SQLite** apontando para
   `data/billing.db` (ou use **Obter Dados → Banco de dados SQLite** se disponível).
3. Importe as 5 tabelas. Modo de armazenamento: **Import** (o dataset é pequeno).
4. Em **Modelagem**, confira os relacionamentos da tabela acima e marque
   `invoices[issue_date]` e `payments[payment_date]` como tipo **Data**.

### Opção B — PostgreSQL
1. Crie o banco e aplique `data/sql/schema.sql` + `data/sql/views.sql`
   (ajustes documentados no cabeçalho do `schema.sql`: `SERIAL`,
   `NUMERIC(12,2)`, `DATE`, `date_trunc` no lugar de `strftime`).
2. Importe as tabelas com o conector PostgreSQL do Power BI.
3. Importe também as views `vw_monthly_revenue`, `vw_top_customers`,
   `vw_overdue` e `vw_anomalies` como tabelas de apoio (ou recrie a lógica em DAX).

### Opção C — CSVs (mais simples, sem banco)
Importe os arquivos de `data/raw/*.csv` diretamente (Obter Dados → Texto/CSV).
Os relacionamentos são os mesmos; as views SQL não estarão disponíveis —
use as medidas DAX de `measures.dax`, que reproduzem a lógica.

## Depois de conectar
1. Crie a tabela Calendário (acima).
2. Cole as medidas de `measures.dax` na tabela `invoices`.
3. Monte o dashboard seguindo `dashboard-spec.md`.
4. Publique no serviço do Power BI (workspace pessoal) e agende a atualização
   — ou reimporte os CSVs quando regenerar o dataset.

> **Sobre o arquivo .pbix:** este repositório **não inclui um .pbix pronto**.
> O dashboard é montado no Power BI Desktop seguindo `dashboard-spec.md`
> (3 páginas, visuais e filtros especificados). Isso é intencional: o .pbix
> é binário, não versionável, e o objetivo do projeto é mostrar o modelo,
> as medidas DAX e o raciocínio — não entregar um arquivo opaco.
