"""Flipped interaction with application-side limits, runnable offline.

The model's job is to ask questions. The application's job is to keep the interview honest:
only unfilled slots may be asked about, one question per turn, no finishing while required
slots are open, and a hard cap on questions. A scripted stand-in plays the model.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Slot:
    name: str
    check: Callable[[str], str | None]  # returns an error message or None


def _date(value: str) -> str | None:
    return None if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else "use the form YYYY-MM-DD"


def _impact(value: str) -> str | None:
    return None if value in {"blocked", "slow", "minor"} else "answer blocked, slow or minor"


def _text(value: str) -> str | None:
    return None if value.strip() else "must not be empty"


SLOTS = (Slot("device", _text), Slot("first_seen", _date), Slot("impact", _impact))


@dataclass(frozen=True)
class Turn:
    """What the model returns: ask about one slot, or say it is done."""

    kind: str  # "ask" or "done"
    slot: str = ""
    text: str = ""


@dataclass
class Interview:
    values: dict[str, str] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)
    questions: int = 0
    stopped: str = ""  # "complete", "question_limit" or "turn_limit"
    log: list[str] = field(default_factory=list)

    def open_slots(self, slots: Iterable[Slot]) -> list[str]:
        return [s.name for s in slots if s.name not in self.values and s.name not in self.unknown]


class ScriptedInterviewer:
    """Returns canned turns in order and records the state summary it was shown."""

    def __init__(self, turns: Iterable[Turn]):
        self._turns = iter(turns)
        self.seen: list[str] = []

    def __call__(self, state: str) -> Turn:
        self.seen.append(state)
        return next(self._turns)


def run_interview(
    interviewer: Callable[[str], Turn],
    answer: Callable[[str], str],
    slots: tuple[Slot, ...] = SLOTS,
    max_questions: int = 5,
    max_turns: int = 12,
) -> Interview:
    by_name = {s.name: s for s in slots}
    result = Interview()
    feedback = ""
    for _ in range(max_turns):
        state = f"filled={result.values} unknown={result.unknown} open={result.open_slots(slots)}{feedback}"
        feedback = ""
        turn = interviewer(state)
        if turn.kind == "done":
            if result.open_slots(slots):
                feedback = f" error: cannot finish, still open: {', '.join(result.open_slots(slots))}"
                continue
            result.stopped = "complete"
            return result
        if turn.slot not in by_name or turn.slot not in result.open_slots(slots):
            feedback = (
                f" error: '{turn.slot}' is not an open slot. Open: {', '.join(result.open_slots(slots))}"
            )
            continue
        if result.questions >= max_questions:
            result.stopped = "question_limit"
            return result
        result.questions += 1
        reply = answer(turn.text).strip()
        result.log.append(f"Q: {turn.text} | A: {reply}")
        if reply.lower() in {"i don't know", "skip"}:
            result.unknown.append(turn.slot)
            continue
        error = by_name[turn.slot].check(reply)
        if error:
            feedback = f" error: answer for '{turn.slot}' was rejected: {error}"
            continue
        result.values[turn.slot] = reply
    result.stopped = "turn_limit"
    return result


class ScriptedUser:
    """Answers questions from a fixed list, in order."""

    def __init__(self, answers: Iterable[str]):
        self._answers = iter(answers)
        self.asked: list[str] = []

    def __call__(self, question: str) -> str:
        self.asked.append(question)
        return next(self._answers)


HAPPY_TURNS = [
    Turn("ask", "device", "Which device is affected?"),
    Turn("ask", "first_seen", "When did the problem start (YYYY-MM-DD)?"),
    Turn("ask", "impact", "Is the device blocked, slow or minor?"),
    Turn("done"),
]


def main() -> None:
    user = ScriptedUser(["Laptop LT-204", "2027-02-03", "blocked"])
    result = run_interview(ScriptedInterviewer(HAPPY_TURNS), user)
    for line in result.log:
        print(line)
    print(f"stopped={result.stopped} questions={result.questions} values={result.values}")


if __name__ == "__main__":
    main()
