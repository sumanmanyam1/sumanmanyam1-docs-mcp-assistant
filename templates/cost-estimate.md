# Cost estimate: <project id> <name>

Date: <yyyy-mm-dd>   Region: <region>   Models: <model ids>   Price source and date: <url, date>

## 1. Scenarios and token budget

| Scenario | Model calls | Avg input tokens | Avg output tokens | Model | Est. cost per run |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |

`cost per run = calls x (input tokens x input price + output tokens x output price)`

## 2. AgentCore and other services

| Service | Driver | Quantity expected | Est. cost |
|---|---|---|---|
| AgentCore Runtime | active CPU seconds, GB-hours of memory per session | | |
| AgentCore Memory / Code Interpreter / Gateway (if used) | events, records, active seconds | | |
| CloudWatch | log GB, trace spans | | |
| Other (ECR, S3, DynamoDB, Cognito) | | | |

## 3. Worst case

Every cap in the code hit on every request, for N requests: `N = <demo requests>` -> USD <...>

## 4. Expectation

Expected total for this project: USD <...> (budget share: <...> of USD 10)

## 5. After the run (fill in next day)

Actual from Cost Explorer (tag `course-project=<id>`): USD <...>. Difference and reason: <...>
