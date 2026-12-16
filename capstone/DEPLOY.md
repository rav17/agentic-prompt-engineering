# Deploy the capstone to AWS

This guide runs the capstone on **AgentCore Runtime**, with tools through **AgentCore Gateway** and state in **AgentCore Memory**, for both Strands and LangGraph. Read the [README](./README.md) first.

> **Cost and risk.** These steps create billable resources: a Runtime for each framework, a Gateway, a Lambda function, a Memory resource, a Cognito user pool and model calls. Use a sandbox account with an AWS Budgets alert. The offline tests prove the request shapes and controls. Treat any command that differs from your CLI's `--help` output as a prompt to check the [AgentCore CLI reference](https://github.com/aws/agentcore-cli/blob/main/docs/commands.md), and record what you find.
>
> **What has been run live (2026-12-17, us-east-1, AgentCore CLI 1.7.0).** Cognito, the Lambda tool, the Gateway with a `CUSTOM_JWT` authorizer and the Lambda target were deployed, and the capstone's `GatewayToolClient` called the Gateway with a Cognito access token. See [Findings from the live run](#findings-from-the-live-run). AgentCore Memory could not be created in that account (see below), so the Runtimes were not deployed and steps 3, 5 and 6 are still unverified.

## What you will create

| Resource | Made with | Used for |
|---|---|---|
| Cognito user pool, app client, three groups | Console or CLI | JWTs for the Runtime and the Gateway. Groups `viewer`, `coordinator`, `manager` become the caller's role. |
| Secrets Manager secret | AWS CLI | The key that signs booking approvals. |
| Lambda function | AWS CLI | The workforce tools behind the Gateway. |
| AgentCore Memory | `agentcore add memory` | Requester facts, pending approvals and LangGraph checkpoints. |
| AgentCore Gateway and a Lambda target | `agentcore add gateway`, `agentcore add gateway-target` | The MCP endpoint the agents call. |
| AgentCore Policy engine (optional but recommended) | `agentcore add policy-engine`, `agentcore add policy` | Who may call which tool. |
| Two AgentCore Runtimes | `agentcore add agent --type byo` | `CapstoneStrands` and `CapstoneLangGraph`. |

## 0. Before you start

* Node.js 20 or later and the CLI: `npm install -g @aws/agentcore`. The CLI also needs `uv` for Python agents.
* AWS credentials for a sandbox account and a Region where AgentCore is available. Check the [Region list](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html).
* Access to the Bedrock model you will use, and its ID from your own configuration. Do not copy a model ID from an example.
* This repository, with its environment active, to build the bundles.

## 1. Identity: Cognito groups and a JWT

The Runtime needs a `CUSTOM_JWT` authorizer so it validates the caller's token and forwards it. Follow AWS's [inbound auth walkthrough](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-oauth.html) to create a user pool and an app client, then:

1. Create the groups `viewer`, `coordinator` and `manager`.
2. Create three users: a requester in `coordinator`, a second person in `coordinator` (the approver), and one in `manager`.
3. Sign in as each and decode the access token. Confirm it has a `sub` claim and a `cognito:groups` claim. The capstone reads those two claims (`capstone/aws/identity.py`). If your token carries the role elsewhere, set it in a `role` claim or change `role_from_claims`.
4. Note the OIDC discovery URL (`https://cognito-idp.<region>.amazonaws.com/<pool-id>/.well-known/openid-configuration`) and the app client ID.

A caller with no recognised group is a `viewer`. That is intentional.

## 2. The Lambda tool

Build the folder, install the one dependency for Lambda's platform, and zip it:

```bash
python -m capstone.aws.bundle lambda build/lambda
pip install --target build/lambda --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 -r build/lambda/requirements.txt
cd build/lambda && zip -r ../lambda.zip . && cd ../..
```

Create a secret for the approval signing key. Generate a long random value and do not paste it into a file you will commit:

```bash
aws secretsmanager create-secret --name capstone/approval-signing-key --secret-string "$(openssl rand -hex 32)"
```

Create the function with a basic execution role, then give that role `secretsmanager:GetSecretValue` on the secret only:

```bash
aws lambda create-function \
  --function-name capstone-workforce-tools \
  --runtime python3.12 --handler handler.lambda_handler \
  --role <lambda-execution-role-arn> --timeout 15 \
  --zip-file fileb://build/lambda.zip \
  --environment "Variables={APPROVAL_SIGNING_KEY_SECRET_ID=capstone/approval-signing-key}"
```

The Lambda holds the same key as the agents. That is what lets it check a token the agent signed. The model never sees the key and has no tool that signs.

Regenerate `capstone/aws/tools.json` after you change a tool or description (`python -m capstone.aws.tool_schemas --write`); a test fails if it is out of date.

## 3. Memory

Create the project and the Memory resource:

```bash
agentcore create --name CapstoneProject --no-agent
cd CapstoneProject
agentcore add memory --name WorkforceMemory --expiry 30
```

The capstone writes its own events with long-term extraction skipped, so it needs no strategies. If your CLI version insists on one, choose a cheap one and expect it to process only conversation events. Memory resources expose their ID to code as `MEMORY_<NAME>_ID`, here `MEMORY_WORKFORCEMEMORY_ID`.

## 4. Gateway, policy and the tool target

```bash
agentcore add gateway --name workforce-gateway --no-semantic-search \
  --authorizer-type CUSTOM_JWT \
  --discovery-url <oidc-discovery-url> \
  --allowed-clients <app-client-id>

agentcore add gateway-target --name workforce --type lambda-function-arn \
  --lambda-arn <function-arn> \
  --tool-schema-file ../capstone/aws/tools.json \
  --gateway workforce-gateway
```

* **The target name matters.** The Gateway names each tool `<target>___<tool>`, so the target must be called `workforce` for the client's `workforce___search_flights` to resolve. Change `DEFAULT_TARGET` in `capstone/aws/gateway_client.py` if you use another name.
* Semantic tool search is off because the agent has seven fixed tools. Turn it on when your catalog is large; see the [Gateway lesson](../docs/07-aws/agentcore-gateway-harness/01-gateway-and-harness.md).
* Lambda targets use the Gateway's IAM role. If a call fails with an authorization error, check that the role may invoke the function.

**Policy.** Add a policy engine and attach it in `LOG_ONLY` mode first, so you see what it would deny. Write these rules in plain English or Cedar. They are illustrative wording for the lesson; the service validates what it generates, so read each rule it produces:

```text
Allow search_flights, search_hotels, check_availability, get_request_status and search_policy for any signed-in principal.
Allow escalate_exception for principals in the group coordinator or manager.
Allow book_travel for principals in the group coordinator or manager.
Forbid book_travel when the call has no approval_token.
```

```bash
agentcore add policy-engine --name WorkforcePolicies
agentcore add policy --engine WorkforcePolicies   # form-based, or paste raw Cedar
```

The last rule is a belt on top of the Lambda's braces: the Lambda also refuses a booking without a valid token, so a mistake in a policy cannot book travel on its own. After a few runs, switch the gateway to `ENFORCE`. See [AgentCore Policy](../docs/07-aws/agentcore-policy/01-policy-and-prompt-rules.md) for what belongs in a policy and what belongs in the prompt. Check the flag names with `agentcore add policy-engine --help` and `agentcore add policy --help`, because these are newer commands.

## 5. The two Runtimes

Build the agent folders, then add each as a bring-your-own-code agent. Both use the JWT authorizer and forward the `Authorization` header:

```bash
python -m capstone.aws.bundle strands   build/strands
python -m capstone.aws.bundle langgraph build/langgraph
cd CapstoneProject

agentcore add agent --name CapstoneStrands --type byo \
  --code-location ../build/strands --entrypoint main.py --language Python \
  --authorizer-type CUSTOM_JWT --discovery-url <oidc-discovery-url> \
  --allowed-audience <app-client-id> --allowed-clients <app-client-id> \
  --request-header-allowlist Authorization

agentcore add agent --name CapstoneLangGraph --type byo \
  --code-location ../build/langgraph --entrypoint main.py --language Python \
  --authorizer-type CUSTOM_JWT --discovery-url <oidc-discovery-url> \
  --allowed-audience <app-client-id> --allowed-clients <app-client-id> \
  --request-header-allowlist Authorization
```

Each bundle's `pyproject.toml` lists its dependencies, pinned to the versions this repository tests. The Strands bundle does not install LangGraph and the other way round.

### Environment

Set the agent's environment in `agentcore/agentcore.json`, in each agent's `envVars` list. Keep secrets out of it:

| Variable | Value | Why |
|---|---|---|
| `PEL_LIVE` | `1` | Sends model calls to Bedrock. Without it the service refuses to start, so it never answers with the offline fake. |
| `PEL_MODEL_ID` | Your model ID | Read from configuration, never from code. |
| `PEL_LIVE_CAP_USD`, `PEL_LIVE_MAX_CALLS` | Small numbers | A per-process spending and call ceiling. See [how to use the library](../docs/00-start-here/how-to-use.md#live-aws-mode). |
| `APPROVAL_SIGNING_KEY_SECRET_ID` | `capstone/approval-signing-key` | The agent reads the key from Secrets Manager at start. |
| `CAPSTONE_GATEWAY_URL` | The gateway URL from `agentcore status` | Only if the injected `AGENTCORE_GATEWAY_WORKFORCE_GATEWAY_URL` is absent. |
| `CAPSTONE_MEMORY_ID` | The memory ID from `agentcore status` | Only if the injected `MEMORY_WORKFORCEMEMORY_ID` is absent. |

Do **not** set `CAPSTONE_DEV_IDENTITY` or `CAPSTONE_ALLOW_SELF_APPROVAL` in a deployment. The first accepts a call with no token. The second lets a requester approve their own booking.

### Permissions to review before `agentcore deploy`

Read the execution role the CLI creates and trim it to what the agents use:

* `bedrock:InvokeModel` for your model (a cross-Region profile needs the extra statements; see the [Runtime lesson](../docs/11-production/03-agentcore-runtime.md)).
* `bedrock-agentcore:CreateEvent` and `ListEvents` on the memory resource. The LangGraph saver also reads single events and, in `snapshot` format, lists sessions. Scope them with the condition keys in the [best-practices lesson](../docs/11-production/06-aws-best-practices.md).
* `secretsmanager:GetSecretValue` on the one secret.
* Log and trace delivery.

The agents call the Gateway with the caller's JWT, so they need no IAM permission to reach it.

```bash
agentcore deploy
agentcore status
```

## 6. Try it

Get an access token for each user, then call the Strands agent. The first call comes from the requester:

```bash
agentcore invoke --runtime CapstoneStrands --bearer-token "<requester-token>" \
  --payload '{"action":"submit","message":"Send 1 welder from Pune to Houston, 2026-09-14 to 2026-09-18."}'
```

The reply has a `request_id`, `phase: awaiting_approval`, the trip cost and the role that must approve it. Nothing is booked. The second call comes from a different person:

```bash
agentcore invoke --runtime CapstoneStrands --bearer-token "<approver-token>" \
  --payload '{"action":"approve","request_id":"<request_id>","approved":true}'
```

Expect `phase: travel_booked`. Repeat both calls against `CapstoneLangGraph` and compare the replies. Then check the failure paths:

| Try | Expect |
|---|---|
| Approve with the requester's own token | `self_approval` |
| Approve a 2-welder trip (over the threshold) as a coordinator | `forbidden`, and the request stays open |
| Approve it as the manager | `travel_booked` |
| Call with a `viewer` token | A status question works. A mobilization request stops at the first tool with `escalated`, nothing reaches the Gateway, and approve returns `forbidden` |
| Call with no token | `unauthenticated` |
| Send a message of 3,000 characters | `bad_request` |

### Run locally against the deployed Gateway and Memory

`agentcore dev` injects the Gateway URL from your last deployment. To run a bundle on your machine without a token:

```bash
cd build/strands
CAPSTONE_DEV_IDENTITY=1 CAPSTONE_ALLOW_SELF_APPROVAL=1 PEL_LIVE=1 PEL_MODEL_ID=<model-id> \
  CAPSTONE_GATEWAY_URL=<gateway-url> CAPSTONE_MEMORY_ID=<memory-id> APPROVAL_SIGNING_KEY=<key> \
  python main.py
```

Then `POST http://localhost:8080/invocations` with the same JSON payloads. The Gateway must allow unauthenticated callers in this mode (create a dev gateway with `--authorizer-type NONE`), and your local AWS credentials need the Memory and Bedrock permissions above. Never use `CAPSTONE_DEV_IDENTITY` outside your machine.

## 6b. Optional hardening: Memory through the Gateway

The capstone calls AgentCore Memory directly from the Runtime and sets `actorId` from the validated token in code (`capstone/aws/memory_store.py`). If isolation between users must not depend on that code, put Memory behind a Gateway with the `agentcore-memory` connector, require `actorId` to match the token's `sub` in Cedar, and attach a resource policy to the memory that refuses requests not forwarded by the Gateway. The store would then send its Memory requests to the Gateway with the user's token instead of signing them with the Runtime role. The LangGraph checkpointer does not document a Gateway mode, so keep its checkpoints on a separate memory that only the service role can reach. Steps, policies and pitfalls: [Memory in practice](../docs/07-aws/agentcore-memory/04-memory-in-the-prompt-and-through-gateway.md#5-setting-up-the-gateway-path-safely). Not implemented or tested in this repository.

## 7. Observe, evaluate and improve

* **Traces and logs.** The bundles include the OpenTelemetry distribution, so Runtime sends traces to AgentCore Observability. The service logs one JSON line per stage and per request. Query them by `request_id` in CloudWatch Logs. See [observability](../docs/11-production/04-observability.md).
* **Evaluate.** Add an online evaluation with a goal-success evaluator and a trajectory check (`check_availability`, `search_flights`, `search_hotels`, in that order). See [AgentCore Evaluations](../docs/07-aws/agentcore-evaluations/01-evaluations.md).
* **Improve.** Move the stage prompts into a configuration bundle and run a recommendation and an A/B test, as in the [optimization loop](../docs/07-aws/agentcore-optimization/01-optimization-loop.md). Change one prompt at a time.

## 8. Clean up

Remove what you created, in this order, and confirm in the console that nothing is left running:

```bash
agentcore remove agent --name CapstoneStrands
agentcore remove agent --name CapstoneLangGraph
agentcore deploy
aws lambda delete-function --function-name capstone-workforce-tools
aws secretsmanager delete-secret --secret-id capstone/approval-signing-key
```

Then remove the gateway, target, policy engine and memory with `agentcore remove`, redeploy, and delete the Cognito pool. Memory events expire after the retention you set (30 days above).

## Findings from the live run

Each item changed the code or this guide.

| Found | Effect |
|---|---|
| The CLI installed by `npm install -g @aws/agentcore` was version 1.7.0. Its commands differ from the GitHub reference this guide was first written from: `create --template <name>` (no `--framework`), `add runtime` (not `add agent --type byo`), `add memory --event-expiry-duration`, and `add gateway-target --target-configuration <json>`. | Run `agentcore <command> --help` and follow it. The commands that worked are below. |
| `agentcore deploy` failed with `Cannot find module '@aws-cdk/cloud-assembly-schema'`. Installing that package inside the global CLI folder broke another dependency. | Install the CLI locally next to the project instead: `npm install @aws/agentcore "@aws-cdk/cloud-assembly-schema@>=54.12.0"` and run `node_modules/.bin/agentcore`. |
| A Cognito **access** token has `sub`, `cognito:groups` and `client_id`, and no `aud`. | Authorizers must set `allowedClients`, not `allowedAudience`. |
| The Gateway refused MCP protocol version `2025-11-25` with HTTP 400 and listed `2025-03-26` as the only supported version. | `HttpMcpTransport` now starts at `2025-03-26` and switches once to a version the Gateway names. A test covers it. |
| The Gateway's `tools/call` answer wraps the Lambda's JSON as text in `result.content[0].text`, with `isError: false`, as `parse_response` expected. Tool names are `workforce___<tool>`. A call with no token gets HTTP 401. | Confirmed; no change. |
| The Gateway passes unknown arguments through to the Lambda rather than rejecting them against the schema. | The Lambda's own validation is what refused them. Keep it. |
| `CreateMemory` returned `AccessDeniedException ... Unable to perform operation. Contact customer support for assistance` for the account's root user, through CloudFormation and as a direct call, in us-east-1 and us-west-2, and the same for a non-root IAM user with an explicit `bedrock-agentcore:CreateMemory` allow. Read calls worked and the Gateway deployed. The account was not in an AWS Organization. | The block is on the service side for that account, not an IAM policy. Open an AWS Support case to enable AgentCore Memory before step 3. |

**Commands that worked with CLI 1.7.0**

```bash
agentcore create --name CapstoneDeploy --template empty --skip-git
agentcore add gateway --name workforce-gateway --authorizer-type CUSTOM_JWT \
  --authorizer-configuration file://authorizer.json      # {"customJwtAuthorizer": {"discoveryUrl": "...", "allowedClients": ["..."]}}
agentcore add gateway-target --gateway workforce-gateway --target-configuration file://target.json
#   {"name": "workforce", "targetType": "lambdaFunctionArn",
#    "lambdaFunctionArn": {"lambdaArn": "<function-arn>", "toolSchemaFile": "schemas/tools.json"}}
agentcore add memory --name WorkforceMemory --event-expiry-duration 7
agentcore deploy --region us-east-1
```

Runtime names may contain only letters, digits and underscores. On Windows, zip the Lambda folder with Python's `shutil.make_archive`, not PowerShell 5's `Compress-Archive`, which can write backslashes into the archive paths.

## Known gaps to check on your first run

These were not verified against a live account:

* The error a denied call returns from AgentCore Policy. The client maps HTTP 403 to `not_allowed`, as the Gateway documents for authorization errors.
* Whether the CLI injects the environment variable names used in `settings_from_env`. The `CAPSTONE_*` variables override them.
* Whether `cognito:groups` is present in the token type you send. Decode one and look.
