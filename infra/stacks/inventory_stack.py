"""Stack de inventario: agrupa todos los recursos de la aplicación.

CloudFormation ya sabe qué creó cada stack, pero en la consola eso obliga a saltar
entre stacks y servicios. Un **Grupo de Recursos** por etiqueta da una sola vista de
todo lo que pertenece al proyecto, incluidos los propios stacks.

La agrupación es por etiqueta (`project=kiosco-serverless`) y no por ARN de stack a
propósito: la etiqueta la aplica `infra/app.py` a todo el árbol, así que cualquier
recurso nuevo entra al grupo sin tocar este archivo.
"""

from __future__ import annotations

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_resourcegroups as resourcegroups
from constructs import Construct

PROJECT_TAG_KEY = "project"
PROJECT_TAG_VALUE = "kiosco-serverless"


class KioscoInventoryStack(Stack):
    """Grupo de Recursos que reúne los recursos etiquetados del proyecto."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs: object) -> None:
        super().__init__(scope, construct_id, **kwargs)

        group = resourcegroups.CfnGroup(
            self,
            "ProjectGroup",
            name=PROJECT_TAG_VALUE,
            description="Todos los recursos de la aplicacion Kiosco Serverless",
            resource_query=resourcegroups.CfnGroup.ResourceQueryProperty(
                type="TAG_FILTERS_1_0",
                query=resourcegroups.CfnGroup.QueryProperty(
                    resource_type_filters=["AWS::AllSupported"],
                    tag_filters=[
                        resourcegroups.CfnGroup.TagFilterProperty(
                            key=PROJECT_TAG_KEY,
                            values=[PROJECT_TAG_VALUE],
                        )
                    ],
                ),
            ),
        )

        CfnOutput(self, "ResourceGroupName", value=group.name or PROJECT_TAG_VALUE)
        CfnOutput(
            self,
            "ResourceGroupConsoleUrl",
            value=(
                "https://console.aws.amazon.com/resource-groups/group/"
                f"{PROJECT_TAG_VALUE}?region={self.region}"
            ),
        )
