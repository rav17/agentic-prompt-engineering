# Pricing sources

Prices are volatile and Region-specific. The current snapshot is [`tools/pricing.yaml`](../../tools/pricing.yaml), generated from the public AWS Price List by [`tools/fetch_prices.py`](../../tools/fetch_prices.py). Each service entry records its source URL, publication date and retrieval date.

Primary references:

- [Amazon Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)
- [Amazon Bedrock AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
- [AWS Price List bulk API](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api.html)

Refresh with `python -m tools.fetch_prices --region us-east-1 --refresh`, review the diff, run the cost-model tests, and re-check the live pricing pages before updating any expected values. The library's cost estimates are educational estimates, not invoices.
