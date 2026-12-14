"""Minimal IAM policy documents for three agent roles.

These are Python dicts for learning. Nothing here creates AWS resources. To use one: create the policy
(``aws iam create-policy`` or CDK ``aws_iam.ManagedPolicy``), attach it to the role your Lambda function
or AgentCore Runtime uses, and replace the placeholder account, Region and resource IDs.

The principle: **the blast radius of a compromised agent equals the permissions of its role.**
A prompt injection that tricks the model cannot make the role do more than this document allows.

Model access follows the Bedrock documentation:

* A model invoked directly needs its ``foundation-model`` ARN.
* A **global** cross-Region inference profile (an ID starting with ``global.``) needs three statements:
  the inference profile in your Region, the foundation model in your Region, and the global foundation
  model ARN, each limited by conditions. See
  https://docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html
* ``bedrock:InvokeModelWithResponseStream`` is needed for streaming calls (``ConverseStream``), which
  Strands uses by default; ``bedrock:InvokeModel`` covers ``Converse``.

Model IDs come from configuration (``tools.live``), not from this file.
"""

from __future__ import annotations

import json
from typing import Any

from tools.live import DEFAULT_MODEL_ID, DEFAULT_SMALL_MODEL_ID

REGION = "us-east-1"
ACCOUNT = "123456789012"  # placeholder: replace with your AWS account ID
KNOWLEDGE_BASE_ID = "KBEXAMPLE01"  # placeholder: the one knowledge base the agent may read
GUARDRAIL_ID = "exampleguardrail1"  # placeholder: the one guardrail the agent applies

INVOKE = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]


def model_access_statements(
    model_id: str, sid: str, region: str = REGION, account: str = ACCOUNT
) -> list[dict]:
    """IAM statements that let a role call one model, following the Bedrock documentation."""
    if not model_id.startswith("global."):
        return [
            {
                "Sid": sid,
                "Effect": "Allow",
                "Action": INVOKE,
                "Resource": [f"arn:aws:bedrock:{region}::foundation-model/{model_id}"],
            }
        ]
    model_name = model_id.removeprefix("global.")
    profile_arn = f"arn:aws:bedrock:{region}:{account}:inference-profile/{model_id}"
    return [
        {
            "Sid": f"{sid}Profile",
            "Effect": "Allow",
            "Action": INVOKE,
            "Resource": [profile_arn],
            "Condition": {"StringEquals": {"aws:RequestedRegion": region}},
        },
        {
            "Sid": f"{sid}RegionalModel",
            "Effect": "Allow",
            "Action": INVOKE,
            "Resource": [f"arn:aws:bedrock:{region}::foundation-model/{model_name}"],
            "Condition": {
                "StringEquals": {"aws:RequestedRegion": region, "bedrock:InferenceProfileArn": profile_arn}
            },
        },
        {
            "Sid": f"{sid}GlobalModel",
            "Effect": "Allow",
            "Action": INVOKE,
            "Resource": [f"arn:aws:bedrock:::foundation-model/{model_name}"],
            "Condition": {
                "StringEquals": {
                    "aws:RequestedRegion": "unspecified",
                    "bedrock:InferenceProfileArn": profile_arn,
                }
            },
        },
    ]


def _tenant_condition() -> dict:
    # dynamodb:LeadingKeys is multivalued, so use ForAllValues: every key the request touches must match.
    return {"ForAllValues:StringEquals": {"dynamodb:LeadingKeys": ["${aws:PrincipalTag/TenantId}"]}}


# --- Policy 1: a model-only agent (classification, no tools) -----------------------------------------
bedrock_invoke_only: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": [
        *model_access_statements(DEFAULT_SMALL_MODEL_ID, "SmallModel"),
        {
            "Sid": "AllowLogging",
            "Effect": "Allow",
            "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
            "Resource": f"arn:aws:logs:{REGION}:{ACCOUNT}:log-group:/meridian/classifier:*",
        },
    ],
}

# --- Policy 2: coordinator agent (read-only tools, no booking) ----------------------------------------
coordinator_role: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": [
        *model_access_statements(DEFAULT_MODEL_ID, "MainModel"),
        {
            "Sid": "ReadKnowledgeBase",
            "Effect": "Allow",
            "Action": ["bedrock:Retrieve"],
            "Resource": f"arn:aws:bedrock:{REGION}:{ACCOUNT}:knowledge-base/{KNOWLEDGE_BASE_ID}",
        },
        {
            "Sid": "ApplyGuardrail",
            "Effect": "Allow",
            "Action": ["bedrock:ApplyGuardrail"],
            "Resource": f"arn:aws:bedrock:{REGION}:{ACCOUNT}:guardrail/{GUARDRAIL_ID}",
        },
        {
            "Sid": "ReadOnlyWorkforceData",
            "Effect": "Allow",
            "Action": ["dynamodb:GetItem", "dynamodb:Query"],
            "Resource": f"arn:aws:dynamodb:{REGION}:{ACCOUNT}:table/MeridianRequests",
            "Condition": _tenant_condition(),
        },
        {
            "Sid": "WriteAuditLog",
            "Effect": "Allow",
            "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
            "Resource": f"arn:aws:logs:{REGION}:{ACCOUNT}:log-group:/meridian/agent-audit:*",
        },
    ],
}

# --- Policy 3: manager role (adds booking writes and approval notifications) --------------------------
manager_role: dict[str, Any] = {
    "Version": "2012-10-17",
    "Statement": coordinator_role["Statement"]
    + [
        {
            "Sid": "BookTravelWrite",
            "Effect": "Allow",
            "Action": ["dynamodb:PutItem", "dynamodb:UpdateItem"],
            "Resource": f"arn:aws:dynamodb:{REGION}:{ACCOUNT}:table/MeridianBookings",
            "Condition": _tenant_condition(),
        },
        {
            "Sid": "NotifyApprovals",
            "Effect": "Allow",
            "Action": ["sns:Publish"],
            "Resource": f"arn:aws:sns:{REGION}:{ACCOUNT}:MeridianApprovals",
        },
    ],
}


def _all_actions(policy: dict[str, Any]) -> list[str]:
    actions: list[str] = []
    for stmt in policy.get("Statement", []):
        if stmt.get("Effect") == "Allow":
            a = stmt.get("Action", [])
            actions += [a] if isinstance(a, str) else a
    return sorted(set(actions))


def _all_resources(policy: dict[str, Any]) -> list[str]:
    resources: list[str] = []
    for stmt in policy.get("Statement", []):
        r = stmt.get("Resource", [])
        resources += [r] if isinstance(r, str) else r
    return resources


def explain(policy: dict[str, Any], name: str = "") -> None:
    """Print the allowed actions in a policy and warn about risky ones."""
    actions = _all_actions(policy)
    label = f" [{name}]" if name else ""
    print(f"Policy{label}: {len(actions)} allowed actions")
    for action in actions:
        print(f"  {action}")
    if any("*" in a for a in actions):
        print("  WARNING: wildcard action. Tighten before production.")
    if any(a.startswith(("iam:", "sts:")) for a in actions):
        print("  WARNING: IAM or STS actions. Privilege escalation risk.")


def main() -> None:
    for name, policy in [
        ("bedrock_invoke_only", bedrock_invoke_only),
        ("coordinator_role", coordinator_role),
        ("manager_role", manager_role),
    ]:
        explain(policy, name)
        print()
    print("Model statements for the main model (global cross-Region profile):")
    print(json.dumps(model_access_statements(DEFAULT_MODEL_ID, "MainModel"), indent=2))


if __name__ == "__main__":
    main()
