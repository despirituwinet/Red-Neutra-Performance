-- Consulta de solo lectura usada por los pasos Gherkin.
-- Tecnologías empleadas activas visibles en la lupa (11 opciones del DFT).
-- esquema: datanet_RM
-- esperado: >=1
-- mock: 11
SELECT COUNT(*) AS total
FROM m_pext_tecnologia_empleada
WHERE flg_estado = 1;
