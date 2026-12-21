-- Consulta de solo lectura usada por los pasos Gherkin.
-- RF20.CA09 / RT20.CA09: actualización masiva de los enlaces existentes
-- con WINET (id_proveedor_fibra = 1).
-- esquema: opticore_RM
-- esperado: 0
-- mock: 0
SELECT COUNT(*) AS enlaces_sin_winet
FROM co_fusion_sitio
WHERE id_proveedor_fibra IS NULL
   OR id_proveedor_fibra <> 1;
