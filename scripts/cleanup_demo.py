"""Limpia los datos de demostración que generan las pruebas end-to-end.

La prueba `scripts/e2e.py` crea productos, proveedores, lotes, ofertas y ventas con
el sufijo `E2E`. Eso es correcto para probar, pero ensucia el catálogo que ve el
jurado y lo que se graba en el vídeo. Este script borra esos datos y deja el kiosco
como estaba.

Uso:
    python scripts/cleanup_demo.py            # borra todo lo que tenga "E2E"
    python scripts/cleanup_demo.py --dry-run  # solo muestra qué borraría

Requiere credenciales de AWS. No toca productos reales: filtra por nombre.
"""

from __future__ import annotations

import argparse

import boto3

TABLE = "kiosco"
MARKER = "E2E"


def main() -> int:
    parser = argparse.ArgumentParser(description="Borra los datos de prueba E2E del kiosco.")
    parser.add_argument("--table", default=TABLE)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    items = []
    kwargs = {}
    while True:
        page = table.scan(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    products = [
        i for i in items if i.get("entity") == "PRODUCT" and MARKER in str(i.get("name", ""))
    ]
    product_ids = {p["product_id"] for p in products}
    suppliers = [
        i
        for i in items
        if i.get("entity") == "SUPPLIER" and MARKER in str(i.get("business_name", ""))
    ]
    offers = [i for i in items if i.get("entity") == "OFFER" and MARKER in str(i.get("name", ""))]
    lots = [i for i in items if i.get("entity") == "LOT" and i.get("product_id") in product_ids]
    lot_ids = {lot["lot_id"] for lot in lots}
    alerts = [i for i in items if i.get("entity") == "ALERT" and i.get("lot_id") in lot_ids]
    sales = [i for i in items if i.get("entity") == "SALE" and i.get("product_id") in product_ids]
    lines = [
        i for i in items if i.get("entity") == "SALE_LINE" and i.get("product_id") in product_ids
    ]

    to_delete = products + suppliers + offers + lots + alerts + sales + lines
    print(
        f"productos={len(products)} proveedores={len(suppliers)} lotes={len(lots)} "
        f"alertas={len(alerts)} ofertas={len(offers)} ventas={len(sales)} líneas={len(lines)}"
    )

    if args.dry_run:
        for item in to_delete:
            print("borraría", item["pk"], item["sk"])
        return 0

    # Borrado ítem por ítem: son decenas, y así no hay que lidiar con la
    # serialización de claves del batch ni con los reintentos de lotes parciales.
    for item in to_delete:
        table.delete_item(Key={"pk": item["pk"], "sk": item["sk"]})

    print(f"borrados {len(to_delete)} ítems")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
