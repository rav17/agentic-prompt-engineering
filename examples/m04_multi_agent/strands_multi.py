"""Three multi-agent shapes in Strands. Pick the *simplest* one that fits.

* **Agents as tools** (supervisor/worker): the supervisor model decides when to call a specialist. Each
  specialist runs with a fresh, private context and returns one short answer.
* **Graph**: *you* define the order (and conditions) in code. No model decides the routing.
* **Swarm**: agents hand off to each other with a built-in ``handoff_to_agent`` tool and share context.

Who controls the flow? Agents-as-tools and Swarm: a model. Graph: your code. More model control means
more flexibility, more variance and more tokens.
"""

from __future__ import annotations

from typing import Any

from examples.m04_multi_agent.scripts import TASK, supervisor_script
from tools.mocks import FakeBedrockRuntime
from workforce import prompts
from workforce.adapters import strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import strands_model


def agents_as_tools(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    from strands import Agent

    fake = fake or supervisor_script()
    gateway = ToolGateway(Principal("demo", "coordinator"))
    availability = Agent(
        name="availability_specialist",
        model=strands_model(fake, small=True),
        system_prompt=prompts.load("availability_specialist"),
        tools=strands_tools(gateway, {"check_availability"}),  # least privilege: only the tool it needs
        callback_handler=None,
    )
    travel = Agent(
        name="travel_specialist",
        model=strands_model(fake, small=True),
        system_prompt=prompts.load("travel_specialist"),
        tools=strands_tools(gateway, {"search_flights", "search_hotels"}),
        callback_handler=None,
    )
    supervisor = Agent(
        model=strands_model(fake),
        system_prompt=prompts.load("supervisor"),
        tools=[
            availability.as_tool(
                name="availability_specialist",
                description="Find free employees. Input: skill, city, dates, headcount.",
            ),
            travel.as_tool(
                name="travel_specialist",
                description="Price flight and hotel. Input: route, headcount, nights.",
            ),
        ],
        callback_handler=None,
    )
    answer = str(supervisor(TASK))
    return {
        "answer": answer,
        "model_calls": len(fake.calls),
        "tools_run_by_application": [a["tool"] for a in gateway.audit],
        "usage": fake.total_usage,
    }


def graph(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Fixed pipeline: availability agent, then travel agent. Code, not a model, picks the order."""
    from strands import Agent
    from strands.multiagent import GraphBuilder

    fake = fake or FakeBedrockRuntime().reply_text("E100 free").reply_text("FL-PNQ-HOU-1, HT-HOU-1, 1810 USD")
    first = Agent(name="availability", model=strands_model(fake, small=True), callback_handler=None)
    second = Agent(name="travel", model=strands_model(fake, small=True), callback_handler=None)
    builder = GraphBuilder()
    builder.add_node(first, "availability")
    builder.add_node(second, "travel")
    builder.add_edge("availability", "travel")
    builder.set_entry_point("availability")
    builder.set_max_node_executions(4)  # stopping conditions: bound steps and time
    builder.set_execution_timeout(120)
    builder.set_max_node_executions(4)  # stopping conditions: bound steps and time
    builder.set_execution_timeout(120)
    result = builder.build()(TASK)
    return {
        "status": str(result.status),
        "order": [node.node_id for node in result.execution_order],
        "model_calls": len(fake.calls),
    }


def swarm(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Peer agents that hand off to each other. Shared context makes later calls longer, so watch tokens."""
    from strands import Agent
    from strands.multiagent import Swarm

    fake = fake or (
        FakeBedrockRuntime()
        .reply_tool_use(
            "handoff_to_agent",
            {"agent_name": "travel", "message": "E100 is free", "context": {"people": ["E100"]}},
        )
        .reply_text("Booked options ready.")
    )
    availability = Agent(
        name="availability",
        description="Finds free employees, then hands off to travel.",
        model=strands_model(fake, small=True),
        callback_handler=None,
    )
    travel = Agent(
        name="travel",
        description="Prices flights and hotels.",
        model=strands_model(fake, small=True),
        callback_handler=None,
    )
    result = Swarm([availability, travel], entry_point=availability, max_handoffs=3)(TASK)
    return {
        "status": str(result.status),
        "handoffs": [node.node_id for node in result.node_history],
        "model_calls": len(fake.calls),
    }


def main() -> None:
    print("agents as tools:", agents_as_tools())
    print("graph:", graph())
    print("swarm:", swarm())


if __name__ == "__main__":
    main()
