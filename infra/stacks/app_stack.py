"""OIDC discovery endpoint, IAM roles and the two AgentCore runtimes (all names start with the prefix).

Auth design (ADR-001, self-managed JWT):
  * Tokens are RS256 JWTs signed with a private key kept in Secrets Manager (created by deploy.sh).
  * AgentCore checks every call against an OIDC discovery document. We host that document
    (and the public key list) in a tiny Lambda behind an HTTP API.
  * The docs server verifies the same token again with JWT_PUBLIC_KEY and reads `allowed_tags`.
"""

import json

import aws_cdk as cdk
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_integrations as apigw_int
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from constructs import Construct

AUDIENCE = "suman-docs"

OIDC_LAMBDA_CODE = '''
import json, os

def handler(event, context):
    issuer = "https://" + event["requestContext"]["domainName"]
    path = event.get("rawPath", "")
    if path.endswith("/.well-known/openid-configuration"):
        body = {
            "issuer": issuer,
            "jwks_uri": issuer + "/.well-known/jwks.json",
            "response_types_supported": ["token"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
        }
    elif path.endswith("/.well-known/jwks.json"):
        body = json.loads(os.environ["JWKS"])
    else:
        return {"statusCode": 404, "body": "not found"}
    return {
        "statusCode": 200,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }
'''


class AppStack(cdk.Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        prefix: str,
        server_repo: ecr.IRepository,
        assistant_repo: ecr.IRepository,
        model_id: str,
        image_tag: str,
        jwt_public_pem: str,
        jwks: dict,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        region, account = self.region, self.account
        rt_prefix = prefix.replace("-", "_")  # runtime names allow only letters, digits, underscore

        # ---------- OIDC discovery (public keys only, no secrets) ----------
        oidc_role = iam.Role(
            self,
            "OidcRole",
            role_name=f"{prefix}-docs-oidc-role",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole")
            ],
        )
        oidc_fn = lambda_.Function(
            self,
            "OidcFunction",
            function_name=f"{prefix}-docs-oidc",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="index.handler",
            code=lambda_.Code.from_inline(OIDC_LAMBDA_CODE),
            role=oidc_role,
            timeout=cdk.Duration.seconds(5),
            environment={"JWKS": json.dumps(jwks)},
        )
        api = apigw.HttpApi(
            self,
            "OidcApi",
            api_name=f"{prefix}-docs-oidc-api",
            default_integration=apigw_int.HttpLambdaIntegration("OidcIntegration", oidc_fn),
        )
        issuer = api.api_endpoint
        discovery_url = f"{issuer}/.well-known/openid-configuration"
        jwt_authorizer = agentcore.CfnRuntime.AuthorizerConfigurationProperty(
            custom_jwt_authorizer=agentcore.CfnRuntime.CustomJWTAuthorizerConfigurationProperty(
                discovery_url=discovery_url,
                allowed_audience=[AUDIENCE],
            )
        )

        # ---------- IAM: one execution role per runtime ----------
        def runtime_role(logical_id: str, name: str, repo: ecr.IRepository) -> iam.Role:
            role = iam.Role(
                self,
                logical_id,
                role_name=name,
                assumed_by=iam.ServicePrincipal(
                    "bedrock-agentcore.amazonaws.com",
                    conditions={
                        "StringEquals": {"aws:SourceAccount": account},
                        "ArnLike": {"aws:SourceArn": f"arn:aws:bedrock-agentcore:{region}:{account}:*"},
                    },
                ),
            )
            repo.grant_pull(role)
            role.add_to_policy(iam.PolicyStatement(actions=["ecr:GetAuthorizationToken"], resources=["*"]))
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"],
                    resources=[f"arn:aws:logs:{region}:{account}:log-group:/aws/bedrock-agentcore/runtimes/*"],
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["cloudwatch:PutMetricData"],
                    resources=["*"],
                    conditions={"StringEquals": {"cloudwatch:namespace": "bedrock-agentcore"}},
                )
            )
            role.add_to_policy(
                iam.PolicyStatement(actions=["xray:PutTraceSegments", "xray:PutTelemetryRecords"], resources=["*"])
            )
            return role

        server_role = runtime_role("ServerRole", f"{prefix}-docs-server-role", server_repo)
        assistant_role = runtime_role("AssistantRole", f"{prefix}-docs-assistant-role", assistant_repo)
        # Least privilege: only the chosen model / inference profile may be invoked.
        assistant_role.add_to_policy(
            iam.PolicyStatement(
                actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
                resources=[
                    f"arn:aws:bedrock:{region}:{account}:inference-profile/{model_id}",
                    f"arn:aws:bedrock:*::foundation-model/{model_id.split('.', 1)[1]}",
                ],
            )
        )

        network = agentcore.CfnRuntime.NetworkConfigurationProperty(network_mode="PUBLIC")

        # ---------- Runtime 1: MCP docs server ----------
        server_rt = agentcore.CfnRuntime(
            self,
            "ServerRuntime",
            agent_runtime_name=f"{rt_prefix}_docs_server",
            description="P05 docs MCP server (BM25 search, JWT tag filtering)",
            role_arn=server_role.role_arn,
            agent_runtime_artifact=agentcore.CfnRuntime.AgentRuntimeArtifactProperty(
                container_configuration=agentcore.CfnRuntime.ContainerConfigurationProperty(
                    container_uri=server_repo.repository_uri_for_tag(image_tag)
                )
            ),
            network_configuration=network,
            protocol_configuration="MCP",
            authorizer_configuration=jwt_authorizer,
            # Forward the caller's JWT into the container; the server re-verifies it and reads allowed_tags.
            request_header_configuration=agentcore.CfnRuntime.RequestHeaderConfigurationProperty(
                request_header_allowlist=["Authorization"]
            ),
            environment_variables={
                "MCP_REQUIRE_AUTH": "true",
                # Env values may not contain control characters; common/config.py restores the newlines.
                "JWT_PUBLIC_KEY": jwt_public_pem.strip().replace("\n", "\\n"),
                "JWT_ISSUER": issuer,
                "JWT_AUDIENCE": AUDIENCE,
                "JWT_ALGORITHMS": "RS256",
                "JWT_TAG_CLAIM": "allowed_tags",
                "LOG_LEVEL": "INFO",
            },
        )
        server_rt.node.add_dependency(server_role)

        # URL-encode the runtime ARN (":" -> %3A, "/" -> %2F) for the invocation URL.
        arn = server_rt.attr_agent_runtime_arn
        encoded = cdk.Fn.join("%2F", cdk.Fn.split("/", cdk.Fn.join("%3A", cdk.Fn.split(":", arn))))
        server_url = f"https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{encoded}/invocations?qualifier=DEFAULT"

        # ---------- Runtime 2: assistant (HTTP) ----------
        assistant_rt = agentcore.CfnRuntime(
            self,
            "AssistantRuntime",
            agent_runtime_name=f"{rt_prefix}_docs_assistant",
            description="P05 docs assistant (Strands agent, citation verifier)",
            role_arn=assistant_role.role_arn,
            agent_runtime_artifact=agentcore.CfnRuntime.AgentRuntimeArtifactProperty(
                container_configuration=agentcore.CfnRuntime.ContainerConfigurationProperty(
                    container_uri=assistant_repo.repository_uri_for_tag(image_tag)
                )
            ),
            network_configuration=network,
            protocol_configuration="HTTP",
            authorizer_configuration=jwt_authorizer,
            request_header_configuration=agentcore.CfnRuntime.RequestHeaderConfigurationProperty(
                request_header_allowlist=["Authorization"]
            ),
            environment_variables={
                "MODEL_ID": model_id,
                "AWS_REGION": region,
                "MCP_SERVER_URL": server_url,
                "LOG_LEVEL": "INFO",
            },
        )
        assistant_rt.node.add_dependency(assistant_role)

        # ---------- Outputs used by the scripts ----------
        cdk.CfnOutput(self, "OidcIssuer", value=issuer)
        cdk.CfnOutput(self, "ServerRuntimeArn", value=arn)
        cdk.CfnOutput(self, "AssistantRuntimeArn", value=assistant_rt.attr_agent_runtime_arn)
        cdk.CfnOutput(self, "McpServerUrl", value=server_url)
