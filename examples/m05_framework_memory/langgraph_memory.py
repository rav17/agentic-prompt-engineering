"""Short-term and long-term memory in LangGraph.

* **Short-term:** a *checkpointer* saves the conversation state per ``thread_id``. A new thread starts empty.
* **Long-term:** a *store* holds facts across threads, keyed by a namespace such as ``("facts", user_id)``.
* **Trimming:** a ``before_model`` middleware keeps only the last few messages in the model request.

``InMemorySaver`` and ``InMemoryStore`` are for learning. On AWS use ``langgraph-checkpoint-aws``
(``DynamoDBSaver`` or the AgentCore Memory saver and store) so state survives restarts and scales out.
"""

from __future__ import annotations

from typing import Any

from tools.live import load_env
from tools.mocks import FakeBedrockRuntime
from workforce.runtime import langchain_model, mode

KEEP_LAST = 4


def build_agent(fake: FakeBedrockRuntime | None, keep_last: int | None = KEEP_LAST):
    from langchain.agents import create_agent
    from langchain.agents.middleware import before_model
    from langchain_core.messages import RemoveMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.graph.message import REMOVE_ALL_MESSAGES
    from langgraph.store.memory import InMemoryStore

    middleware = []
    if keep_last:

        @before_model
        def trim_history(state, runtime):  # runs before every model call
            messages = state["messages"]
            if len(messages) <= keep_last:
                return None
            # Replace the stored list with the last few messages. The checkpoint keeps what we return.
            return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *messages[-keep_last:]]}

        middleware.append(trim_history)

    store = InMemoryStore()
    agent = create_agent(
        langchain_model(fake),
        tools=[],
        system_prompt="You collect mobilization details. Reply in one short sentence.",
        middleware=middleware,
        checkpointer=InMemorySaver(),
        store=store,
    )
    return agent, store


def run(keep_last: int | None = KEEP_LAST, fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    from examples.m05_framework_memory.strands_memory import TURNS

    fake = fake or FakeBedrockRuntime(default_text="Noted.")
    agent, store = build_agent(fake, keep_last)
    config = {"configurable": {"thread_id": "crew-1"}}
    for turn in TURNS:
        agent.invoke({"messages": [{"role": "user", "content": turn}]}, config)
    store.put(("facts", "user-1"), "origin", {"value": "Pune"})  # long-term fact, visible from any thread
    other_thread = agent.get_state({"configurable": {"thread_id": "crew-2"}})
    return {
        "mode": mode(fake),
        "messages_sent_per_call": [len(c.request["messages"]) for c in fake.calls],
        "new_thread_has_history": bool(other_thread.values),
        "long_term_fact": store.get(("facts", "user-1"), "origin").value,
    }


def main() -> None:
    load_env()
    for keep in (None, KEEP_LAST):
        print(f"keep_last={keep}:", run(keep))


if __name__ == "__main__":
    main()
