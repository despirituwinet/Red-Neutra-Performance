-- Consulta de solo lectura usada por la precondición de CP19-49.
-- Verifica que el proyecto Backbone de prueba exista y esté INACTIVO.
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 1
SELECT COUNT(*) AS total
FROM t_pext_proyecto_backbone
WHERE cod_proyecto = 'B-00999'
  AND in_estado <> 0;
