-- Consulta de solo lectura usada por los pasos Gherkin.
-- Proveedores de fibra activos visibles en la lupa.
-- esquema: datanet_RM
-- esperado: >=1
-- mock: 10
SELECT COUNT(*) AS total
FROM m_pext_proveedor_fibra
WHERE flg_estado = 1;
