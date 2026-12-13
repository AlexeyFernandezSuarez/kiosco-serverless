# Spec 005 — Batch nocturno y data lake

Estado: approved
Prioridad: media
Depende de: 002, 003

## Contexto y objetivo
El módulo COBOL original lee ficheros planos, calcula el costo promedio ponderado por producto,
escribe un histórico y emite alertas de vencimiento. Esta feature reemplaza ese intercambio con un
job de PySpark en Glue que lee los datos transaccionales, escribe **Parquet** en un data lake
particionado y publica los resultados tanto en S3 (analítica) como en DynamoDB (operación). Athena es
la superficie de reporte.

## Usuarios / actores
- Planificador (EventBridge): dispara la corrida a las 03:00 hora local.
- Dueño: lee los reportes que produce el lake.
- Operador: puede repetir una fecha a demanda.

## Historias de usuario
- US-1. Como dueño, quiero el costo promedio real de cada producto todos los días para conocer mi
  margen.
- US-2. Como dueño, quiero el histórico de ventas por día para ver qué se mueve.
- US-3. Como operador, quiero repetir una fecha de forma idempotente para que un fallo no corrompa
  los datos.

## Requisitos funcionales (EARS)
- FR-1: CUANDO llega la hora programada, EL SISTEMA DEBE iniciar el pipeline sin intervención humana.
- FR-2: CUANDO el pipeline corre para una fecha, EL SISTEMA DEBE calcular el costo promedio ponderado
  por producto como `sum(cantidad * costo_unitario) / sum(cantidad)` sobre lotes con cantidad mayor
  que cero.
- FR-3: CUANDO se calcula el costo promedio, EL SISTEMA DEBE escribirlo en S3 como Parquet bajo
  `costs/dt=<fecha>/` y DEBE actualizar `avg_cost` del producto en DynamoDB.
- FR-4: CUANDO el pipeline corre, EL SISTEMA DEBE escribir el agregado de ventas del día bajo
  `sales/dt=<fecha>/` con unidades vendidas, ingresos y costo, por producto.
- FR-5: CUANDO un lote está dentro de la ventana de vencimiento, EL SISTEMA DEBE escribirlo bajo
  `expiry/dt=<fecha>/` y DEBE hacer upsert de la `EXPIRY_ALERT` correspondiente.
- FR-6: SI la misma fecha corre dos veces, ENTONCES EL SISTEMA DEBE sobrescribir la partición de esa
  fecha y NO DEBE duplicar filas ni alertas.
- FR-7: CUANDO el pipeline termina, EL SISTEMA DEBE registrar una fila en el log `batch_runs` con
  estado, fechas, cantidad de filas y duración.
- FR-8: CUANDO el pipeline falla, EL SISTEMA DEBE registrar el paso que falló, DEBE dejar intacta la
  partición anterior y DEBE marcar la corrida como `FAILED`.

## Requisitos no funcionales
- 100 000 lotes y 1 000 000 de líneas de venta en menos de 5 minutos con 2 DPU.
- Parquet con compresión Snappy; partición por `dt=YYYY-MM-DD`.
- Idempotente por fecha; seguro de repetir.
- Sin datos personales en el lake más allá del usuario necesario para auditoría.

## Casos límite
- Día sin movimientos: escribe particiones vacías con esquema y la corrida es `SUCCESS`.
- Lotes con cantidad cero: excluidos del promedio, conservados para histórico.
- Costo cero (mercadería donada): se incluye pero se marca en la columna `zero_cost`.
- Zona horaria: la fecha de corrida es la fecha comercial local
  (America/Argentina/Buenos_Aires), no UTC.

## Fuera de alcance
- Analítica en streaming (Kinesis/Firehose).
- Predicción de demanda con machine learning.
- Tableros más allá de las consultas de Athena documentadas en `docs/batch-pipeline.md`.

## Criterios de terminación
- Una corrida programada produce las tres particiones y actualiza DynamoDB.
- Repetir la misma fecha deja los mismos conteos de filas.
- La consulta de Athena documentada devuelve las columnas y filas esperadas.
- El camino de fallo deja intactos los datos anteriores.
