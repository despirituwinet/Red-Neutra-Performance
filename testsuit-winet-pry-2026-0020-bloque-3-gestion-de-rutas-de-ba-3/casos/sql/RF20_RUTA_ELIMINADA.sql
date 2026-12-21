-- Consulta de solo lectura usada por los pasos Gherkin.
-- El diagrama fddfd (B-00328, PREDISEÑO) pasó a Detenido desestimado
-- con fibra Proyectado; su ruta debe quedar eliminada.
-- esquema: opticore_RM
-- esperado: 0
-- mock: 0
SELECT COUNT(*) AS rutas_vigentes
FROM datanet_RM.t_pext_rutas_backbone r
JOIN co_fusion_sitio fs ON fs.id_ruta = r.id_ruta
JOIN co_fusion_sitio_detalle d ON d.id_fusion_sitio = fs.id_fusion_sitio
WHERE d.id_regtra = '6df37925eb82ae7626f9e867a67d1fed'
  AND r.flg_estado = 1;
