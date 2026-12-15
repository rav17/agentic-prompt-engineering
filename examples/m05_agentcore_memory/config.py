"""Build the ``CreateMemory`` request for a user-facing agent, and check the namespace rules.

AgentCore Memory has two layers. **Short-term memory** is the raw event log of a session; it exists with or
without strategies. **Long-term memory** is produced asynchronously by *strategies* that extract records
from those events. The built-in strategies:

===============  ===============================  =================  ==============================
Strategy         Extracts                         Usual scope        Use for
===============  ===============================  =================  ==============================
user preference  choices, styles, settings        actor              personalising every session
semantic         facts stated in the chat         actor              not asking users to repeat
summary          running summary of one chat      actor + session    resuming a long session
episodic         episodes + reflections           actor (+ session)  learning from past tasks
===============  ===============================  =================  ==============================

:func:`user_facing_memory` returns the recommended starting set for an agent that talks to people: user
preference and semantic at actor scope, summary at session scope. Episodic memory is opt-in because it
pays off only for repeated multi-step tasks and its reflections change future behaviour, so they need
review. Every request is validated against the real service model in the tests (botocore ``Stubber``).

Nothing here calls AWS. ``create_memory`` with this request creates a billable resource.
"""

from __future__ import annotations

import re
from typing import Any

from tools.cleanup import owner_tags

ACTOR = "/strategy/{memoryStrategyId}/actor/{actorId}/"
SESSION = "/strategy/{memoryStrategyId}/actor/{actorId}/session/{sessionId}/"
_VARIABLE = re.compile(r"\{(\w+)\}")
_KNOWN_VARIABLES = {"memoryStrategyId", "actorId", "sessionId"}


class NamespaceError(ValueError):
    """A namespace that would mix users, collide by prefix, or break a strategy rule."""


def check_namespace(namespace: str, *, needs_actor: bool = True) -> str:
    """Leading and trailing slash (prevents prefix collisions), known variables, and per-user scoping."""
    if not (namespace.startswith("/") and namespace.endswith("/")):
        raise NamespaceError(
            f"{namespace!r}: start and end with '/' so '/actor/al/' never matches '/actor/alice/'"
        )
    unknown = set(_VARIABLE.findall(namespace)) - _KNOWN_VARIABLES
    if unknown:
        raise NamespaceError(
            f"{namespace!r}: unknown variables {sorted(unknown)}; custom keys need namespaceKeys"
        )
    if needs_actor and "{actorId}" not in namespace:
        raise NamespaceError(
            f"{namespace!r}: no {{actorId}}, so every user's memories would share one namespace"
        )
    return namespace


def _strategy(kind: str, name: str, namespace: str, description: str, record_ttl_days: int | None) -> dict:
    body: dict[str, Any] = {
        "name": name,
        "description": description,
        "namespaceTemplates": [check_namespace(namespace)],
    }
    if record_ttl_days is not None:
        if record_ttl_days < 31:
            raise ValueError("record expiry must be at least 31 days")
        # A tagged union: set the days to add a time-to-live; the separate "REMOVE" action clears one.
        body["recordExpirySpecification"] = {"recordExpiryDurationDays": record_ttl_days}
    return {kind: body}


def episodic_strategy(
    name: str = "task_episodes",
    episodes_namespace: str = SESSION,
    reflections_namespace: str = ACTOR,
    record_ttl_days: int | None = 90,
) -> dict:
    """Episodes per session, reflections across sessions.

    The reflections namespace must be a parent path of the episodes namespace, so reflections can draw on
    all of an actor's episodes.
    """
    check_namespace(episodes_namespace)
    check_namespace(reflections_namespace)
    if not episodes_namespace.startswith(reflections_namespace):
        raise NamespaceError("the reflections namespace must be a parent path of the episodes namespace")
    strategy = _strategy(
        "episodicMemoryStrategy", name, episodes_namespace, "Completed task episodes", record_ttl_days
    )
    strategy["episodicMemoryStrategy"]["reflectionConfiguration"] = {
        "namespaceTemplates": [reflections_namespace]
    }
    return strategy


def user_facing_memory(
    name: str,
    *,
    event_expiry_days: int = 30,
    with_episodic: bool = False,
    summary_ttl_days: int = 31,
    encryption_key_arn: str | None = None,
) -> dict[str, Any]:
    """``CreateMemory`` keyword arguments for an agent that talks to users.

    * **User preference** and **semantic** at actor scope, with no record expiry: durable and compact.
    * **Summary** at session scope with the shortest allowed record expiry: it matters while a
      conversation is recent and fades quickly.
    * **Episodic** only when ``with_episodic``: for repeated multi-step tasks.
    * Raw events expire after ``event_expiry_days``; keep it as short as resuming a conversation needs.
    """
    # The API accepts 3 to 3650; the developer guide documents up to 365 days. Stay within both.
    if not 3 <= event_expiry_days <= 365:
        raise ValueError("raw events can be kept for 3 to 365 days")
    strategies = [
        _strategy("userPreferenceMemoryStrategy", "preferences", ACTOR, "Stable user preferences", None),
        _strategy("semanticMemoryStrategy", "facts", ACTOR, "Facts the user has stated", None),
        _strategy(
            "summaryMemoryStrategy", "session_summary", SESSION, "Running session summary", summary_ttl_days
        ),
    ]
    if with_episodic:
        strategies.append(episodic_strategy())
    request: dict[str, Any] = {
        "name": name,
        "description": "User-facing agent memory: preferences, facts and session summaries",
        "eventExpiryDuration": event_expiry_days,
        "memoryStrategies": strategies,
        "tags": owner_tags(),  # lets tools/cleanup.py find and delete what this library created
    }
    if encryption_key_arn:
        request["encryptionKeyArn"] = encryption_key_arn  # a customer managed KMS key for sensitive data
    return request


def namespace_for(template: str, *, strategy_id: str, actor_id: str, session_id: str | None = None) -> str:
    """Resolve a namespace template for retrieval.

    ``actor_id`` must come from authentication, never from the conversation.
    """
    values = {"memoryStrategyId": strategy_id, "actorId": actor_id, "sessionId": session_id or ""}
    resolved = _VARIABLE.sub(lambda m: values[m.group(1)], template)
    if "//" in resolved:
        raise NamespaceError(f"{template!r} needs a session ID")
    return resolved
