-- Consulta de solo lectura usada por los pasos Gherkin.
-- Vista Total: registros vigentes (id_estado = 1) de clientes distintos
-- al cliente "Enlace Backbone" (PROYECTO WIN), con proyecto Backbone.
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 2
SELECT COUNT(*) AS total
FROM taun_registro_trabajo r
INNER JOIN t_pext_proyecto_backbone p ON p.id = r.id_proyecto
WHERE r.id_cliente <> '116a245f445bee9d3426bad1038697c6'
  AND r.id_estado = 1;
