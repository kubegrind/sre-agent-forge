# AWS

**Status:** Official. Published by AWS.

## Repository
- https://github.com/aws/agent-toolkit-for-aws (AWS MCP Server, plugins and skills)
- https://github.com/aws/mcp-proxy-for-aws (SigV4 proxy; latest release seen: v2.0.0)
- https://github.com/awslabs/mcp (service-specific servers; several are deprecated in favor of the AWS MCP Server)

## Installation
`uv`. The example runs `mcp-proxy-for-aws-cli`, the distribution with pinned dependencies.

## Configuration
For CloudWatch and CloudTrail data, see [aws-cloudwatch.md](aws-cloudwatch.md).

Server name `aws-mcp` in [claude-code.example.json](../configs/claude-code.example.json). The
endpoint region and `AWS_REGION` are separate: the first is where the MCP server runs, the second is
where operations go. `--read-only` removes tools that may need write permission. See the
[setup guide](https://docs.aws.amazon.com/agent-toolkit/latest/userguide/getting-started-aws-mcp-server.html)
for other endpoints and for OAuth.

## Authentication
Local AWS credentials (`AWS_PROFILE`), signed with SigV4. Prefer short-lived SSO credentials.

## Capabilities
Documentation search and reading, AWS skills, regions and regional availability. The server also has
`aws___run_script`, which runs scripts with AWS API access; agents here do not list it.

## Permissions
A dedicated role with `ReadOnlyAccess`, or a narrower custom policy. `ReadOnlyAccess` can read data
such as S3 objects; `ViewOnlyAccess` plus CloudWatch Logs and CloudTrail reads is narrower.

## Security
- IAM is the control. Do not point the proxy at an administrator profile.
- The AWS docs state that SigV4 supports read-only mode. This repo has not verified IAM condition
  keys for the server, so none are recommended here.
- CloudTrail and log data can hold account identifiers; see `llm-data-masking`.

## Related agents
`incident-responder`, `log-triage-agent`, `observability-sre`, `terraform-engineer`

## Related skills
`aws-incident-response`, `aws-cloudwatch`, `aws-observability-monitoring`, `aws-eks-ecs-ops`, `aws-iam-security-review`, `aws-iac-cdk-cloudformation`
