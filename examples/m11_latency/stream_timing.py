"""Measure time to first token (TTFT) and total time on a ConverseStream response.

A user watching a reply cares about two numbers: how long until something appears (TTFT) and how long
until it is finished (total). Streaming changes the first, not the second. :func:`time_stream` reads any
iterable of ConverseStream events and takes the clock as a parameter, so the same function times a live
stream with ``time.perf_counter`` and an offline one with :class:`tools.mocks.FakeClock`.

The offline demo uses **scripted pacing**: the delays are numbers chosen for the lesson, not measurements
of a model. Use the function on a real stream to get real numbers. In this repository live mode refuses
streaming calls because their token usage cannot be metered (``tools/live_budget.py``), so time a live
stream with your own client in a sandbox account.

Event shapes follow the ConverseStream reference: ``contentBlockDelta`` carries text (or tool input),
``messageStop`` carries the stop reason and ``metadata`` carries ``usage`` and ``metrics.latencyMs``.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

from tools.mocks import FakeClock


@dataclass(frozen=True)
class StreamTiming:
    ttft_s: float | None  # seconds until the first content (text or tool input); None if there was none
    total_s: float  # seconds until the stream ended
    chunks: int  # content chunks received
    text: str
    output_tokens: int | None  # from the metadata event, when the stream sent one
    reported_latency_ms: int | None  # the service's own figure from the metadata event

    @property
    def tokens_per_second(self) -> float | None:
        """Generation speed after the first token. ``None`` when it cannot be computed."""
        if not self.output_tokens or self.ttft_s is None or self.total_s <= self.ttft_s:
            return None
        return self.output_tokens / (self.total_s - self.ttft_s)


def _content(event: dict[str, Any]) -> str | None:
    """The text or tool-input fragment in a ``contentBlockDelta`` event, or ``None``."""
    delta = event.get("contentBlockDelta", {}).get("delta", {})
    if delta.get("text"):
        return delta["text"]
    tool_input = delta.get("toolUse", {}).get("input")
    return tool_input if tool_input else None


def time_stream(
    events: Iterable[dict[str, Any]], clock: Callable[[], float] = time.perf_counter
) -> StreamTiming:
    """Consume a stream and time it. Pass ``response["stream"]`` from ``converse_stream``."""
    start = clock()
    first: float | None = None
    chunks, parts = 0, []
    usage: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    for event in events:
        piece = _content(event)
        if piece is not None:
            if first is None:
                first = clock() - start
            chunks += 1
            if "text" in event["contentBlockDelta"]["delta"]:
                parts.append(piece)
        if "metadata" in event:
            usage = event["metadata"].get("usage", {})
            metrics = event["metadata"].get("metrics", {})
    return StreamTiming(
        ttft_s=first,
        total_s=clock() - start,
        chunks=chunks,
        text="".join(parts),
        output_tokens=usage.get("outputTokens"),
        reported_latency_ms=metrics.get("latencyMs"),
    )


def scripted_stream(
    text: str,
    *,
    chunk_chars: int,
    clock: FakeClock,
    first_token_s: float,
    seconds_per_chunk: float,
    output_tokens: int,
) -> Iterator[dict[str, Any]]:
    """ConverseStream-shaped events whose pacing is scripted on a fake clock. Not a measurement."""
    yield {"messageStart": {"role": "assistant"}}
    clock.advance(first_token_s)  # the wait before anything appears: the model reads the whole prompt first
    for index in range(0, len(text), chunk_chars):
        yield {
            "contentBlockDelta": {
                "delta": {"text": text[index : index + chunk_chars]},
                "contentBlockIndex": 0,
            }
        }
        clock.advance(seconds_per_chunk)
    yield {"contentBlockStop": {"contentBlockIndex": 0}}
    yield {"messageStop": {"stopReason": "end_turn"}}
    total_ms = int((first_token_s + seconds_per_chunk * -(-len(text) // chunk_chars)) * 1000)
    yield {"metadata": {"usage": {"outputTokens": output_tokens}, "metrics": {"latencyMs": total_ms}}}


def compare_waits(timing: StreamTiming) -> dict[str, float | None]:
    """What the person waits for with and without streaming. Without it they see nothing until the end."""
    saved = None if timing.ttft_s is None else round(timing.total_s - timing.ttft_s, 3)
    return {
        "seconds_to_first_text_streaming": None if timing.ttft_s is None else round(timing.ttft_s, 3),
        "seconds_to_first_text_not_streaming": round(timing.total_s, 3),
        "seconds_saved_before_anything_appears": saved,
    }


def check_budget(timing: StreamTiming, *, max_ttft_s: float, max_total_s: float) -> list[str]:
    """Failures against a latency budget. An empty list means the budget holds."""
    problems = []
    if timing.ttft_s is None:
        problems.append("no content arrived")
    elif timing.ttft_s > max_ttft_s:
        problems.append(f"time to first token {timing.ttft_s:.2f}s is over {max_ttft_s:.2f}s")
    if timing.total_s > max_total_s:
        problems.append(f"total time {timing.total_s:.2f}s is over {max_total_s:.2f}s")
    return problems


def main() -> None:
    answer = "Booking proposed: 1 welder, Pune to Houston, 4 nights, 1810 USD. A coordinator must approve."
    clock = FakeClock()
    timing = time_stream(
        scripted_stream(
            answer, chunk_chars=12, clock=clock, first_token_s=0.8, seconds_per_chunk=0.05, output_tokens=24
        ),
        clock,
    )
    print("scripted pacing, not a measurement")
    print(f"first text after {timing.ttft_s:.2f}s, done after {timing.total_s:.2f}s, {timing.chunks} chunks")
    print(compare_waits(timing))
    print("budget problems:", check_budget(timing, max_ttft_s=1.0, max_total_s=1.5) or "none")


if __name__ == "__main__":
    main()
