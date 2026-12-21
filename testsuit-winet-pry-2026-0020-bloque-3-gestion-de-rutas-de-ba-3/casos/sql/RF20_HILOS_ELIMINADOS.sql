-- Consulta de solo lectura usada por los pasos Gherkin.
-- El diagrama B-00002 (HABILITADO) pasó a Detenido desestimado con
-- fibra Existente: se eliminan los hilos, pero la ruta se conserva.
-- esquema: opticore_RM
-- esperado: 0
-- mock: 0
SELECT COUNT(*) AS hilos_asociados
FROM co_fusion_sitio_detalle
WHERE id_regtra = '817a5e6a01b06221c1826911e0d6c9fd';
