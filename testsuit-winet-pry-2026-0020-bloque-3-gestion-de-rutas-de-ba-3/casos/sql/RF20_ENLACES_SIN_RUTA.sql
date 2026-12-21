-- OBSOLETO (18/12/2026): CP20-77 ya no valida id_ruta; valida el Código de proyecto (B-00318) del registro.
-- Consulta de solo lectura usada por los pasos Gherkin.
-- RF20.CA12 / RN04: cada enlace existente debe tener su ID de ruta, asignado en funcion de su codigo de enlace (obs. DFT 37).
-- esquema: opticore_RM
-- esperado: 0
-- mock: 0
SELECT COUNT(*) AS enlaces_sin_ruta
FROM t_pext_enlace
WHERE id_ruta IS NULL
  AND flg_estado = 1;
