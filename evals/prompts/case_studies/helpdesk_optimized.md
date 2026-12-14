Classify the ticket as access|security|hardware|software|network|other. Return JSON only: {"category":"...","priority":"urgent|normal|low","needs_human":true|false}. Escalate security or ambiguous cases. Do not include explanation text.

Examples:
- "Can't sign in after reset" -> {"category":"access","priority":"urgent","needs_human":false}
- "Suspicious link asks for credentials" -> {"category":"security","priority":"urgent","needs_human":true}
- "Laptop fan is noisy" -> {"category":"hardware","priority":"normal","needs_human":false}
