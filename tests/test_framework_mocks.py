"""One FakeBedrockRuntime serves the Strands, LangChain/LangGraph and AgentCore Memory integrations."""

import warnings

import pytest

from tools.mocks import (
    FakeAgentCoreMemory,
    FakeBedrockRuntime,
    langchain_bedrock_chat,
    strands_bedrock_model,
    strands_memory_session_manager,
)

POLICY = "You are a support agent for Acme Retail.\n" + "\n".join(
    f"Rule {i}: returns within 30 days need a receipt; refunds go to the original payment method."
    for i in range(60)
)

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def has_cache_point(blocks) -> bool:
    return any("cachePoint" in b for b in blocks)


def test_strands_cache_config_reads_system_prompt_from_cache():
    from strands import Agent, tool
    from strands.models.model import CacheConfig

    @tool
    def order_status(order_id: str) -> str:
        """Look up an order's shipping status.

        Args:
            order_id: The order ID.
        """
        return f"Order {order_id}: shipped"

    fake = FakeBedrockRuntime()
    fake.reply_tool_use("order_status", {"order_id": "A-1"}).reply_text("Shipped.").reply_text(
        "Bring the receipt."
    )
    model = strands_bedrock_model(fake, cache_config=CacheConfig(strategy="auto"))
    agent = Agent(model=model, system_prompt=POLICY, tools=[order_status], callback_handler=None)
    agent("Where is order A-1?")
    agent("Can I return it?")
    assert len(fake.calls) == 3
    assert all(has_cache_point(c.request["system"]) for c in fake.calls)
    assert fake.calls[0].usage["cacheWriteInputTokens"] > 0
    assert all(c.usage["cacheReadInputTokens"] > 0 for c in fake.calls[1:])


def test_langchain_agent_with_bedrock_prompt_caching_middleware():
    from langchain.agents import create_agent
    from langchain_aws.middleware.prompt_caching import BedrockPromptCachingMiddleware
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver

    @tool
    def order_status(order_id: str) -> str:
        """Look up an order's shipping status."""
        return f"Order {order_id}: shipped"

    fake = FakeBedrockRuntime()
    fake.reply_tool_use("order_status", {"order_id": "A-1"}).reply_text("Shipped.").reply_text(
        "Bring the receipt."
    )
    agent = create_agent(
        langchain_bedrock_chat(fake),
        tools=[order_status],
        system_prompt=POLICY,
        middleware=[BedrockPromptCachingMiddleware()],
        checkpointer=InMemorySaver(),
    )
    cfg = {"configurable": {"thread_id": "t1"}}
    agent.invoke({"messages": [{"role": "user", "content": "Where is order A-1?"}]}, cfg)
    out = agent.invoke({"messages": [{"role": "user", "content": "Can I return it?"}]}, cfg)
    assert all(has_cache_point(c.request["system"]) for c in fake.calls)
    assert fake.calls[-1].usage["cacheReadInputTokens"] > 0
    assert out["messages"][-1].usage_metadata["input_token_details"]["cache_read"] > 0


def test_strands_agentcore_memory_injects_user_context_into_latest_user_message():
    from bedrock_agentcore.memory.integrations.strands.config import RetrievalConfig
    from strands import Agent

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mem = FakeAgentCoreMemory()
        mem.add_record("/preferences/user-1/", "User prefers email over phone for return updates.")
        mem.add_record("/preferences/user-1/", "User's favourite colour is green.")
        fake = FakeBedrockRuntime().reply_text("We'll email you.")
        manager = strands_memory_session_manager(
            mem,
            session_id="s1",
            actor_id="user-1",
            retrieval_config={"/preferences/{actorId}/": RetrievalConfig(top_k=3, relevance_score=0.1)},
        )
        Agent(
            model=strands_bedrock_model(fake),
            system_prompt="You are a support agent.",
            session_manager=manager,
            callback_handler=None,
        )("How will you send updates about my return?")
    latest = fake.calls[-1].request["messages"][-1]
    texts = [b.get("text", "") for b in latest["content"]]
    assert latest["role"] == "user"
    assert texts[0].startswith("<user_context>") and "email" in texts[0]
    assert "green" not in texts[0]  # below relevance_score, filtered client-side
    assert fake.calls[-1].request["system"][0]["text"] == "You are a support agent."  # prefix untouched
    assert mem.meter.ltm_retrieval_requests == 1 and mem.meter.events_created >= 2


def test_strands_agentcore_memory_context_is_not_repeated_in_tool_loop_or_restored_history():
    from bedrock_agentcore.memory.integrations.strands.config import RetrievalConfig
    from strands import Agent
    from strands.hooks import AfterInvocationEvent, HookProvider, HookRegistry

    class DropInjectedMemory(HookProvider):
        def register_hooks(self, registry: HookRegistry, **kwargs):
            registry.add_callback(AfterInvocationEvent, self.drop)

        @staticmethod
        def drop(event: AfterInvocationEvent) -> None:
            for message in event.agent.messages:
                if message["role"] != "user":
                    continue
                content = message["content"]
                if (
                    content
                    and content[0].get("text", "").startswith("<user_context>")
                    and content[0].get("text", "").endswith("</user_context>")
                ):
                    content.pop(0)

    from strands import tool

    @tool
    def order_status(order_id: str) -> str:
        """Look up an order's status."""
        return f"Order {order_id}: shipped"

    def manager(mem):
        return strands_memory_session_manager(
            mem,
            session_id="s1",
            actor_id="user-1",
            retrieval_config={"/preferences/{actorId}/": RetrievalConfig(top_k=1, relevance_score=0.0)},
        )

    def context_blocks(request):
        return sum(
            1
            for message in request["messages"]
            for block in message["content"]
            if block.get("text", "").startswith("<user_context>")
        )

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mem = FakeAgentCoreMemory()
        mem.add_record("/preferences/user-1/", "User prefers email updates about orders.")
        fake = (
            FakeBedrockRuntime()
            .reply_tool_use("order_status", {"order_id": "A-1"})
            .reply_text("Order A-1 has shipped.")
        )
        agent = Agent(
            model=strands_bedrock_model(fake),
            system_prompt="You are a support agent.",
            tools=[order_status],
            session_manager=manager(mem),
            hooks=[DropInjectedMemory()],
            callback_handler=None,
        )

        agent("Where is order A-1?")
        assert len(fake.calls) == 2  # model call, tool call, then model call
        assert [context_blocks(call.request) for call in fake.calls] == [1, 1]
        assert not any(
            block.get("text", "").startswith("<user_context>")
            for message in agent.messages
            if message["role"] == "user"
            for block in message["content"]
        )

        # A new Agent restores the persisted conversation from the same AgentCore Memory session.
        fake.reply_text("It arrives tomorrow.")
        restored = Agent(
            model=strands_bedrock_model(fake),
            system_prompt="You are a support agent.",
            tools=[order_status],
            session_manager=manager(mem),
            hooks=[DropInjectedMemory()],
            callback_handler=None,
        )
        restored("When will it arrive?")

    assert len(fake.calls) == 3
    assert context_blocks(fake.calls[-1].request) == 1
    restored_text = [
        block.get("text", "")
        for message in fake.calls[-1].request["messages"]
        for block in message["content"]
    ]
    assert "Where is order A-1?" in restored_text
    assert mem.meter.ltm_retrieval_requests == 2
