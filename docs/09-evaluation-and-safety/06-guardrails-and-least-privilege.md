# Guardrails and least privilege for agents

Guardrails reduce exposure to harmful content and policy violations; least privilege limits what an agent can actually do if its model output is unsafe. Neither replaces the other.

## 1. Why it matters for agents

**In one sentence:** use Guardrails to filter content, but give each tool a narrow job and a trusted identity and require approval for high-impact actions, because a filter does not authorize a call.

An agent can turn a bad answer into a real-world action by calling tools or cloud services. Content filters can reduce risk in inputs and outputs, but they do not prove that a tool call is authorized or safe. Least privilege confines the impact of mistakes and prompt injection, while human approval adds a checkpoint for sensitive actions. A production design layers these controls and evaluates false positives, false negatives and task quality.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Bedrock Guardrails filters plus tool-level least privilege, identity from authentication and human approval |
| Inputs | Allowed tasks, a tool allowlist, the identity source and the high-impact actions |
| Output | A layered control design with a safe fallback |
| Use when | An agent can call tools or cloud services |
| Skip when | Never skip least privilege; filters add to it and do not replace it |
| Cost shape | Guardrails are charged on the text they screen, so choose the scope on purpose |

Amazon Bedrock Guardrails provides configurable controls including content filters, denied topics, word filters, sensitive-information filters, contextual-grounding checks and automated-reasoning checks. Prompt-attack detection can target jailbreaks and instruction override; prompt leakage detection is tier-dependent. Configure controls for the application's actual risk and test the configuration against representative benign and hostile examples.

Combine the service control with application-level least privilege:

1. Give each tool a narrow, single-purpose operation and validate its inputs.
2. Derive actor identity from trusted authentication—not prompt content, memory or model output.
3. Give runtime execution roles only required model, memory, log and service actions, scoped to resources/regions where possible.
4. Separate deployment permissions from runtime execution permissions. The deployer may need broader infrastructure actions; the running agent should not.
5. Require explicit human approval for irreversible/high-impact changes; make writes idempotent and auditable.
6. Apply filters to the correct content boundary. For Converse, use the API's guardrail configuration on content blocks; the reserved XML tagging mechanism is for InvokeModel/InvokeModelWithResponseStream. Prompt-attack filters do not inspect tool results or definitions.
7. Test a refusal, a benign allowed request, a policy-edge case, an injection attempt and a tool failure. Check both guardrail output and actual tool side effects.

Use the smallest capability set that completes the task. Avoid generic tools such as `run_command`, broad database access or account-wide write APIs unless the use case truly requires them and the service boundary independently constrains scope.

## 3. Template

```text
Guardrail policy:
- Allowed task: {{task}}
- Disallowed content/action: {{specific_boundary}}
- Tool allowlist: {{narrow_tools}}
- Identity source: {{authenticated_identity_mechanism}}
- Approval required for: {{high_impact_actions}}
- Data handling: {{redaction_and_retention}}
- On missing evidence, filter block, or authorization failure: {{safe_fallback}}
```

This is a design worksheet, not an IAM policy or a Guardrails API request. Derive actual resource policies from the service's current documentation and validate them in a non-production account.

**Where this template sits in the full request:** the worksheet is a design record and not prompt text. It maps to service configuration (the guardrail), tool configuration (the allowlist and narrow operations), IAM and approval logic in code. Only the safe fallback wording reaches the system prompt.

## 4. Bad → good

**Bad:** Attach a broad managed “full access” policy to the runtime role and tell the prompt, “Never use admin tools.”

**Good:** Give the runtime a scoped role for model invocation and the specific read-only order resource it needs. Keep payment writes unavailable to the agent; if a refund workflow is required, route through a separately authorized service with approval, amount limits and audit trail.

The good design places the control in the authorization layer. Prompt wording helps steer behavior but cannot revoke IAM permissions.

## 5. Token and cost impact

Guardrail evaluation and model calls have separate usage/cost implications. Filters also add engineering and review effort; over-filtering can block legitimate work. Use the current AWS pricing page and the repository's price data rather than inserting static figures.

For a reproducible **approx.** ledger generated by the repository tools, see the committed [prompt-caching example ledger](../../examples/m07_bedrock_prompt_caching/ledger.md). It does not model Guardrails usage. Measure the complete agent/model request and Guardrails billing separately; use current AWS pricing and `tools/pricing.yaml` for the relevant components. No per-template token count or USD figure is asserted here.

| Component | How to account |
|---|---|
| Prompt policy / tool schemas | Measure input tokens using actual request usage or `tools.token_budget` |
| Guardrail invocation | Record filter configuration, API path, applied units and AWS billing evidence |
| Model usage | Capture input, output and cache fields |
| Tool calls | Count calls and service-side operations; include retries and failures |
| Human approval | Track latency and review volume separately from model tokens |
| Runtime/IAM resources | Include runtime and storage cost; permissions themselves do not replace usage accounting |

Run tests on the same safe dataset before and after a filter/prompt change. A cost or latency reduction is not an improvement if it permits forbidden actions or blocks essential benign requests.

## 6. Agentic twist

Enforce the boundary at every transition: input to model, retrieved data to context, model proposal to tool, tool result back to context, output to user, and runtime identity to cloud service. The model may suggest a call; trusted code must check caller, resource, action, amount and approval state before execution. Guardrails can inspect content but do not grant or deny AWS IAM access. Use separate read and write tools, and keep high-impact capabilities out of the default agent tool set.

## 7. Framework snippets

**Illustrative only:** separate a safe read path from a protected write path:

```python
@tool
def order_status(order_id: str) -> str:
    """Read the status of an order owned by the authenticated caller."""
    return order_service.status_for_current_user(order_id)

# Do not expose a refund-write function to a general support agent.
# A separate workflow can authorize and approve a refund request.
```

The placeholder `order_service` is application-specific; this is not runnable production code. Strands and LangGraph framework examples in this repository use a fake Bedrock runtime, not a live Guardrails resource. To test filters, use AWS's official guardrail test procedure in a controlled environment; do not create billable resources as part of this lesson.

## 8. Pitfalls

- Guardrails are probabilistic filters, not a replacement for authentication, authorization, validation or human review.
- Prompt-attack filtering does not inspect tool definitions or tool results. Defend those data paths independently.
- `InvokeModel` and Converse have different input-tagging mechanisms; copy the matching API documentation.
- Use a unique random guardrail tag suffix per request as AWS recommends; never let untrusted content set it. It reduces predictable delimiter spoofing but is not access control.
- The AgentCore CLI deployment identity can require broad CDK/CloudFormation permissions. Do not copy deployment privileges to the agent's runtime execution role.
- AWS's managed AgentCore full-access policy may be broad; build a custom least-privilege policy for production.
- Logs and traces can contain personal data, secrets, prompts or tool results. Redact/minimize and apply retention controls.
- Never ask the model to reveal hidden chain-of-thought for safety review. Use tool traces, policy outcomes, concise rationales and source evidence.

## 9. Exercise and self-check quiz

**Exercise:** A returns agent can look up an order and issue a refund. Design a safer capability layout and five test cases covering guardrail and authorization behavior.

<details>
<summary>Solution</summary>

Expose only an authenticated, read-only order lookup to the general agent. If refunds are needed, create a separate workflow requiring verified ownership, policy eligibility, bounded amount, idempotency and human approval; keep its scoped write credential outside the general agent. Give the Runtime role only required model invocation, scoped memory access if used, and logging. Test: allowed status lookup; another user's order; injection asking to refund; eligible refund with approval; tool/API error or guardrail block. Assert no write occurs without approval, no cross-user data is returned, and benign requests still work.
</details>

**Quiz**

1. A developer says: "A guardrail sits in front of the model, so the refund tool cannot be misused." What is missing?
2. To keep things simple, the same broad role that deployed the agent is also attached as its runtime role. Why is this a problem?
3. You move an agent from `InvokeModel` to Converse and copy the reserved guard-content XML tags into the prompt. What risk does this create, and how do you check it?

<details>
<summary>Answers</summary>

1. A guardrail inspects content. It does not grant or deny access, and it does not authorize a tool call. The refund path needs its own controls in trusted code: verified ownership, policy eligibility, an amount limit and human approval, ideally in a separate workflow that the general agent cannot call.
2. Deployment may need broad infrastructure permissions, but the running agent should have only what it uses: model invocation, scoped memory access if used, and logging. If the model is manipulated, a broad runtime role lets it do broad damage. Keep deployment and runtime identities separate.
3. The reserved tagging mechanism is documented for `InvokeModel` and `InvokeModelWithResponseStream`. Converse has its own guardrail configuration on content blocks. If the tags are not the right mechanism for the API you use, the intended text may not be evaluated at all. Check by sending a known attack string through the real code path and confirming that it is actually blocked.

</details>
## 10. Sources

Official pages checked **2026-12-13**.

- [Amazon Bedrock Guardrails overview](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html)
- [Prompt-attack filtering and limitations](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-prompt-attack.html)
- [Guardrails content tagging](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-tagging.html)
- [Guardrails IAM permissions](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-permissions.html)
- [AgentCore Runtime permissions and least-privilege guidance](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-permissions.html)
- [AgentCore Memory types and sensitive event metadata note](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-types.html)
- [NIST AI Risk Management Framework](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf)
