"""
Agente de exemplo — billing-insights-agent.

Faz perguntas em linguagem natural sobre o faturamento e responde usando
as ferramentas MCP do servidor (server/mcp_server.py), via Claude.

Sem ANTHROPIC_API_KEY, o agente NÃO chama a API: ele explica como as
ferramentas funcionam e mostra como chamá-las diretamente. Nenhuma
credencial é pedida, lida ou escrita por este script.

Uso:
    export ANTHROPIC_API_KEY="sk-ant-..."   # só se quiser usar o Claude
    python agent/agent.py "Qual foi a receita de junho de 2025?"
    python agent/agent.py                   # modo interativo
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server" / "mcp_server.py"
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")

SYSTEM_PROMPT = (
    "Você é um analista de faturamento. Responda perguntas sobre os dados "
    "de faturamento usando APENAS as ferramentas MCP disponíveis "
    "(billing_summary, top_customers, overdue_invoices, find_anomalies, "
    "invoice_detail). Regras: (1) nunca invente números — se a ferramenta "
    "não retornou o dado, diga que não sabe; (2) anomalias devem ser "
    "apresentadas como suspeitas a investigar, nunca como fraudes "
    "confirmadas; (3) você só lê dados: não existe ferramenta de escrita, "
    "então nunca prometa corrigir, apagar ou alterar nada; "
    "(4) responda em português, com valores em R$."
)

NO_KEY_MESSAGE = """Sem ANTHROPIC_API_KEY, o agente não chama o Claude — e está tudo bem:
as ferramentas MCP funcionam sozinhas. Exemplos:

  # Listar as ferramentas do servidor (smoke test)
  python scripts/smoke_mcp.py

  # Chamar uma ferramenta direto em Python
  python - <<'EOF'
  import sys; sys.path.insert(0, 'server')
  from mcp_server import billing_summary, find_anomalies
  print(billing_summary())
  print(find_anomalies(anomaly_type='duplicata', limit=5))
  EOF

Para usar o agente com o Claude, defina ANTHROPIC_API_KEY e rode novamente:
  export ANTHROPIC_API_KEY="sk-ant-..."
  python agent/agent.py "Quais são as maiores anomalias do ano?"
"""


async def _run_with_claude(question: str) -> None:
    import anthropic
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    client = anthropic.Anthropic()
    server_params = StdioServerParameters(
        command=sys.executable, args=[str(SERVER)], env=dict(os.environ))
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_resp = await session.list_tools()
            tools = [{
                "name": t.name,
                "description": t.description or "",
                "input_schema": t.inputSchema,
            } for t in tools_resp.tools]

            messages = [{"role": "user", "content": question}]
            for _ in range(10):  # no máximo 10 rodadas de tool use
                resp = client.messages.create(
                    model=MODEL, max_tokens=2048, system=SYSTEM_PROMPT,
                    tools=tools, messages=messages)
                messages.append({"role": "assistant", "content": resp.content})
                tool_uses = [b for b in resp.content if b.type == "tool_use"]
                if not tool_uses:
                    print("".join(
                        b.text for b in resp.content if b.type == "text"))
                    return
                tool_results = []
                for block in tool_uses:
                    result = await session.call_tool(
                        block.name, arguments=block.input or {})
                    content = result.structuredContent
                    if content is None:
                        # FastMCP serializa dict como JSON em TextContent.
                        content = "".join(
                            getattr(b, "text", "")
                            for b in result.content)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": content if isinstance(content, str)
                        else json.dumps(content, ensure_ascii=False),
                    })
                messages.append({"role": "user", "content": tool_results})
            print("Limite de rodadas atingido sem resposta final.")


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(NO_KEY_MESSAGE)
        return
    question = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else None
    if not question:
        print("Modo interativo (Ctrl+C para sair). Ex.: "
              "'Qual foi a receita de junho de 2025?'")
        try:
            question = input("Pergunta: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSaindo.")
            return
        if not question:
            print("Nenhuma pergunta informada.")
            return
    asyncio.run(_run_with_claude(question))


if __name__ == "__main__":
    main()
