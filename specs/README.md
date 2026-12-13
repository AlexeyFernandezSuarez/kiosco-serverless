# Specs — Desarrollo guiado por especificaciones (SDD)

Este proyecto usa **SDD** en el nivel **spec-anchored + spec-as-source**: la especificación no es un
documento que se escribe una vez, sino la fuente viva del comportamiento. El código se deriva de la
spec, no al revés.

## Por qué
La aplicación migró desde un despliegue COBOL/DB2 donde las reglas de negocio (FEFO, costo promedio
ponderado, alertas de vencimiento) estaban implícitas en el código y en ficheros planos. Escribir
primero las reglas, con identificadores estables, es lo que hace verificable la migración: cada
requisito se puede rastrear hasta una prueba y comparar contra `legacy/`.

## Niveles
1. **Constitución** — reglas estables: misión, roadmap, stack, principios. Cambia poco.
2. **Features** — una carpeta por capacidad, con cinco artefactos.

## Artefactos por feature
| Archivo | Propósito |
|---|---|
| `spec.md` | Qué y por qué: historias de usuario, requisitos EARS, casos límite, fuera de alcance |
| `clarification.md` | Ambigüedades encontradas y decisiones tomadas antes de planificar |
| `plan.md` | Plan técnico: archivos, funciones de dominio, algoritmos, estrategia de pruebas |
| `tasks.md` | Tareas de 20–30 minutos, ordenadas y mapeadas a requisitos |
| `validation.md` | Evidencia de que cada requisito se cumple |

## Estados
`draft` → `clarifying` → `approved` → `implementing` → `implemented` → `validated`.

## Orden de lectura
1. `constitution/mission.md` → 2. `constitution/principles.md` → 3. `constitution/tech-stack.md`
→ 4. `constitution/roadmap.md` → 5. la `features/NNN-*/spec.md` activa y sus hermanos.

## Orden de escritura
`spec` → `clarification` → `plan` → `tasks` → código → `validation`.

## Reglas de oro
- **Ningún cambio de comportamiento sin spec.** Si el código y la spec discrepan, gana la spec hasta
  que se cambie deliberadamente.
- Cada requisito funcional tiene identificador (`FR-n`) y al menos una prueba o una verificación
  manual explícita.
- Un requisito es una frase, un comportamiento, medible.
- Si algo no se sabe, se escribe `[NEEDS CLARIFICATION]`; no se inventa.
- `legacy/` es la referencia de comportamiento: ante la duda, se lee, no se adivina.

## Idioma
La documentación se escribe en **español** (requisito del evento). Los identificadores, rutas y
claves técnicas se mantienen en inglés para que el código y la API sigan siendo universales.

## Plantillas
`specs/templates/` tiene una plantilla por artefacto. Se copia; nunca se clona una feature existente.
