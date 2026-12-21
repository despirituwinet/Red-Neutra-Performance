-- Consulta de solo lectura usada por los pasos Gherkin.
-- Tipos de trama activos visibles en la lupa (16 opciones del DFT: STM/OC + Ethernet).
-- esquema: datanet_RM
-- esperado: >=1
-- mock: 16
SELECT COUNT(*) AS total
FROM m_pext_tipo_trama
WHERE flg_estado = 1;
