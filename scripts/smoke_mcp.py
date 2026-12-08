"""
Smoke test do servidor MCP — billing-insights-agent.

Sobe o servidor via stdio (sem chave de API, sem rede), lista as
ferramentas e chama billing_summary + find_anomalies. Falha se qualquer
etapa der errado.

Uso:
    python scripts/smoke_mcp.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server" / "mcp_server.py"

EXPECTED_TOOLS = {
    "billing_summary", "top_customers", "overdue_invoices",
    "find_anomalies", "invoice_detail",
}


def _parse_result(result) -> dict:
    """Extrai o dict retornado pela ferramenta.

    O FastMCP (mcp 1.14) serializa o retorno dict como JSON em TextContent;
    structuredContent fica nulo sem outputSchema declarado.
    """
    if result.structuredContent:
        return result.structuredContent
    for block in result.content:
        text = getattr(block, "text", "")
        if text:
            return json.loads(text)
    return {}


async def main() -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            print(f"Ferramentas encontradas ({len(names)}): {sorted(names)}")
            missing = EXPECTED_TOOLS - names
            assert not missing, f"Ferramentas ausentes: {missing}"

            summary = await session.call_tool("billing_summary", {})
            data = _parse_result(summary)
            print(f"billing_summary: {data.get('invoices')} faturas, "
                  f"receita bruta R$ {data.get('gross_revenue')}, "
                  f"{data.get('anomalies_total')} anomalias")
            assert data.get("invoices", 0) > 0, "billing_summary sem faturas"

            anomalies = await session.call_tool(
                "find_anomalies", {"anomaly_type": "duplicata", "limit": 5})
            a_data = _parse_result(anomalies)
            print(f"find_anomalies(duplicata): "
                  f"{len(a_data.get('anomalies', []))} registros (limite 5)")

    print("Smoke test MCP: OK")


if __name__ == "__main__":
    asyncio.run(main())
