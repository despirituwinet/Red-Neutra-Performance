-- Consulta de solo lectura usada por los pasos Gherkin.
-- Verifica el registro creado en CP19-61 con el proyecto B-00325 y que quedó
-- asociado internamente al cliente Enlace Backbone.
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 1
SELECT COUNT(*) AS total
FROM taun_registro_trabajo r
INNER JOIN tl_customers c ON c.cust_id = r.id_cliente
WHERE r.id_proyecto = 1000324
  AND r.tx_descripcion = 'QA CP19-61 Enlace Backbone'
  AND UPPER(TRIM(c.cust_name)) = 'ENLACE BACKBONE';
