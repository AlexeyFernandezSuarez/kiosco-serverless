# ADR 0001 — Registrar las decisiones de arquitectura

## Estado
Aceptado

## Contexto
El proyecto migra una aplicación académica con reglas de negocio delicadas (FEFO, costo promedio,
vencimientos). Sin un registro, en dos semanas nadie recuerda por qué DynamoDB y no Aurora, o por qué
se conservó Flask. El jurado y la autora original también necesitan entender las decisiones.

## Decisión
Toda decisión que afecte arquitectura, datos, seguridad o costo se registra como un ADR numerado en
`docs/adr/`, con contexto, decisión, alternativas y consecuencias.

## Alternativas consideradas
- Solo comentarios en el código: se pierden y no explican alternativas.
- Un documento único de arquitectura: crece sin control y mezcla decisiones con descripción.

## Consecuencias
- Más escritura por cada cambio estructural.
- Historia legible de por qué el sistema es como es.
- Los ADR reemplazados se mantienen; no se editan.
