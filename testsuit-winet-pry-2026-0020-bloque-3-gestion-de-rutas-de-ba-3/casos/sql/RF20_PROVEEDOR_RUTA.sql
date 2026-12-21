-- Consulta de solo lectura usada por los pasos Gherkin.
-- Al editar el proveedor de un enlace, todos los enlaces de la ruta
-- 2343075 deben quedar con ENTEL.
-- esquema: opticore_RM
-- esperado: 0
-- mock: 0
SELECT COUNT(*) AS enlaces_ruta_con_otro_proveedor
FROM co_fusion_sitio fs
LEFT JOIN datanet_RM.m_pext_proveedor_fibra p
  ON p.id_proveedor_fibra = fs.id_proveedor_fibra
WHERE fs.id_ruta = 2343075
  AND (p.desc_nombre IS NULL OR p.desc_nombre <> 'ENTEL');
