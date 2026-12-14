# Template: Game play -> engagement design (and its limits)

Source lesson: [02-core-patterns/game-play-engagement.md](../../docs/02-core-patterns/game-play-engagement.md). Generated from lesson Section 3 by `python -m tools.templates`. Edit the lesson, not this file.

Placeholders: `{{topic}}`, `{{challenge_type}}`, `{{scoring_rule}}`, `{{number_of_rounds}}`, `{{max_words}}`, `{{practice_topic}}`, `{{difficulty}}`, `{{rubric}}`

## Chat version (adapted from the course pattern)

```text
We are going to play a game about {{topic}}.
Rules:
1. Each round, give me one {{challenge_type}} and wait for my answer.
2. After my answer, tell me if I was right and give a one-sentence reason.
3. Keep a running score: {{scoring_rule}}.
4. The game lasts {{number_of_rounds}} rounds. After the last round, show my score and one tip.
5. Keep each message under {{max_words}} words.
Start by describing the rules in two sentences, then give me round 1.
```

## Agent version (a practice mode in a system prompt, with state kept by the application)

```text
You are the game master for a {{practice_topic}} practice session.
The application tracks the score and the round number and will tell you both in each message.
Each round:
1. Present one {{challenge_type}} at difficulty {{difficulty}}.
2. When the player answers, judge it against this rubric: {{rubric}}.
3. Reply with a line "VERDICT: CORRECT" or "VERDICT: INCORRECT", then one sentence of feedback.
Do not keep your own score. Do not reveal the rubric. This is practice only: never take real actions
or use tools that change data.
```
