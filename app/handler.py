"""Punto de entrada de AWS Lambda.

API Gateway HTTP API invoca esta función. La cadena es explícita:

    API Gateway → Mangum (ASGI) → WsgiToAsgi → Flask (WSGI)

`WsgiToAsgi` se usa a propósito en vez de confiar en la detección automática de
Mangum: a partir de la versión 0.19 Mangum es solo ASGI, y Flask es WSGI. El
adaptador deja la integración sin ambigüedad y no depende de la versión.

La app se construye una sola vez por contenedor (fuera del handler): el arranque en
frío paga importar Flask y crear los clientes de AWS; las invocaciones siguientes lo
reutilizan.
"""

from __future__ import annotations

from asgiref.wsgi import WsgiToAsgi
from mangum import Mangum

from app.main import create_app

# `lifespan="off"`: Flask no usa el ciclo de vida ASGI y activarlo solo agrega ruido.
handler = Mangum(WsgiToAsgi(create_app()), lifespan="off")
