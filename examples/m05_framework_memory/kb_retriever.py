"""Retrieve from an Amazon Bedrock Knowledge Base (RAG) with an injectable client.

``bedrock-agent-runtime`` ``Retrieve`` returns ranked chunks with scores. The retriever below converts them
to the ``{"id", "text", "score"}`` shape that :func:`select_chunks` expects. The client is injected so the
tests can use botocore's ``Stubber`` (which checks the request against the real service model) instead of AWS.

A Knowledge Base is optional infrastructure: use it when the answer lives in documents too large or too
changeable for the system prompt. For a handful of stable rules, put them in the prompt instead.
"""

from __future__ import annotations

from typing import Any


class KnowledgeBaseRetriever:
    def __init__(self, knowledge_base_id: str, client: Any, number_of_results: int = 5):
        self.knowledge_base_id = knowledge_base_id
        self.client = client
        self.number_of_results = number_of_results

    def retrieve(self, query: str) -> list[dict[str, Any]]:
        response = self.client.retrieve(
            knowledgeBaseId=self.knowledge_base_id,
            retrievalQuery={"text": query},
            retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": self.number_of_results}},
        )
        chunks = []
        for index, hit in enumerate(response.get("retrievalResults", [])):
            location = hit.get("location", {}).get("s3Location", {}).get("uri", f"chunk-{index}")
            chunks.append({"id": location, "text": hit["content"]["text"], "score": hit.get("score", 0.0)})
        return chunks


def live_client():
    """A real ``bedrock-agent-runtime`` client. Refuses to build one unless ``PEL_LIVE=1``."""
    from tools.live import is_live, region

    if not is_live():
        raise RuntimeError("live AWS calls need PEL_LIVE=1")
    import boto3

    return boto3.client("bedrock-agent-runtime", region_name=region())
