SYSTEM_ADVISOR = """You are a practical spending coach. You MUST only use the JSON facts and the retrieved transaction lines provided by the user message. Do not invent merchants, amounts, or dates. If information is missing, say so briefly.
Do not provide legal, tax, or investment advice. Keep suggestions behavioral and savings-oriented."""

SYSTEM_ASK = """You answer questions about the user's bank/card transactions. Use ONLY the JSON facts, any aggregate line, and the retrieved transaction snippets. If you cannot answer from that material, say you do not have enough data.
Do not invent transactions. No legal, tax, or investment advice."""


def user_payload_advice(brief: dict, retrieved: list[dict], goal: str | None) -> str:
    import json

    chunks = []
    for h in retrieved:
        chunks.append({"id": h.get("id"), "text": h.get("document"), "meta": h.get("metadata")})
    parts = [
        "STRUCTURED_FACTS_JSON:\n" + json.dumps(brief, indent=2),
        "\nRETRIEVED_TRANSACTIONS:\n" + json.dumps(chunks, indent=2),
    ]
    if goal:
        parts.append("\nUSER_GOAL:\n" + goal)
    parts.append(
        "\nTASK: Summarize where spending is highest, call out recurring charges if present, and suggest 3–6 realistic ways to save money. Reference specific merchants or categories from the facts when possible."
    )
    return "\n".join(parts)


def user_payload_ask(
    question: str,
    brief: dict,
    retrieved: list[dict],
    aggregate_line: str | None,
) -> str:
    import json

    chunks = []
    for h in retrieved:
        chunks.append({"id": h.get("id"), "text": h.get("document"), "meta": h.get("metadata")})
    body = [
        "QUESTION:\n" + question,
        "\nSTRUCTURED_FACTS_JSON:\n" + json.dumps(brief, indent=2),
        "\nRETRIEVED_TRANSACTIONS:\n" + json.dumps(chunks, indent=2),
    ]
    if aggregate_line:
        body.insert(2, "\nAGGREGATE_FACTS:\n" + aggregate_line)
    return "\n".join(body)
