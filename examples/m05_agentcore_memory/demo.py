"""Recall AgentCore Memory into a prompt, two ways, offline.

1. **Strands, managed:** ``AgentCoreMemorySessionManager`` with a ``retrieval_config`` per namespace. It
   retrieves before each invocation and puts the records in the latest user message inside a tag.
2. **Framework-free:** :mod:`prompt_memory` builds the retrieval requests, selects records by score and
   token budget, and assembles a labelled ``<user_memory>`` block. Use this with LangGraph or plain Converse.

``FakeAgentCoreMemory`` scores by word overlap, not embeddings, so thresholds here are illustrative.
"""

from __future__ import annotations

import json
import warnings
from typing import Any

from examples.m05_agentcore_memory.config import ACTOR, SESSION, namespace_for
from examples.m05_agentcore_memory.prompt_memory import (
    MEMORY_RULE,
    Source,
    retrieval_requests,
    select,
    user_turn,
)
from tools.mocks import (
    FakeAgentCoreMemory,
    FakeBedrockRuntime,
    strands_bedrock_model,
    strands_memory_session_manager,
)

ACTOR_ID = "coordinator-7"  # from the identity provider, never from the conversation
SESSION_ID = "s-2026-10-01"
SYSTEM = "You coordinate workforce travel for Meridian. Reply in at most 4 lines.\n" + MEMORY_RULE

PREFS = namespace_for(ACTOR, strategy_id="preferences", actor_id=ACTOR_ID)
FACTS = namespace_for(ACTOR, strategy_id="facts", actor_id=ACTOR_ID)
SUMMARY = namespace_for(SESSION, strategy_id="session_summary", actor_id=ACTOR_ID, session_id=SESSION_ID)
OTHER_USER = namespace_for(ACTOR, strategy_id="preferences", actor_id="coordinator-9")

QUESTION = "Plan hotel and flights for the Houston welding crew next week."


def seeded_memory() -> FakeAgentCoreMemory:
    memory = FakeAgentCoreMemory()
    memory.add_record(
        PREFS, "Prefers the cheapest hotel for crews; flights with at most one stop.", "preferences"
    )
    memory.add_record(PREFS, "Likes replies in short bullet points.", "preferences")
    memory.add_record(FACTS, "Their welding crew is based in Pune.", "facts")
    memory.add_record(
        FACTS, "Their team's favourite canteen dish is biryani.", "facts"
    )  # true but irrelevant
    memory.add_record(
        SUMMARY, "Earlier today: agreed the Houston job runs 2026-10-05 to 2026-10-08.", "session_summary"
    )
    memory.add_record(OTHER_USER, "Prefers business class.", "preferences")  # another user: must never appear
    return memory


def strands_managed() -> dict[str, Any]:
    from bedrock_agentcore.memory.integrations.strands.config import RetrievalConfig
    from strands import Agent

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        memory = seeded_memory()
        fake = FakeBedrockRuntime().reply_text(
            "Cheapest hotel, one-stop flights from Pune, 2026-10-05 to 10-08."
        )
        manager = strands_memory_session_manager(
            memory,
            session_id=SESSION_ID,
            actor_id=ACTOR_ID,
            retrieval_config={
                "/strategy/preferences/actor/{actorId}/": RetrievalConfig(top_k=2, relevance_score=0.15),
                "/strategy/facts/actor/{actorId}/": RetrievalConfig(top_k=3, relevance_score=0.15),
            },
        )
        Agent(
            model=strands_bedrock_model(fake),
            system_prompt=SYSTEM,
            session_manager=manager,
            callback_handler=None,
        )(QUESTION)
    request = fake.calls[-1].request
    latest = request["messages"][-1]
    return {
        "system_prompt_unchanged": request["system"][0]["text"] == SYSTEM,
        "injected_block": latest["content"][0]["text"],
        "user_text": latest["content"][-1]["text"],
        "retrieval_calls": memory.meter.ltm_retrieval_requests,
    }


def framework_free() -> dict[str, Any]:
    memory = seeded_memory()
    sources = [
        Source("preferences", PREFS, top_k=2, min_score=0.15),
        Source("facts", FACTS, top_k=3, min_score=0.15),
        Source("session_summary", SUMMARY, top_k=1, min_score=0.0),  # the current session: always relevant
    ]
    requests = retrieval_requests("mem-1", QUESTION, sources)
    records = {
        s.label: memory.retrieve_memory_records(**r)["memoryRecordSummaries"]
        for s, r in zip(sources, requests, strict=True)
    }
    chosen, tokens = select(records, sources)
    return {
        "requests": requests,
        "chosen": chosen,
        "memory_tokens": tokens,
        "user_turn": user_turn(QUESTION, chosen),
    }


def main() -> None:
    managed = strands_managed()
    print("Strands session manager")
    print("  system prompt unchanged:", managed["system_prompt_unchanged"])
    print("  injected into the latest user message:\n   ", managed["injected_block"].replace("\n", "\n    "))
    print("\nFramework-free assembly")
    free = framework_free()
    print(json.dumps(free["chosen"], indent=2))
    print(f"  memory adds about {free['memory_tokens']} tokens to this turn")
    print("\n" + free["user_turn"])


if __name__ == "__main__":
    main()
