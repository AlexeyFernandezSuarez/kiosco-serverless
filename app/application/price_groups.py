"""Agrupamiento del catálogo sin inferir marcas de los nombres históricos."""

import unicodedata


def _key(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", value.casefold().strip())
        if not unicodedata.combining(c)
    )


def group_catalog(products):
    groups = {}
    brands = set()
    categories = {}
    for p in products:
        name = p.product_type.strip() or p.name
        raw_category = (p.category or "GENERAL").strip() or "GENERAL"
        category = categories.setdefault(_key(raw_category), raw_category)
        # Los registros históricos sin tipo explícito conservan su identidad.
        key = (_key(name), _key(category)) if p.product_type.strip() else ("legacy", p.product_id)
        g = groups.setdefault(
            key, {"name": name, "category": category, "products": [], "ids": [], "brands": set()}
        )
        g["products"].append(p)
        g["ids"].append(p.product_id)
        if p.brand.strip():
            g["brands"].add(_key(p.brand))
            brands.add(_key(p.brand))
    for g in groups.values():
        g["brand_count"] = len(g.pop("brands"))
        g["min_price"] = min(p.sale_price_cents for p in g["products"])
        g["products"].sort(key=lambda p: (_key(p.brand or p.name), _key(p.presentation), p.barcode))
    return (
        sorted(groups.values(), key=lambda g: (_key(g["name"]), g["category"])),
        len(brands),
        sorted(categories.values(), key=_key),
    )
