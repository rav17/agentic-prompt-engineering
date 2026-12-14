import itertools

from examples.m02_flipped_slots.flipped_slots import (
    HAPPY_TURNS,
    ScriptedInterviewer,
    ScriptedUser,
    Turn,
    run_interview,
)


def test_happy_path_fills_every_slot_and_finishes():
    user = ScriptedUser(["Laptop LT-204", "2027-02-03", "blocked"])
    result = run_interview(ScriptedInterviewer(HAPPY_TURNS), user)
    assert result.stopped == "complete"
    assert result.questions == 3
    assert result.values == {"device": "Laptop LT-204", "first_seen": "2027-02-03", "impact": "blocked"}


def test_model_cannot_finish_while_a_slot_is_open():
    turns = [Turn("ask", "device", "Which device?"), Turn("done"), Turn("done")]
    interviewer = ScriptedInterviewer(turns)
    result = run_interview(interviewer, ScriptedUser(["LT-1"]), max_turns=3)
    assert result.stopped == "turn_limit"
    assert "error: cannot finish, still open: first_seen, impact" in interviewer.seen[2]


def test_asking_about_a_filled_slot_is_refused_and_not_counted():
    turns = [
        Turn("ask", "device", "Which device?"),
        Turn("ask", "device", "Which device again?"),
        *HAPPY_TURNS[1:],
    ]
    user = ScriptedUser(["LT-1", "2027-02-03", "slow"])
    interviewer = ScriptedInterviewer(turns)
    result = run_interview(interviewer, user)
    assert result.stopped == "complete"
    assert result.questions == 3
    assert "Which device again?" not in user.asked
    assert "error: 'device' is not an open slot" in interviewer.seen[2]


def test_invalid_answer_keeps_the_slot_open_so_it_can_be_asked_again():
    turns = [
        Turn("ask", "first_seen", "When did it start?"),
        Turn("ask", "first_seen", "Please use YYYY-MM-DD."),
    ]
    interviewer = ScriptedInterviewer(turns)
    result = run_interview(interviewer, ScriptedUser(["yesterday", "2027-02-03"]), max_turns=2)
    assert result.values == {"first_seen": "2027-02-03"}
    assert "answer for 'first_seen' was rejected: use the form YYYY-MM-DD" in interviewer.seen[1]


def test_i_dont_know_closes_the_slot_as_unknown_without_guessing():
    turns = [
        Turn("ask", "device", "Which device?"),
        Turn("ask", "first_seen", "When did it start?"),
        Turn("ask", "impact", "How bad is it?"),
        Turn("done"),
    ]
    result = run_interview(ScriptedInterviewer(turns), ScriptedUser(["LT-1", "I don't know", "slow"]))
    assert result.stopped == "complete"
    assert result.unknown == ["first_seen"]
    assert "first_seen" not in result.values


def test_question_cap_stops_a_model_that_keeps_asking():
    turns = itertools.cycle([Turn("ask", "device", "Which device?")])
    user = ScriptedUser(itertools.cycle(["   "]))  # empty answers never fill the slot
    result = run_interview(ScriptedInterviewer(turns), user, max_questions=3)
    assert result.stopped == "question_limit"
    assert result.questions == 3
