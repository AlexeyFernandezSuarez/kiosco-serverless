"""Audita que no quede nada suelto fuera del Grupo de Recursos.

Compara tres fuentes y falla si algo del proyecto está etiquetado pero no agrupado:

1. Recursos etiquetados con `project=kiosco-serverless` (API de etiquetado).
2. Recursos que el Grupo de Recursos devuelve.
3. Roles IAM del proyecto (que Resource Groups no indexa: IAM es global).

Uso:
    python scripts/audit_resources.py

Código de salida 0 si todo lo agrupable está agrupado; 1 si hay diferencias.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import boto3  # noqa: E402

REGION = "us-east-1"
GROUP = "kiosco-serverless"
TAG_KEY = "project"
TAG_VALUE = "kiosco-serverless"

# Tipos que la API de Resource Groups rechaza explícitamente en grupos por etiqueta.
# No es una omisión: el servicio responde "One or more resource types are not valid".
NOT_GROUPABLE = (
    ":iam::",  # roles IAM: servicio global, fuera del índice de Resource Groups
    "/stages/",  # stages de API Gateway: tipo no admitido en grupos por etiqueta
)


def main() -> int:
    """Imprime el estado y devuelve 0 si no hay huérfanos agrupables."""
    tagging = boto3.client("resourcegroupstaggingapi", region_name=REGION)
    groups = boto3.client("resource-groups", region_name=REGION)

    tagged = set()
    paginator = tagging.get_paginator("get_resources")
    for page in paginator.paginate(TagFilters=[{"Key": TAG_KEY, "Values": [TAG_VALUE]}]):
        for mapping in page["ResourceTagMappingList"]:
            tagged.add(mapping["ResourceARN"])

    in_group = {
        item["ResourceArn"]
        for item in groups.list_group_resources(GroupName=GROUP)["ResourceIdentifiers"]
        if item.get("Status") != "ERROR"
    }

    def normalise(arn: str) -> str:
        # La API de etiquetado devuelve los log groups con ":*" al final.
        return arn[:-2] if arn.endswith(":*") else arn

    tagged_norm = {normalise(a) for a in tagged}
    orphaned = sorted(
        arn for arn in tagged_norm - in_group if not any(marker in arn for marker in NOT_GROUPABLE)
    )
    missing_from_tagging = sorted(
        arn for arn in in_group - tagged_norm if not any(marker in arn for marker in NOT_GROUPABLE)
    )

    print(f"Etiquetados con {TAG_KEY}={TAG_VALUE}: {len(tagged_norm)}")
    print(f"Dentro del grupo {GROUP!r}: {len(in_group)}")
    print(f"Excluidos por limitación del servicio: {len(tagged_norm - in_group) - len(orphaned)}")

    if orphaned:
        print("\nSUELTOS (etiquetados pero fuera del grupo):")
        for arn in orphaned:
            print(f"  - {arn}")
    if missing_from_tagging:
        print("\nEn el grupo pero sin etiqueta (revisar):")
        for arn in missing_from_tagging:
            print(f"  - {arn}")

    # Los roles IAM se etiquetan pero no entran en el índice de Resource Groups ni
    # en la API de etiquetado regional. Se informan aparte para que no haya dudas.
    iam = boto3.client("iam")
    project_roles = []
    # IAM pagina de a 100 roles por defecto: con paginador no se escapa ninguno.
    roles = []
    for page in iam.get_paginator("list_roles").paginate():
        roles.extend(page["Roles"])
    for role in roles:
        if "kiosco" not in role["RoleName"].lower():
            continue
        tags = {t["Key"]: t["Value"] for t in iam.list_role_tags(RoleName=role["RoleName"])["Tags"]}
        if tags.get(TAG_KEY) == TAG_VALUE:
            project_roles.append(role["RoleName"])
    print(f"Roles IAM etiquetados (no indexables por Resource Groups): {len(project_roles)}")
    for name in sorted(project_roles):
        print(f"  - {name}")

    if orphaned or missing_from_tagging:
        return 1

    print("\nOK: todo lo agrupable está en el grupo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
