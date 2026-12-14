# Check the quoted evidence, or say "I don't know"
A returns-policy question answerer with no framework and no network. A scripted model stands in for the LLM so you can see what the application does around it:
1. Send the source text and the question, and ask for a JSON reply with a status, an answer and word-for-word quotes.
2. Parse the reply. If the model says `not_found`, pass the abstention on.
3. If the model says `answered`, check that every quote appears in the source (extra whitespace and line breaks are ignored) and that no quote is too short to prove anything.
4. If any check fails, return "I don't know" with the reason. Do not retry and do not guess.
A matching quote shows that the model copied real text. It does not prove that the answer follows from the quote, so keep human review or an evaluation set for high-stakes answers.
The policy text and replies are original teaching examples. Nothing here calls AWS.
## Run from the repository root
```bash
python -m examples.m01_grounding_check.grounding_check
python -m pytest examples/m01_grounding_check -q
```
The tests cover a supported answer, a quote that spans a line break, an invented quote, one bad quote among good ones, a missing quote, a too-short quote, a model abstention, malformed replies and the prompt contents.
See the lesson at [uncertainty-and-grounding.md](../../docs/01-foundations/uncertainty-and-grounding.md).
