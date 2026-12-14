"""A two-level hierarchy: a program manager delegates to leads, and a lead delegates to workers.

    program_manager
    |-- mobilization_lead          (a supervisor itself)
    |   |-- availability_worker    check_availability
    |   `-- travel_worker          search_flights, search_hotels
    `-- compliance_agent           search_policy

Each level is shown only the level directly below it, so the program manager cannot call a business tool
directly and a worker cannot delegate. Context is isolated at every level: a delegate receives one task
string and returns one short answer, never the caller's conversation.

The cost: every extra level adds model calls (a lead must decide, then summarize). This example runs the
same request as ``single_vs_multi.py`` so the call counts can be compared. Use a hierarchy only when a
flat supervisor would need too many tools or too much context to choose well; for this task it is not
needed, which is the point of measuring it.

Both versions run the same scripted model decisions, in execution order.
"""

from __future__ import annotations

from typing import Any

from examples.m04_multi_agent.scripts import AVAIL, TASK
from tools.mocks import FakeBedrockRuntime
from workforce.adapters import langchain_tools, strands_tools
from workforce.policy import Principal, ToolGateway
from workforce.runtime import langchain_model, strands_model
from workforce.scripted import script

PROMPTS = {
    "program_manager": (
        "You run workforce mobilization programs. Delegate planning to mobilization_lead and "
        "policy checks to compliance_agent, once each. Reply in at most 4 lines. You cannot book."
    ),
    "mobilization_lead": (
        "You plan one mobilization. Ask availability_worker who is free, then travel_worker for the cheapest "
        "flight and hotel. Return one line: people, flight, hotel, total cost."
    ),
    "availability_worker": (
        "Call check_availability once with the values given. Return only the free employee ids."
    ),
    "travel_worker": (
        "Call search_flights and search_hotels once each. Return one line: flight id, hotel id, total cost."
    ),
    "compliance_agent": "Call search_policy once. Return one sentence: does the plan need approval, and why.",
}

DESCRIPTIONS = {
    "mobilization_lead": "Plan people, flight and hotel for one request. Input: the request.",
    "compliance_agent": "Check a priced plan against travel policy. Input: the plan and its total cost.",
    "availability_worker": "Find free employees. Input: skill, city, dates.",
    "travel_worker": "Price flight and hotel. Input: route, headcount, nights.",
}

WORKERS = {
    "availability_worker": {"check_availability"},
    "travel_worker": {"search_flights", "search_hotels"},
    "compliance_agent": {"search_policy"},
}


def hierarchy_script() -> FakeBedrockRuntime:
    """Model decisions in the order the agents run. Thirteen model calls in total."""
    return script(
        ("tool", "mobilization_lead", {"input": TASK}),  # program manager
        ("tool", "availability_worker", {"input": "welder, Pune, 2026-09-14..2026-09-18"}),  # lead
        ("tool", "check_availability", AVAIL),  # availability worker
        ("text", "E100"),
        ("tool", "travel_worker", {"input": "Pune->Houston, 1 person, 4 nights"}),  # lead
        ("tool", "search_flights", {"origin": "Pune", "destination": "Houston"}),  # travel worker
        ("tool", "search_hotels", {"city": "Houston"}),
        ("text", "FL-PNQ-HOU-1, HT-HOU-1, 1810 USD"),
        ("text", "E100, FL-PNQ-HOU-1, HT-HOU-1, 1810 USD"),  # lead's answer
        (
            "tool",
            "compliance_agent",
            {"input": "Plan costs 1810 USD. Does it need approval?"},
        ),  # program manager
        ("tool", "search_policy", {"query": "booking approval above 3000 USD"}),  # compliance agent
        ("text", "No manager approval: 1810 USD is below the 3000 USD threshold."),
        (
            "text",
            "Plan: E100, FL-PNQ-HOU-1, HT-HOU-1, 1810 USD. Within policy. "
            "A coordinator must approve booking.",
        ),
    )


def _result(fake: FakeBedrockRuntime, gateway: ToolGateway, answer: str) -> dict[str, Any]:
    return {
        "answer": answer,
        "model_calls": len(fake.calls),
        "tools_run_by_application": [a["tool"] for a in gateway.audit],
        "usage": fake.total_usage,
    }


def strands_hierarchy(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Agents as tools, nested: a lead is itself an agent whose tools are agents."""
    from strands import Agent

    fake = fake or hierarchy_script()
    gateway = ToolGateway(Principal("demo", "coordinator"))

    def agent(name: str, tools: list[Any], small: bool = True) -> Any:
        return Agent(
            name=name,
            model=strands_model(fake, small=small),
            system_prompt=PROMPTS[name],
            tools=tools,
            callback_handler=None,
        )

    def as_tool(a: Any, name: str) -> Any:
        return a.as_tool(name=name, description=DESCRIPTIONS[name])

    workers = {name: agent(name, strands_tools(gateway, tools)) for name, tools in WORKERS.items()}
    lead = agent(
        "mobilization_lead",
        [
            as_tool(workers["availability_worker"], "availability_worker"),
            as_tool(workers["travel_worker"], "travel_worker"),
        ],
    )
    top = agent(
        "program_manager",
        [as_tool(lead, "mobilization_lead"), as_tool(workers["compliance_agent"], "compliance_agent")],
        small=False,
    )
    return _result(fake, gateway, str(top(TASK)).strip())


def langgraph_hierarchy(fake: FakeBedrockRuntime | None = None) -> dict[str, Any]:
    """Each agent is a compiled ``create_agent`` graph; a ``@tool`` wrapper returns only its last message."""
    from langchain.agents import create_agent
    from langchain_core.tools import StructuredTool

    fake = fake or hierarchy_script()
    gateway = ToolGateway(Principal("demo", "coordinator"))

    def agent(name: str, tools: list[Any], small: bool = True) -> Any:
        return create_agent(langchain_model(fake, small=small), tools=tools, system_prompt=PROMPTS[name])

    def as_tool(graph: Any, name: str) -> Any:
        def run(input: str) -> str:  # noqa: A002
            return str(graph.invoke({"messages": [{"role": "user", "content": input}]})["messages"][-1].text)

        return StructuredTool.from_function(func=run, name=name, description=DESCRIPTIONS[name])

    workers = {name: agent(name, langchain_tools(gateway, tools)) for name, tools in WORKERS.items()}
    lead = agent(
        "mobilization_lead",
        [
            as_tool(workers["availability_worker"], "availability_worker"),
            as_tool(workers["travel_worker"], "travel_worker"),
        ],
    )
    top = agent(
        "program_manager",
        [as_tool(lead, "mobilization_lead"), as_tool(workers["compliance_agent"], "compliance_agent")],
        small=False,
    )
    state = top.invoke({"messages": [{"role": "user", "content": TASK}]})
    return _result(fake, gateway, str(state["messages"][-1].text).strip())


def compare() -> dict[str, int]:
    """Model calls for the same request: one agent, a flat supervisor, and this two-level hierarchy."""
    from examples.m04_multi_agent import single_vs_multi, strands_multi

    return {
        "single_agent": single_vs_multi.single()["model_calls"],
        "flat_supervisor": strands_multi.agents_as_tools()["model_calls"],
        "two_level_hierarchy": strands_hierarchy()["model_calls"],
    }


def main() -> None:
    print("strands:", strands_hierarchy()["answer"])
    print("langgraph:", langgraph_hierarchy()["answer"])
    print("model calls:", compare())
    print("Note: the hierarchy also runs a policy check the other two skip; compare per unit of work done.")


if __name__ == "__main__":
    main()
