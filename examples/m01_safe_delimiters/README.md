# Session-salted delimiters

A small function that wraps untrusted text (a retrieved page, a tool result, a user upload) in a tag whose name includes a random salt, for example `<document_3fa9c1d2>`.

Why: with a fixed tag such as `<document>`, text that contains `</document>` appears to end the block, and whatever follows looks like it sits outside the data. With a random salt, the text cannot predict the closing tag. If the text happens to contain the chosen tag, the function picks a new salt.

What it is not: a security boundary. The model can still be persuaded by the words inside the block. Keep permissions, confirmations and tool allowlists in application code.

Nothing here calls AWS or the network.

## Run from the repository root

```bash
python -m examples.m01_safe_delimiters.safe_delimiters
python -m pytest examples/m01_safe_delimiters -q
```

The tests cover a closing-tag injection, a wrong-salt guess, a salt that collides with the text, giving up after repeated collisions, per-call salts, label validation and prompt order (documents first, question last).

See the lesson at [delimiters-xml.md](../../docs/01-foundations/delimiters-xml.md).
