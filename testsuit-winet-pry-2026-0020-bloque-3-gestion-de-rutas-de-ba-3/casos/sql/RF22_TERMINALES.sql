-- Consulta de solo lectura usada por los pasos Gherkin.
-- RF22.CA01: Mantenimiento de mufa debe mostrar todas las terminales/mufas
-- activas (ta_sitio, id_tipo_sitio=2). El módulo devuelve solo 1000 filas.
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 1000
SELECT COUNT(*) AS total_mufas_activas
FROM ta_sitio
WHERE in_estado = 0
  AND id_tipo_sitio = 2;
