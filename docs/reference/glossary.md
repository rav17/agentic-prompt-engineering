# Glossary

| Term | Meaning |
|---|---|
| **Agent** | An application in which a model can select tools, receive their results and continue toward a goal. |
| **Context window** | The model's input and output token capacity for a request or conversation. |
| **Prompt cache** | A service-side reuse mechanism for an eligible repeated prompt prefix; it is not conversation memory. |
| **Prompt prefix** | The ordered prompt content before a cache checkpoint, including applicable tool definitions, system instructions and messages. |
| **Token** | A model's unit of text or multimodal input/output accounting. Character-based offline counts are estimates, not model tokenization. |
| **AgentCore Memory** | AWS service capabilities for short-term session events and long-term extracted or managed records. |
| **Retrieval-augmented generation (RAG)** | Retrieving relevant source material at request time and providing it to a model for grounded generation. |
| **Tool result** | Data returned to an agent after an application or service executes a tool call. Treat it as untrusted input. |
| **HITL** | Human-in-the-loop review or approval at a selected point in an agent workflow. |
