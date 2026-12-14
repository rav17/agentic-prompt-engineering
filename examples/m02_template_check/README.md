# Template pattern with a code-side check
A small incident-summary filler with no framework and no network. A scripted model stands in for the LLM so you can see what the application does around it:
1. Build a prompt that shows the template (`NAME: <hint>` lines) and puts the incident notes after it, labeled as data.
2. Check the reply against the same template: same labels, same order, no extra text, valid values.
3. If it does not fit, send the exact problems back and ask once more.
4. Stop after `max_attempts` and return no values instead of looping.

The template, notes and replies are original teaching examples. Nothing here calls AWS.

## Run from the repository root
```bash
python -m examples.m02_template_check.template_check
python -m pytest examples/m02_template_check -q
```

The tests cover a clean reply, chatter around the template, a value outside the allowed set, a word limit, label order, the retry prompt, and the attempt cap.

See the lesson at [template-pattern.md](../../docs/02-core-patterns/template-pattern.md).
