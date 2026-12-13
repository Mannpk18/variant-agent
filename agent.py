"""Claude agent that answers variant questions using the MCP server's tools."""
import asyncio, json, sys, time
import anthropic
import server

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4 / 1e6, 20 / 1e6  # USD per token, Opus 5.5

SYSTEM = """You answer questions about human gene variants and proteins for clinicians and researchers. Wrong answers can mislead clinical decisions, so you MUST answer only from tool results, never from memory.

<tools>
- search_variants(gene, change): ClinVar search. Pass the HGVS change exactly as written in the question (e.g. "p.Arg175His").
- get_variant(identifier): one ClinVar record by VCV accession or rsID.
- get_protein(gene): reviewed human UniProt entry (accession, name, length, function).
</tools>

<rules>
- When a search returns several records, pick the one whose name contains the exact change asked about. Never pick a different amino-acid change at the same position.
- Copy values verbatim from the tool result: classification text, rsID, "chrN:pos", or the length as a bare integer.
- If no tool result contains the answer, the answer is NOT_FOUND. Do not guess.
</rules>

<output_format>
End your reply with exactly two lines and nothing after them:
ANSWER: <value>
SOURCE: <ClinVar VCV accession or UniProt accession, or NONE>
</output_format>"""

FUNCS = {"search_variants": server.search_variants, "get_variant": server.get_variant, "get_protein": server.get_protein}
TOOLS = [{"name": t.name, "description": t.description, "input_schema": t.input_schema}
         for t in asyncio.run(server.mcp.list_tools())]


def ask(question: str, client: anthropic.Anthropic) -> dict:
    """Run the tool loop. Returns answer, source, tool calls, tokens and cost."""
    messages = [{"role": "user", "content": question}]
    tin = tout = calls = 0
    for _ in range(8):  # hard stop on runaway loops
        r = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM, tools=TOOLS,
                                   output_config={"effort": "low"}, messages=messages)
        tin += r.usage.input_tokens; tout += r.usage.output_tokens
        messages.append({"role": "assistant", "content": r.content})
        if r.stop_reason != "tool_use":
            break
        results = []
        for b in r.content:
            if b.type != "tool_use":
                continue
            calls += 1
            try:
                out, err = json.dumps(FUNCS[b.name](**b.input)), False
            except Exception as e:  # bad args or API error go back to the model, not the user
                out, err = str(e), True
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": out, "is_error": err})
        messages.append({"role": "user", "content": results})
    text = "".join(b.text for b in r.content if b.type == "text")
    field = lambda k: next((l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith(k + ":")), "")
    return {"answer": field("ANSWER"), "source": field("SOURCE"), "text": text, "tool_calls": calls,
            "refused": r.stop_reason == "refusal", "cost_usd": tin * PRICE_IN + tout * PRICE_OUT}


if __name__ == "__main__":
    print(ask(" ".join(sys.argv[1:]) or "What is the ClinVar classification of TP53 p.Arg175His?", anthropic.Anthropic())["text"])
