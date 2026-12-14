"""Minimal IAM policy documents for three agent roles.

These are Python dicts for learning. Nothing here creates AWS resources. In production:
1. Use ``aws iam create-policy`` or CDK ``aws_iam.ManagedPolicy`` to create the policy.
2. Create a role, attach the policy, and configure your Lambda / AgentCore Runtime to assume it.
3. Never give an agent ``iam:*``, ``sts:AssumeRole``, or write access to resources it does not need.

The principle: **the blast radius of a compromised agent equals the permissions of its role.**
Narrow the role before the agent goes to production, not after a security incident.
"""

from __future__ import annotations

import json
from typing import Any

REGION = "us-east-1"
ACCOUNT = "123456789012"  # placeholder — replace with your AWS account ID


def _model_arn(model_id: str) -> str:
    return f"arn:aws:bedrock:{REGION}::foundation-model/{model_id}"


# --- Policy 1: read-only viewer agent ----------------------------------------------------------------
bedrock_invoke_only: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "AllowSpecificBedrockModels",
            "Effect": "Allow",
            "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            "Resource": [
                _model_arn("anthropic.claude-3-5-sonnet-20241022-v2:0"),
                _model_arn("amazon.nova-lite-v1:0"),
            ],
        },
        {
            "Sid": "AllowLogging",
            "Effect": "Allow",
            "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
            "Resource": f"arn:aws:logs:{REGION}:{ACCOUNT}:log-group:/aws/bedrock-agent/*",
        },
    ],
}

# --- Policy 2: coordinator agent (read-only tools, no booking) ----------------------------------------
coordinator_role: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "BedrockConverse",
            "Effect": "Allow",
            "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            "Resource": [_model_arn("anthropic.claude-3-5-sonnet-20241022-v2:0")],
        },
        {
            "Sid": "ReadKnowledgeBase",
            "Effect": "Allow",
            "Action": ["bedrock:Retrieve"],
            "Resource": f"arn:aws:bedrock:{REGION}:{ACCOUNT}:knowledge-base/*",
        },
        {
            "Sid": "ApplyGuardrails",
            "Effect": "Allow",
            "Action": ["bedrock:ApplyGuardrail"],
            "Resource": f"arn:aws:bedrock:{REGION}:{ACCOUNT}:guardrail/*",
        },
        {
            "Sid": "ReadOnlyWorkforceData",
            "Effect": "Allow",
            "Action": [
                "dynamodb:GetItem",
                "dynamodb:Query",
            ],
            "Resource": f"arn:aws:dynamodb:{REGION}:{ACCOUNT}:table/MeridianRequests",
            # Condition: coordinator can only query their own tenant
            "Condition": {"StringEquals": {"dynamodb:LeadingKeys": ["${aws:PrincipalTag/TenantId}"]}},
        },
        {
            "Sid": "WriteAuditLog",
            "Effect": "Allow",
            "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
            "Resource": f"arn:aws:logs:{REGION}:{ACCOUNT}:log-group:/meridian/agent-audit:*",
        },
    ],
}

# --- Policy 3: manager role (adds booking write, broader model access) --------------------------------
manager_role: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": coordinator_role["Statement"]
    + [
        {
            "Sid": "BookTravelWrite",
            "Effect": "Allow",
            "Action": ["dynamodb:PutItem", "dynamodb:UpdateItem"],
            "Resource": f"arn:aws:dynamodb:{REGION}:{ACCOUNT}:table/MeridianBookings",
            # Managers can write, but only within their own tenant
            "Condition": {"StringEquals": {"dynamodb:LeadingKeys": ["${aws:PrincipalTag/TenantId}"]}},
        },
        {
            "Sid": "ApproveSpend",
            "Effect": "Allow",
            "Action": ["sns:Publish"],
            "Resource": f"arn:aws:sns:{REGION}:{ACCOUNT}:MeridianApprovals",
        },
    ],
}


def _all_actions(policy: dict[str, Any]) -> list[str]:
    actions = []
    for stmt in policy.get("Statement", []):
        if stmt.get("Effect") == "Allow":
            a = stmt.get("Action", [])
            actions += [a] if isinstance(a, str) else a
    return sorted(set(actions))


def explain(policy: dict[str, Any], name: str = "") -> None:
    """Print the allowed actions in a policy."""
    actions = _all_actions(policy)
    label = f" [{name}]" if name else ""
    print(f"Policy{label} — {len(actions)} allowed actions:")
    for action in actions:
        print(f"  {action}")
    has_star = any("*" in a for a in actions)
    has_iam = any(a.startswith("iam:") or a.startswith("sts:") for a in actions)
    if has_star:
        print("  ⚠ WARNING: wildcard action — tighten before production")
    if has_iam:
        print("  ⚠ WARNING: IAM/STS actions — privilege escalation risk")


def main() -> None:
    for name, policy in [
        ("bedrock_invoke_only", bedrock_invoke_only),
        ("coordinator_role", coordinator_role),
        ("manager_role", manager_role),
    ]:
        explain(policy, name)
        print()
    print("Reminder: these dicts are educational. Deploy via CDK or the AWS console.")
    print(json.dumps(bedrock_invoke_only, indent=2)[:300] + "  ...")


if __name__ == "__main__":
    main()
