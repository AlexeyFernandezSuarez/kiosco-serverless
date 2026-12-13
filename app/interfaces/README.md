# Capa de interfaz

Rutas HTTP y plantillas Jinja. Traduce formularios a casos de uso y errores de dominio a
códigos HTTP; no contiene reglas de negocio.

Previsto:
- `auth_routes.py`, `catalog_routes.py`, `sales_routes.py`, `alerts_routes.py`, `reports_routes.py`.
- `decorators.py`: `@login_required`, `@require_role`.
- `forms.py`: validación de entrada (CSRF incluido).

Reglas:
- Ninguna ruta decide FEFO, precios ni márgenes: eso se pide a `application/`.
- Los códigos de error son estables y están documentados en `docs/architecture.md`.
