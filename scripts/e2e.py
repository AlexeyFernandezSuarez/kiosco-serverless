"""Prueba end-to-end contra el entorno desplegado.

Recorre el flujo completo por HTTP, como lo haría una persona en el navegador:

    login → alta de producto → proveedor → compra (lote) → escaneo → venta FEFO
    → stock actualizado → alerta de vencimiento → combo → oferta → resolver

Crea datos propios con códigos únicos, así que se puede correr varias veces sin
pisar la demo. Usa solo la biblioteca estándar: no necesita instalar nada.

Uso:
    python scripts/e2e.py --url https://d1auin308obwv.cloudfront.net --user flor --password ...
    python scripts/e2e.py --url ... --cleanup   # además borra lo creado (requiere AWS)

Código de salida 0 si todas las comprobaciones pasan; 1 si alguna falla.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Session:
    """Sesión HTTP con cookies y token CSRF, como un navegador."""

    base: str
    jar: http.cookiejar.CookieJar = field(default_factory=http.cookiejar.CookieJar)
    csrf: str = ""

    def __post_init__(self) -> None:
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, path: str) -> tuple[int, str]:
        request = urllib.request.Request(f"{self.base}{path}", method="GET")
        try:
            with self.opener.open(request, timeout=30) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode("utf-8", "replace")

    def post_form(self, path: str, data: dict[str, str]) -> tuple[int, str]:
        payload = urllib.parse.urlencode(data).encode()
        request = urllib.request.Request(
            f"{self.base}{path}",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode("utf-8", "replace")

    def post_json(self, path: str, data: dict) -> tuple[int, dict]:
        request = urllib.request.Request(
            f"{self.base}{path}",
            data=json.dumps(data).encode(),
            method="POST",
            headers={"Content-Type": "application/json", "X-CSRFToken": self.csrf},
        )
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", "replace")
            try:
                return error.code, json.loads(body)
            except json.JSONDecodeError:
                return error.code, {"raw": body[:200]}

    def load_csrf(self, html: str) -> None:
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        if not match:
            raise RuntimeError("No se encontró el token CSRF en la página.")
        self.csrf = match.group(1)


@dataclass
class Report:
    """Acumula resultados y decide el código de salida."""

    results: list[tuple[bool, str, str]] = field(default_factory=list)

    def check(self, name: str, condition: bool, detail: str = "") -> bool:
        self.results.append((condition, name, detail))
        mark = "PASS" if condition else "FAIL"
        print(f"{mark}  {name}" + (f"  → {detail}" if detail else ""))
        return condition

    @property
    def failed(self) -> int:
        return sum(1 for ok, _, _ in self.results if not ok)


def main() -> int:
    parser = argparse.ArgumentParser(description="Prueba end-to-end del kiosco desplegado.")
    parser.add_argument("--url", required=True, help="URL base (CloudFront o API).")
    parser.add_argument("--user", default="flor")
    parser.add_argument("--password", required=True)
    parser.add_argument("--timeout", type=int, default=120, help="Segundos a esperar por el login.")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    stamp = str(int(time.time()))[-11:]
    barcode = f"99{stamp}"[:13]
    tax_id = f"99-{stamp}-9"
    session = Session(base)
    report = Report()

    # 1) Login
    status, html = session.get("/index")
    if status == 200:
        session.load_csrf(html)
    report.check(
        "la página de login responde 200 con CSRF",
        status == 200 and bool(session.csrf),
        f"HTTP {status}",
    )

    status, html = session.post_form(
        "/index", {"username": args.user, "password": args.password, "csrf_token": session.csrf}
    )
    # `urllib` sigue el 302: el éxito se ve en la página de destino, no en el código.
    report.check(
        "login del dueño",
        status == 200 and ("Hola," in html or "Tablero" in html or "Vender" in html),
        f"HTTP {status}",
    )

    status, html = session.get("/productos")
    session.load_csrf(html)
    report.check("catálogo accesible con sesión", status == 200, f"HTTP {status}")

    # 2) Alta de producto
    status, _ = session.post_form(
        "/productos",
        {
            "csrf_token": session.csrf,
            "barcode": barcode,
            "name": f"Producto E2E {stamp}",
            "category": "pruebas",
            "cost": "1000",
            "margin": "50",
            "price": "",
        },
    )
    report.check("producto creado", status in (200, 302), f"código {barcode}")

    # 3) Proveedor
    status, html = session.get("/proveedores")
    session.load_csrf(html)
    status, _ = session.post_form(
        "/proveedores",
        {
            "csrf_token": session.csrf,
            "business_name": f"Proveedor E2E {stamp}",
            "tax_id": tax_id,
            "phone": "",
        },
    )
    report.check("proveedor creado", status in (200, 302), tax_id)

    # 4) Compra: lote que vence en 3 días (para disparar la alerta)
    status, html = session.get("/registrar_compra")
    session.load_csrf(html)
    supplier_id = re.search(r'<option value="(sup_[^"]+)"', html)
    expiry = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 86400))
    status, html = session.post_form(
        "/registrar_compra",
        {
            "csrf_token": session.csrf,
            "barcode": barcode,
            "supplier_id": supplier_id.group(1) if supplier_id else "",
            "quantity": "4",
            "unit_cost": "1000",
            "expiry": expiry,
            "location": "e2e",
        },
    )
    report.check(
        "compra registrada (lote)", status in (200, 302) and "Compra registrada" in html, expiry
    )

    # 5) Escaneo y venta
    status, data = session.post_json("/scanner/lookup", {"barcode": barcode})
    report.check(
        "el escaneo devuelve producto, stock y lote FEFO",
        status == 200 and data.get("lot") is not None and data.get("stock") == 4,
        f"stock={data.get('stock')}",
    )
    lot_expiry = data.get("lot", {}).get("expiry_date")

    status, data = session.post_json("/venta/confirmar", {"barcode": barcode})
    report.check(
        "venta confirmada con el lote más próximo",
        status == 200 and data.get("lot", {}).get("expiry_date") == lot_expiry,
        f"lote {lot_expiry}",
    )

    status, data = session.post_json("/scanner/lookup", {"barcode": barcode})
    report.check(
        "el stock bajó una unidad",
        status == 200 and data.get("stock") == 3,
        f"stock={data.get('stock')}",
    )

    # 6) Alertas y combo
    status, html = session.get("/alerta_vencimiento")
    session.load_csrf(html)
    alert = re.search(r'data-suggest="(alrt_[^"]+)"', html)
    report.check(
        "la alerta por vencer aparece en la cola", status == 200 and alert is not None, expiry
    )

    if alert:
        status, data = session.post_json(f"/api/oferta_candidatos/{alert.group(1)}", {})
        report.check(
            "el combo cubre el costo",
            status == 200 and data.get("possible") is True and data.get("margin_pct", 0) >= 10,
            f"margen {data.get('margin_pct')} %",
        )
        status, _ = session.post_form(
            "/ofertas/guardar",
            {"csrf_token": session.csrf, "alert_id": alert.group(1), "name": f"Combo E2E {stamp}"},
        )
        report.check("oferta guardada", status in (200, 302))

        status, _ = session.post_form(
            f"/alertas/{alert.group(1)}/resolver", {"csrf_token": session.csrf}
        )
        report.check("alerta resuelta", status in (200, 302))

    # 7) Cierre
    status, html = session.post_form("/logout", {"csrf_token": session.csrf})
    report.check("logout", status in (200, 302))

    print()
    total = len(report.results)
    passed = total - report.failed
    print(f"{passed}/{total} comprobaciones OK")
    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
