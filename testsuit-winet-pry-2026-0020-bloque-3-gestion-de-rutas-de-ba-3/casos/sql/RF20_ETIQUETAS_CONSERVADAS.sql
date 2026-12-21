-- Consulta de solo lectura usada por los pasos Gherkin.
-- Al pasar Prueba14 (B-00318) a Baja las etiquetas de hilo deben
-- conservarse y seguir disponibles para otros proyectos.
-- esquema: opticore_RM
-- esperado: >=1
-- mock: 1
SELECT COUNT(*) AS etiquetas_conservadas
FROM co_fusion_sitio_detalle
WHERE id_regtra = 'cb7b64f59723234e4ff468a9a19ec4a4';
