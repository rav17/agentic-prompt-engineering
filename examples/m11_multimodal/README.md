# Multimodal request builder

Builds a Converse message with labelled images and documents, refuses requests the service would refuse, and estimates the visual tokens an image costs. Lesson: [multimodal prompting](../../docs/07-aws/bedrock/07-multimodal-prompting.md).

```bash
python -m examples.m11_multimodal.multimodal_request
python -m pytest examples/m11_multimodal -q
```

The first command prints the estimated visual tokens for five image sizes on both Claude resolution tiers. The tests reproduce the published examples in Anthropic's vision guide. Nothing calls AWS, and the estimates are approximate: the real figure is the `inputTokens` in the response.
