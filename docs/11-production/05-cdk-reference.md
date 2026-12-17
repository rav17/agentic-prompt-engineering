# Infrastructure as code with AWS CDK

## 1. Why it matters for agents

**In one sentence:** define one stack per agent in CDK, grant least privilege, pass the model ID in as configuration, and review the cdk diff in the pull request.

An agent's infrastructure (function, role, table, alarms) changes as often as its prompt. Clicking it together in the console makes the permissions impossible to review and the environments impossible to reproduce. With AWS CDK in Python you review the IAM policy in a pull request, deploy the same stack to test and production, and delete it cleanly.

## 2. The technique

**At a glance:**

| Aspect | In this lesson |
|---|---|
| Mechanism | Infrastructure as code with one stack per agent, grant methods and explicit log groups |
| Inputs | Resources with the requirement each one meets, a model ID context key and limits |
| Output | A reviewable, reproducible stack with alarms and retention |
| Use when | Infrastructure changes as often as the prompt does |
| Skip when | A throwaway experiment you will delete |
| Cost shape | Retention, concurrency and alarms are set in the stack, so cost controls are reviewed too |

1. **One stack per agent**, with only the resources its requirements need (see [the architecture lesson](./01-architecture.md)).
2. **Least-privilege grants.** Use construct grant methods such as `table.grant_read_write_data(fn)` for your own resources, and explicit statements for model access (`examples/m06_security/iam_policy.py` builds the statements a global cross-Region profile needs).
3. **Configuration in, not hard-coded.** Pass the model ID in through CDK context or an environment variable.
4. **Explicit log groups.** Create a `logs.LogGroup` with a retention period and pass it as `log_group`. The older `log_retention` property is deprecated.
5. **Limits in the infrastructure.** Function timeout, reserved concurrency and alarms belong in the stack, not in a runbook.
6. **Review before deploy.** `cdk synth` renders the CloudFormation template; `cdk diff` shows what will change. Deploy only after reading the IAM changes.

This repository does not install `aws-cdk-lib`, and the stack below has **not** been synthesized. Treat it as illustrative and run `cdk synth` in your own project before using it.

## 3. Template

```text
Stack: {{stack_name}}; account/Region: {{account}} / {{region}}
Resources and the requirement each meets: {{resource: requirement}}
Model ID input: cdk context key {{key}}
Execution role statements: {{model access}}, {{table grants}}, {{log delivery}}
Limits: timeout {{seconds}}, reserved concurrency {{n}}, alarms {{list}}
Data retention: table removal policy {{RETAIN_or_DESTROY}}, log retention {{days}}
Review gate: cdk diff output attached to the pull request
```

**Where this template sits in the full request:** the record is an infrastructure specification and not prompt text. Its role statements decide which models the agent may call, and the model ID is passed in through context or an environment variable, so a prompt change and an infrastructure change can be reviewed separately.

## 4. Bad → good

**Bad:** `iam.PolicyStatement(actions=["bedrock:*"], resources=["*"])`, `log_retention=...`, and a model ID typed into the stack.

**Good:** named resources, narrow actions, configuration from context:

```python
# infrastructure/coordinator_stack.py, illustrative, not synthesized in this repository
from aws_cdk import Duration, RemovalPolicy, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from constructs import Construct

from examples.m06_security.iam_policy import model_access_statements


class CoordinatorStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        model_id = self.node.try_get_context("model_id")  # cdk deploy -c model_id=...

        approvals = dynamodb.Table(
            self,
            "PendingApprovals",
            partition_key=dynamodb.Attribute(name="request_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,
        )
        log_group = logs.LogGroup(self, "CoordinatorLogs", retention=logs.RetentionDays.ONE_MONTH)

        fn = lambda_.Function(
            self,
            "Coordinator",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("dist/coordinator"),
            timeout=Duration.seconds(120),
            memory_size=512,
            reserved_concurrent_executions=10,
            log_group=log_group,
            environment={"PEL_MODEL_ID": model_id, "APPROVALS_TABLE": approvals.table_name},
        )
        approvals.grant_read_write_data(fn)
        for statement in model_access_statements(model_id, "Model", self.region, self.account):
            fn.add_to_role_policy(iam.PolicyStatement.from_json(statement))
```

## 5. Token and cost impact

Infrastructure settings cap inference spend: reserved concurrency limits how many agent runs (and therefore model calls) happen at once, and the timeout bounds how long a runaway loop can run. Pay-per-request DynamoDB and one-month log retention keep the idle cost of the stack low. None of this reduces the tokens per call; that is the job of the prompt and context techniques.

## 6. Agentic twist

The CDK library includes AgentCore constructs (the `aws_bedrockagentcore` module), including online evaluation configurations. You can therefore keep the agent's runtime, evaluators and alarms in the same reviewed stack. Check the construct reference for the current API before you use it.

## 7. Framework snippets

The stack is framework-independent: the `dist/coordinator` asset can hold a Strands handler (see [Lambda deployment](./02-lambda-deployment.md)) or a LangGraph handler with a durable checkpointer. For AgentCore Runtime, the AgentCore CLI (`agentcore create`, `agentcore deploy`) generates and deploys its own resources; see [AgentCore Runtime](./03-agentcore-runtime.md).

## 8. Pitfalls

* **Wildcard permissions** "for now". They stay forever. Start narrow.
* **`log_retention`.** Deprecated; changing to `log_group` later renames the log group.
* **`RemovalPolicy.DESTROY` on data tables** in production. A stack deletion then deletes pending approvals.
* **Deploying without reading the diff.** IAM changes are the part to review.

## 9. Exercise and self-check quiz

**Exercise:** Add a CloudWatch alarm on `InputTokenCount` for the stack's model (see [observability](./04-observability.md)) and an SNS topic for notifications. Then list every IAM permission the function ends up with, from the code alone.

<details>
<summary>Suggested solution</summary>

Add `cloudwatch.Alarm` on namespace `AWS/Bedrock`, metric `InputTokenCount`, dimension `ModelId` set to the configured ID, with an `SnsAction`. The function's permissions are: read and write on the approvals table (from the grant), `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream` on the profile and model ARNs from `model_access_statements`, and log delivery to its log group. The alarm and topic add no permissions to the function.

</details>

**Quiz**

1. Why pass the model ID through CDK context instead of writing it in the stack?
2. What does reserved concurrency do for inference cost?
3. Why has this stack not been run here, and what should you do first?

<details>
<summary>Answers</summary>

1. The model can change per environment or over time without a code change, and the value is reviewed in one place.
2. It caps how many runs, and so how many model calls, can happen at the same time.
3. `aws-cdk-lib` is not installed in this repository and nothing is deployed from it. Copy the stack into a CDK project, run `cdk synth` and `cdk diff`, and review the IAM output.

</details>

## 10. Sources

- [aws_lambda FunctionProps (CDK reference)](https://constructs.dev/packages/aws-cdk-lib/v/2.279.0/api/FunctionProps?lang=typescript&submodule=aws_lambda) - 2026-12-14: `logRetention` deprecated, "use `logGroup` instead".
- [AgentCore CDK construct library](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_bedrockagentcore-readme.html) - 2026-12-14: `OnlineEvaluationConfig` and built-in evaluator selectors.
- [Global cross-Region inference IAM policy](https://docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html) - doc, 2026-12-14: the three statements used by `model_access_statements`.
- [AWS CDK best practices](https://docs.aws.amazon.com/cdk/v2/guide/best-practices.html) - not re-fetched.
