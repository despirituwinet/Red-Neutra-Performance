-- Consulta de solo lectura usada por los pasos Gherkin.
-- El diagrama guardó Habilitado y el proyecto de RF-18 debe reflejarlo.
-- esquema: opticore_RM
-- esperado: 1
-- mock: 1
SELECT COUNT(*) AS proyectos_habilitados
FROM t_pext_proyecto_backbone
WHERE cod_proyecto = 'B-00328'
  AND id_estado = 4;
