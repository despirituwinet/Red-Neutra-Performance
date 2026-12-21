-- Consulta de solo lectura usada por los pasos Gherkin.
-- Proyectos Backbone activos (in_estado = 0), sin excluir por Estado del
-- proyecto (el DFT 1.5 indica que no se excluyen Baja ni Detenido desestimado).
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 327
SELECT COUNT(*) AS total
FROM t_pext_proyecto_backbone
WHERE in_estado = 0;
