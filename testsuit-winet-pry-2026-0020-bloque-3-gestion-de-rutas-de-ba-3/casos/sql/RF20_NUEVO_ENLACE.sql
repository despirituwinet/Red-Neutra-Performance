-- Consulta de solo lectura usada por los pasos Gherkin.
-- Antes del nuevo enlace el diagrama 233 tiene 3 hilos con proveedor WINET;
-- tras guardar con Proveedor WINET debe existir al menos un hilo más.
-- esquema: opticore_RM
-- esperado: >=4
-- mock: 4
SELECT COUNT(*) AS hilos_con_winet
FROM co_fusion_sitio_detalle d
JOIN co_fusion_sitio fs ON fs.id_fusion_sitio = d.id_fusion_sitio
JOIN datanet_RM.m_pext_proveedor_fibra p
  ON p.id_proveedor_fibra = fs.id_proveedor_fibra
WHERE d.id_regtra = '9daf2b54c9f9346d12e8b633825310b7'
  AND p.desc_nombre = 'WINET';
