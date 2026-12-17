---
name: cloud-safety
description: Implement AWS Bedrock integrations with strict cost and permission controls.
---

- Confirm approved account, region and model.
- Verify pricing and available credits.
- Prefer temporary credentials and least privilege.
- Never expose stored credentials.
- Mock cloud requests in ordinary tests.
- Require approval for live billable requests.
- Bound retries, timeouts and output tokens.
- Maintain a local inference fallback.
- Never purchase credits or upgrade plans.
