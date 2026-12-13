# Arnés de agentes — inventario

## Skills instaladas a nivel de proyecto
Ninguna. El entorno del usuario ya tiene skills globales (Cardano, AWS, drawio, etc.) y este proyecto
no necesita instalar más. Si se instala alguna, se documenta acá con: nombre, fuente, versión, motivo,
alcance y cómo desinstalarla.

## MCPs
| MCP | Tipo | Motivo | Cómo desactivarlo |
|---|---|---|---|
| `drawio` | local (`npx @drawio/mcp`) | Generar los diagramas de `docs/diagrams/` | Quitar del `opencode.json` global |
| `chrome-devtools` | local | Revisar la UI y el escáner en un navegador real | Quitar del `opencode.json` global |

## Comandos
Ninguno instalado a nivel de proyecto. El flujo se documenta en `AGENTS.md`.

## Subagentes
Ninguno instalado. Si se agregan (planificador, implementador, revisor), se documentan con rol y
permisos.

## Revisión
- Última revisión: 2026-12-14
- Criterio para agregar algo: resuelve una tarea recurrente, es de fuente oficial o ampliamente
  usado, no duplica `AGENTS.md` y su costo en contexto se justifica.
