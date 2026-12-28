"""ECR repositories for the two container images."""

import aws_cdk as cdk
from aws_cdk import aws_ecr as ecr
from constructs import Construct


class EcrStack(cdk.Stack):
    def __init__(self, scope: Construct, construct_id: str, *, prefix: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.server_repo = self._repo("ServerRepo", f"{prefix}-docs-server")
        self.assistant_repo = self._repo("AssistantRepo", f"{prefix}-docs-assistant")
        cdk.CfnOutput(self, "ServerRepoUri", value=self.server_repo.repository_uri)
        cdk.CfnOutput(self, "AssistantRepoUri", value=self.assistant_repo.repository_uri)

    def _repo(self, logical_id: str, name: str) -> ecr.Repository:
        # Images are emptied by infra/scripts/destroy.sh before the repository is deleted.
        return ecr.Repository(
            self,
            logical_id,
            repository_name=name,
            image_scan_on_push=True,
            removal_policy=cdk.RemovalPolicy.DESTROY,
            lifecycle_rules=[ecr.LifecycleRule(max_image_count=5)],
        )
