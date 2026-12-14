# CDK reference stack (synth only)

This is an educational reference. Run `cdk synth` to validate the CloudFormation template; run `cdk deploy` only in a dedicated sandbox account after reviewing the generated template, IAM policies and estimated costs.

## Stack: MeridianCoordinatorStack

```python
# infrastructure/app.py — illustrative
import aws_cdk as cdk
from infrastructure.stacks.coordinator_stack import MeridianCoordinatorStack

app = cdk.App()
MeridianCoordinatorStack(app, "MeridianCoordinator",
    env=cdk.Environment(account="123456789012", region="us-east-1"))
app.synth()
```

```python
# infrastructure/stacks/coordinator_stack.py — illustrative
from aws_cdk import (
    Stack, Duration, RemovalPolicy,
    aws_lambda as lambda_,
    aws_dynamodb as dynamodb,
    aws_iam as iam,
    aws_logs as logs,
    aws_apigateway as apigw,
)
from constructs import Construct

MODEL_ARN = "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-5-sonnet-20241022-v2:0"

class MeridianCoordinatorStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        # --- state ---
        table = dynamodb.Table(
            self, "ConversationState",
            partition_key=dynamodb.Attribute(name="session_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="turn", type=dynamodb.AttributeType.NUMBER),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN,  # do not delete data on stack destroy
        )

        # --- agent Lambda ---
        agent_fn = lambda_.Function(
            self, "CoordinatorAgent",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("dist/coordinator.zip"),  # built by CI
            timeout=Duration.seconds(60),
            memory_size=512,
            environment={
                "DYNAMODB_TABLE": table.table_name,
                "LOG_LEVEL": "INFO",
                "PEL_MODEL_ID": "anthropic.claude-3-5-sonnet-20241022-v2:0",
            },
            log_retention=logs.RetentionDays.ONE_MONTH,
        )

        # --- least-privilege IAM ---
        agent_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
            resources=[MODEL_ARN],
        ))
        table.grant_read_write_data(agent_fn)

        # --- HTTP ingress (optional) ---
        api = apigw.LambdaRestApi(
            self, "CoordinatorApi",
            handler=agent_fn,
            proxy=False,
        )
        resource = api.root.add_resource("coordinate")
        resource.add_method("POST")
```

## Checklist before `cdk deploy`

- [ ] Review the generated CloudFormation template (`cdk synth | head -200`)
- [ ] Confirm the IAM statements cover only the resources and actions you need
- [ ] Set a Lambda concurrency limit (`reserved_concurrent_executions`) to cap spend
- [ ] Enable Lambda Insights or X-Ray tracing for production visibility
- [ ] Configure DynamoDB TTL to delete old sessions automatically
- [ ] Review the API Gateway access log format and enable WAF if the endpoint is public

## Sources

- [AWS CDK Python reference](https://docs.aws.amazon.com/cdk/api/v2/python/)
- [CDK Lambda construct](https://docs.aws.amazon.com/cdk/api/v2/python/aws_cdk.aws_lambda/Function.html)
- [CDK best practices](https://docs.aws.amazon.com/cdk/v2/guide/best-practices.html)
