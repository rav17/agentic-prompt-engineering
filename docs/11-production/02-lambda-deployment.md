# Lambda deployment for a Strands or LangGraph agent

## 1. Handler shape

A Lambda function receives an `event` dict. For an agent the minimal handler is:

```python
# handler.py  — illustrative, not standalone
import json
from strands import Agent
from strands.models import BedrockModel

def lambda_handler(event: dict, context) -> dict:
    user_message = event.get("message", "")
    if not isinstance(user_message, str) or len(user_message) > 2000:
        return {"statusCode": 400, "body": json.dumps({"error": "invalid input"})}

    model = BedrockModel(model_id="anthropic.claude-3-5-sonnet-20241022-v2:0")
    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT)
    result = agent(user_message)
    return {"statusCode": 200, "body": json.dumps({"answer": str(result)})}
```

Validate `event` before the agent sees it. Never pass raw event fields directly to the system prompt.

## 2. Packaging

```bash
# requirements-lambda.txt: pin only what Lambda needs
strands-agents==1.69.0
boto3==1.44.23  # usually provided by Lambda; pin only if you need a newer version
```

```bash
pip install -r requirements-lambda.txt -t package/
cp handler.py package/
cd package && zip -r ../function.zip . && cd ..
aws lambda update-function-code --function-name my-agent --zip-file fileb://function.zip
```

Use Lambda layers for large dependencies (Strands is ~20 MB). Container images are cleaner for agents with many dependencies.

## 3. Environment variables

Set in the Lambda console or CDK, never hardcoded:

| Variable | Value |
|---|---|
| `PEL_MODEL_ID` | Model ID, e.g. `anthropic.claude-3-5-sonnet-20241022-v2:0` |
| `DYNAMODB_TABLE` | DynamoDB table name for conversation state |
| `LOG_LEVEL` | `INFO` in production |

Secrets (API keys for external tools) go in AWS Secrets Manager, fetched at runtime with caching.

## 4. IAM execution role (minimal)

```json
{
  "Effect": "Allow",
  "Action": ["bedrock:InvokeModel"],
  "Resource": "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-5-sonnet-20241022-v2:0"
}
```

Add `dynamodb:GetItem`, `dynamodb:PutItem`, `dynamodb:UpdateItem` for conversation state, scoped to the specific table and tenant key.

## 5. Cold starts

Strands imports are heavy. To minimise cold-start latency:
- Initialise `BedrockModel` and `Agent` outside the handler (at module level). Lambda reuses the execution environment across invocations.
- Use Lambda Snapstart (Java runtimes) or provision concurrency for latency-sensitive workloads.
- Python 3.12 container images start faster than `.zip` packages for heavy dependencies.

## 6. Sources

- [Lambda Python runtime](https://docs.aws.amazon.com/lambda/latest/dg/lambda-python.html)
- [Lambda execution role](https://docs.aws.amazon.com/lambda/latest/dg/lambda-intro-execution-role.html)
