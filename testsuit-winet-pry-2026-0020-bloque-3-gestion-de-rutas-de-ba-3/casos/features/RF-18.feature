# language: es
# Generado desde TESTSUIT-WINET-PRY-2026-0020 - Bloque 3- Gestión de rutas de BACKBONE (RF-18 a RF-22)v2.xlsx. No editar a mano: se regenera al automatizar.
Característica: RF-18

  @CP18_01 @RF_18
  Escenario: Validar que el módulo Creación de proyectos muestra todos los proyectos creados desde el módulo
    # Resultado esperado: La grilla lista todos los proyectos creados desde el módulo, en igual cantidad que la base de datos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Entonces la grilla muestra la misma cantidad de registros que la consulta "RF18_PROYECTOS_TOTAL"
    Y reconsulto el registro y capturo evidencia "RF18_grilla_proyectos"

  @CP18_02 @RF_18
  Escenario: Validar que el botón Nuevo muestra el campo Segmento de red en reemplazo de Tipificación
    # Resultado esperado: Se muestra el campo "Segmento de red" (antes Tipificación) con sus opciones y validaciones actuales.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Entonces se muestra el formulario "Creación de nuevo proyecto"
    Y el campo "Segmento de red" se muestra
    Y el campo "Tipificación" no se muestra
    Y el campo "Segmento de red" contiene las opciones "Acceso, Backbone"

  @CP18_03 @RF_18
  Escenario: Validar que la denominación Segmento de red también aplica a proyectos de tipo Acceso
    # Resultado esperado: El campo se rotula "Segmento de red" también para Acceso y el formulario de Acceso conserva su funcionalidad actual.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Acceso" en el campo "Segmento de red"
    Entonces el campo "Segmento de red" muestra el valor "Acceso"
    Y el campo "Tipificación" no se muestra
    Y reconsulto el registro y capturo evidencia "RF18_segmento_acceso"

  @CP18_04 @RF_18
  Escenario: Validar que al seleccionar Backbone en Segmento de red se muestran los campos adicionales en el orden del mockup
    # Resultado esperado: Se muestran los campos del Mockup RF18-05 en este orden: Tipo de enlace, Red asociada (solo con Enlaces Agregación), Rol de enlace, Tipo de intervención, Tipo de servicio óptico, VNO, Nombre del proyecto, Código del proyecto (bloqueado), Estado del proyecto, Fecha de inicio, Fecha de habilitación y Fecha de baja (según el estado), Zona, Departamento, Marcar para desactivar, Área solicitante y Solicitante.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces los campos "Tipo de enlace, Rol de enlace, Tipo de intervención, Tipo de servicio óptico, VNO, Nombre del proyecto, Estado del proyecto, Fecha de inicio, Zona, Departamento, Marcar para desactivar, Área solicitante, Solicitante" se muestran editables
    Y el campo "Código del proyecto" se muestra bloqueado
    Y reconsulto el registro y capturo evidencia "RF18_campos_backbone"

  @CP18_05 @RF_18
  Escenario: Validar que los campos obligatorios del proyecto Backbone muestran asterisco
    # Resultado esperado: Los campos con asterisco en el Mockup RF18-05 se muestran como obligatorios; Red asociada, Código del proyecto, Fecha de inicio, Fecha de habilitación, Fecha de baja y Marcar para desactivar no llevan asterisco.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces los campos "Segmento de red, Tipo de enlace, Rol de enlace, Tipo de intervención, Tipo de servicio óptico, VNO, Nombre del proyecto, Estado del proyecto, Zona, Departamento, Área solicitante, Solicitante" se muestran como obligatorios
    Y el campo "Fecha de inicio" se muestra

  @CP18_06 @RF_18
  Escenario: Validar que los campos Tipo de Red y Direccionamiento comercial no se muestran en proyectos Backbone
    # Resultado esperado: Tipo de Red y Direccionamiento comercial quedan ocultos en creación y edición de proyectos Backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces los campos "Tipo de Red, Direccionamiento comercial" no se muestran
    Cuando cancelo la operación
    Y filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf18_backbone_existente"
    Entonces los campos "Tipo de Red, Direccionamiento comercial" no se muestran

  @CP18_07 @RF_18
  Escenario: Validar que el campo Tipo de enlace mantiene sus opciones y funcionalidad actuales
    # Resultado esperado: El campo Tipo de enlace conserva las opciones y el comportamiento vigentes.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Tipo de enlace" muestra únicamente las opciones del dato "rf18_opciones_tipo_enlace"

  @CP18_08 @RF_18
  Escenario: Validar que Red asociada se muestra como obligatoria al seleccionar Enlaces Agregación
    # Resultado esperado: Se muestra el campo existente renombrado "Red asociada" como obligatorio; no aparece un campo nuevo adicional.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Enlaces Agregación" en el campo "Tipo de enlace"
    Entonces el campo "Red asociada" se muestra como obligatorio
    Y el campo "Enlaces Agregación" no se muestra

  @CP18_09 @RF_18
  Escenario: Validar que Red asociada permanece oculta para tipos de enlace distintos de Enlaces Agregación
    # Resultado esperado: Para cualquier otro tipo de enlace el campo Red asociada queda oculto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono una opción distinta de "Enlaces Agregación" en el campo "Tipo de enlace"
    Entonces el campo "Red asociada" no se muestra

  @CP18_10 @RF_18
  Escenario: Validar que no se guarda un proyecto con Enlaces Agregación sin Red asociada
    # Resultado esperado: Se muestra el modal de RF18.CA25 y el proyecto no se registra.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_agregacion_sin_red"
    Y guardo el registro
    Entonces valido que se muestra el mensaje "El campo Red asociada es obligatorio cuando el tipo de enlace es Enlaces Agregación. Por favor, complete este campo para continuar."
    Y el registro no se guarda

  @CP18_11 @RF_18
  Escenario: Validar que el campo Rol de enlace es obligatorio y muestra únicamente sus opciones definidas
    # Resultado esperado: El campo Rol de enlace es una lista obligatoria con las opciones Principal, Respaldo (Backup), registradas en datanet_db.m_pext_rol_enlace.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Rol de enlace" se muestra como obligatorio
    Y el campo "Rol de enlace" muestra únicamente las opciones "Principal, Respaldo (Backup)"
    Y valido en base de datos con la consulta "RF18_ROL_ENLACE"

  @CP18_12 @RF_18
  Escenario: Validar que el campo Tipo de intervención es obligatorio y muestra únicamente sus opciones definidas
    # Resultado esperado: El campo Tipo de intervención es una lista obligatoria con las opciones Nuevo enlace, Upgrade, registradas en datanet_db.m_pext_tipo_intervencion.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Tipo de intervención" se muestra como obligatorio
    Y el campo "Tipo de intervención" muestra únicamente las opciones "Nuevo enlace, Upgrade"
    Y valido en base de datos con la consulta "RF18_TIPO_INTERVENCION"

  @CP18_13 @RF_18
  Escenario: Validar que el campo Tipo de servicio óptico es obligatorio y muestra únicamente sus opciones definidas
    # Resultado esperado: El campo Tipo de servicio óptico es una lista obligatoria con las opciones Fibra oscura, Servicio iluminado, No aplica, registradas en datanet_db.m_pext_tipo_servicio_optico.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Tipo de servicio óptico" se muestra como obligatorio
    Y el campo "Tipo de servicio óptico" muestra únicamente las opciones "Fibra oscura, Servicio iluminado, No aplica"
    Y valido en base de datos con la consulta "RF18_TIPO_SERVICIO_OPTICO"

  @CP18_14 @RF_18
  Escenario: Validar que la ventana emergente de VNO muestra únicamente los VNO habilitados
    # Resultado esperado: La lupa abre la ventana con los VNO activos de datanet_db.m_empresa_vno (ENTEL, BANTEL, WINET, DIRECTV, WIN); WINET con ID 12.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "VNO" se muestra como obligatorio
    Cuando abro la búsqueda del campo "VNO"
    Entonces la ventana emergente muestra las columnas "ID, VNO"
    Y la ventana emergente muestra únicamente las opciones "ENTEL, BANTEL, WINET, DIRECT TV, WIN"
    Y la ventana emergente muestra los mismos registros que la consulta "RF18_VNO_ACTIVOS"

  @CP18_15 @RF_18
  Escenario: Validar que un VNO desactivado en la tabla de VNO deja de mostrarse en la ventana emergente
    # Resultado esperado: Los VNO con id_estado distinto de 1 no aparecen en la lista; la tabla se mantiene externamente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Y que existe un VNO del dato "rf18_vno_inactivo"
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y abro la búsqueda del campo "VNO"
    Entonces la ventana emergente no contiene las opciones "POR_DEFINIR"
    Y la ventana emergente muestra los mismos registros que la consulta "RF18_VNO_ACTIVOS"

  @CP18_16 @RF_18
  Escenario: Validar que los campos Nombre del proyecto y Código del proyecto mantienen su funcionalidad actual
    # Resultado esperado: Ambos campos se muestran y se comportan igual que en la versión vigente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Nombre del proyecto" se muestra
    Y el campo "Código del proyecto" se muestra
    Y reconsulto el registro y capturo evidencia "RF18_nombre_codigo"

  @CP18_17 @RF_18
  Escenario: Validar que Estado del proyecto incluye Baja y no muestra Pendiente de adjudicación al crear
    # Resultado esperado: La lista muestra solo PREDISEÑO, CONSTRUCCIÓN, HABILITADO, DETENIDO DESESTIMADO y BAJA, sin Pendiente de adjudicación; en op_proyecto_planta_estados existe BAJA y el ID 2 queda inactivo.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y despliego el campo "Estado del proyecto"
    Entonces el campo "Estado del proyecto" muestra únicamente las opciones "PREDISEÑO, CONSTRUCCIÓN, HABILITADO, DETENIDO DESESTIMADO, BAJA"
    Y el campo "Estado del proyecto" no contiene las opciones "Pendiente de adjudicación"
    Y valido en base de datos con la consulta "RF18_ESTADO_BAJA"

  @CP18_18 @RF_18
  Escenario: Validar que Estado del proyecto no muestra Pendiente de adjudicación al editar un proyecto Backbone
    # Resultado esperado: En edición la lista de estados también incluye Baja y excluye Pendiente de adjudicación.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf18_backbone_existente"
    Y despliego el campo "Estado del proyecto"
    Entonces el campo "Estado del proyecto" muestra únicamente las opciones "PREDISEÑO, CONSTRUCCIÓN, HABILITADO, DETENIDO DESESTIMADO, BAJA"
    Y el campo "Estado del proyecto" no contiene las opciones "Pendiente de adjudicación"

  @CP18_19 @RF_18
  Escenario: Validar que se guarda un proyecto Backbone sin Fecha de inicio por ser opcional
    # Resultado esperado: El proyecto se registra sin Fecha de inicio.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_sin_fecha_inicio"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF18_PROYECTO_GUARDADO"

  @CP18_20 @RF_18
  Escenario: Validar que Fecha de habilitación se muestra como obligatoria cuando el estado es Habilitado
    # Resultado esperado: Con estado Habilitado la Fecha de habilitación pasa a ser obligatoria.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Habilitado" en el campo "Estado del proyecto"
    Entonces el campo "Fecha de habilitación" se muestra como obligatorio

  @CP18_21 @RF_18
  Escenario: Validar que no se guarda un proyecto Habilitado sin Fecha de habilitación
    # Resultado esperado: Se muestra el modal de RF18.CA26 y no se registra el proyecto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_habilitado_sin_fecha"
    Y guardo el registro
    Entonces valido que se muestra el mensaje "La fecha de habilitación es obligatoria cuando el estado del proyecto es Habilitado. Por favor, complete este campo para continuar."
    Y el registro no se guarda

  @CP18_22 @RF_18
  Escenario: Validar que Fecha de habilitación no es obligatoria cuando el estado es distinto de Habilitado
    # Resultado esperado: Con un estado distinto de Habilitado y Baja el proyecto se guarda sin Fecha de habilitación ni Fecha de baja.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_otro_estado_sin_fechas"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF18_PROYECTO_GUARDADO"

  @CP18_23 @RF_18
  Escenario: Validar que Fecha de baja se muestra como obligatoria cuando el estado es Baja
    # Resultado esperado: Con estado Baja la Fecha de baja pasa a ser obligatoria.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Baja" en el campo "Estado del proyecto"
    Entonces el campo "Fecha de baja" se muestra como obligatorio

  @CP18_24 @RF_18
  Escenario: Validar que no se guarda un proyecto en Baja sin Fecha de baja
    # Resultado esperado: Se muestra el modal de RF18.CA27 y no se registra el proyecto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_baja_sin_fecha"
    Y guardo el registro
    Entonces valido que se muestra el mensaje "La fecha de baja es obligatoria cuando el estado del proyecto es Baja. Por favor, complete este campo para continuar."
    Y el registro no se guarda

  @CP18_25 @RF_18
  Escenario: Validar que el campo Zona muestra únicamente las opciones Lima metropolitana, Lima provincia y Provincia
    # Resultado esperado: Zona muestra las tres opciones de la nueva clasificación.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Zona" muestra únicamente las opciones "Lima metropolitana, Lima provincia, Provincia"
    Y valido en base de datos con la consulta "RF18_ZONAS"

  @CP18_26 @RF_18
  Escenario: Validar que Departamento es obligatorio y muestra solo los departamentos de la zona Lima metropolitana
    # Resultado esperado: Departamento lista solo los departamentos que el Anexo 1 asigna a Lima metropolitana.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Lima metropolitana" en el campo "Zona"
    Entonces el campo "Departamento" se muestra como obligatorio
    Y el campo "Departamento" muestra únicamente las opciones del dato "rf18_departamentos_lima_metropolitana"

  @CP18_27 @RF_18
  Escenario: Validar que Departamento es obligatorio y muestra solo los departamentos de la zona Lima provincia
    # Resultado esperado: Departamento lista solo los departamentos que el Anexo 1 asigna a Lima provincia.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Lima provincia" en el campo "Zona"
    Entonces el campo "Departamento" se muestra como obligatorio
    Y el campo "Departamento" muestra únicamente las opciones del dato "rf18_departamentos_lima_provincia"

  @CP18_28 @RF_18
  Escenario: Validar que Departamento es obligatorio y muestra solo los departamentos de la zona Provincia
    # Resultado esperado: Departamento lista solo los departamentos que el Anexo 1 asigna a Provincia.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Y selecciono la opción "Provincia" en el campo "Zona"
    Entonces el campo "Departamento" se muestra como obligatorio
    Y el campo "Departamento" muestra únicamente las opciones del dato "rf18_departamentos_provincia"

  @CP18_29 @RF_18
  Escenario: Validar que el check Marcar para desactivar y el campo Área solicitante mantienen su funcionalidad actual
    # Resultado esperado: Ambos elementos se muestran y funcionan como en la versión vigente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y selecciono la opción "Backbone" en el campo "Segmento de red"
    Entonces el campo "Marcar para desactivar" se muestra
    Y el campo "Área solicitante" se muestra
    Y reconsulto el registro y capturo evidencia "RF18_check_area"

  @CP18_30 @RF_18
  Escenario: Validar que no se guarda un proyecto Backbone con los obligatorios nuevos vacíos
    # Resultado esperado: El sistema impide guardar e indica los obligatorios sin completar.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_obligatorios_vacios"
    Y guardo el registro
    Entonces los campos "Rol de enlace, Tipo de intervención, Tipo de servicio óptico, VNO, Departamento" se marcan como pendientes de completar
    Y el registro no se guarda

  @CP18_31 @RF_18
  Escenario: Validar el registro de un proyecto Backbone con Enlaces Agregación en estado Habilitado
    # Resultado esperado: El proyecto se guarda y t_pext_proyecto_backbone registra id_rol_enlace, id_tipo_intervencion, id_tipo_servicio_optico e id_empresa_vno.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_agregacion_habilitado"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF18_PROYECTO_NUEVOS_CAMPOS"
    Y reconsulto el registro y capturo evidencia "RF18_agregacion_habilitado"

  @CP18_32 @RF_18
  Escenario: Validar el registro de un proyecto Backbone en estado Baja con Fecha de baja
    # Resultado esperado: El proyecto se guarda en estado Baja con su Fecha de baja.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf18_baja_con_fecha"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF18_PROYECTO_NUEVOS_CAMPOS"

  @CP18_33 @RF_18
  Escenario: Validar que el filtro Tipo de proyecto con la opción Backbone muestra solo proyectos Backbone
    # Resultado esperado: El filtro devuelve solo los proyectos Backbone registrados.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Entonces la grilla muestra únicamente registros con "Tipo de proyecto" igual a "Backbone"
    Y la grilla muestra la misma cantidad de registros que la consulta "RF18_PROYECTOS_BACKBONE"

  @CP18_34 @RF_18
  Escenario: Validar que en la edición de un proyecto Backbone solo Segmento de red y Código de proyecto quedan bloqueados
    # Resultado esperado: Todos los campos son editables excepto Segmento de red y Código de proyecto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf18_backbone_existente"
    Entonces los campos "Segmento de red, Código del proyecto" se muestran bloqueados
    Y los campos "Tipo de enlace, Rol de enlace, Tipo de intervención, Tipo de servicio óptico, VNO, Nombre del proyecto, Estado del proyecto, Fecha de inicio, Zona, Departamento, Área solicitante, Solicitante" se muestran editables

  @CP18_35 @RF_18
  Escenario: Validar que la edición de un proyecto Backbone guarda los cambios de los campos nuevos
    # Resultado esperado: Los cambios quedan guardados en t_pext_proyecto_backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf18_backbone_existente"
    Y selecciono la opción "Upgrade" en el campo "Tipo de intervención"
    Y selecciono la opción "No aplica" en el campo "Tipo de servicio óptico"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF18_EDICION_GUARDADA"

  @CP18_36 @RF_18
  Escenario: Validar que un proyecto Backbone registrado antes del cambio muestra vacíos los campos nuevos
    # Resultado esperado: Los proyectos Backbone anteriores muestran vacíos los campos nuevos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf18_backbone_historico"
    Entonces el campo "Rol de enlace" muestra el valor ""
    Y el campo "Tipo de intervención" muestra el valor ""
    Y el campo "Tipo de servicio óptico" muestra el valor ""
    Y el campo "VNO" muestra el valor ""

  @CP18_37 @RF_18
  Escenario: Validar que no quedan proyectos históricos en estado Pendiente de adjudicación
    # Resultado esperado: Los proyectos que estaban en Pendiente de adjudicación pasan a Detenido desestimado; no queda ninguno con el estado anterior.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Estado del proyecto" con el valor "Detenido desestimado"
    Entonces valido en base de datos con la consulta "RF18_HISTORICOS_PENDIENTE"
    Y reconsulto el registro y capturo evidencia "RF18_historicos_detenidos"

  @CP18_38 @RF_18
  Escenario: Validar que los proyectos históricos quedan con la nueva clasificación de Zona
    # Resultado esperado: Ningún proyecto conserva textos de zona fuera de Lima metropolitana, Lima provincia o Provincia.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Entonces valido en base de datos con la consulta "RF18_ZONAS_HISTORICAS"
    Y reconsulto el registro y capturo evidencia "RF18_zonas_historicas"

  @CP18_39 @RF_18
  Escenario: Validar que la información histórica de Tipo de Red y Direccionamiento comercial se conserva en base de datos
    # Resultado esperado: Los valores históricos de Tipo de Red y Direccionamiento comercial siguen almacenados aunque no se muestren.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Y que existe un proyecto Backbone del dato "rf18_backbone_historico"
    Entonces valido en base de datos con la consulta "RF18_HISTORICO_TIPO_RED"
