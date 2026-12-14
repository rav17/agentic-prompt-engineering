# Flipped interaction with application-side limits
A small IT-intake interview with no framework and no network. A scripted model plays the interviewer and a scripted user answers, so you can see what the application enforces around the model:
1. The model returns one turn: ask about one slot, or say it is done.
2. The application refuses questions about slots that are already filled or unknown, and refuses "done" while required slots are open. The refusal goes back to the model as an `error:` note.
3. Each answer is validated. A bad answer leaves the slot open so it can be asked again.
4. "I don't know" closes the slot as unknown. Nothing is guessed.
5. A question cap and a turn cap stop an interview that never ends.

The slots, questions and answers are original teaching examples. Nothing here calls AWS.

## Run from the repository root
```bash
python -m examples.m02_flipped_slots.flipped_slots
python -m pytest examples/m02_flipped_slots -q
```

The tests cover the happy path, finishing too early, re-asking a filled slot, a rejected answer, an unknown answer, and the question cap.

See the lesson at [flipped-interaction.md](../../docs/02-core-patterns/flipped-interaction.md).
