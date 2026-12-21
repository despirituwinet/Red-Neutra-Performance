-- Consulta de solo lectura usada por los pasos Gherkin.
-- El DFT pide datanet_db.m_pext_emp_backbone_servicio (4 opciones:
-- GESTIÓN, HSI, TV, VOIP), pero esa tabla no existe. La lupa actual
-- consulta el catálogo VNO m_redneutra_servicio y muestra 4 servicios distintos.
-- Esta consulta refleja la fuente actual para validar el conteo contra la ventana.
-- esquema: datanet_RM
-- esperado: >=1
-- mock: 4
SELECT COUNT(*) AS total
FROM (
    SELECT DISTINCT desc_servicio
    FROM m_redneutra_servicio
    WHERE id_estado = 1
      AND desc_servicio IS NOT NULL
) servicios;
