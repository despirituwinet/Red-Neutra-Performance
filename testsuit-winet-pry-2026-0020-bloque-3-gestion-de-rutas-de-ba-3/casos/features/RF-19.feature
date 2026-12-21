# language: es
# Generado desde TESTSUIT-WINET-PRY-2026-0020 - Bloque 3- Gestión de rutas de BACKBONE (RF-18 a RF-22)v2.xlsx. No editar a mano: se regenera al automatizar.
Característica: RF-19

  @CP19_40 @RF_19
  Escenario: Validar que el módulo SITIO: Diagrama de empalme muestra la vista principal
    # Resultado esperado: Se muestra la vista del módulo según el Mockup RF19-01 conservando la funcionalidad actual.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Entonces se muestra la vista principal del módulo "SITIO: Diagrama de Empalme"

  @CP19_41 @RF_19
  Escenario: Validar que el botón desplegable Vista muestra las opciones VISTA TOTAL y VISTA RED BACKBONE
    # Resultado esperado: El botón Vista despliega solo Vista Total y Vista Red Backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando despliego el campo "Vista"
    Entonces el campo "Vista" muestra únicamente las opciones "VISTA TOTAL, VISTA RED BACKBONE"

  @CP19_42 @RF_19
  Escenario: Validar que la Vista Total muestra filtros y solo registros distintos de PROYECTO WIN
    # Resultado esperado: La VISTA TOTAL muestra los filtros Filtro por fecha?, Fecha de creación desde/hasta y Nombre del cliente, y lista los registros con id_cliente distinto de PROYECTO WIN con las columnas del Mockup RF19.03.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA TOTAL" en el botón desplegable "Vista"
    Entonces se muestra la sección de filtros
    Y presiono el botón "Buscar"
    Y la grilla muestra únicamente registros con "Cliente" distinto de "ENLACE BACKBONE"
    Y la grilla muestra la misma cantidad de registros que la consulta "RF19_VISTA_TOTAL"

  @CP19_43 @RF_19
  Escenario: Validar que la Vista Red Backbone muestra filtros y solo registros de PROYECTO WIN
    # Resultado esperado: La VISTA RED BACKBONE muestra los filtros Filtro por fecha?, Fecha de creación desde/hasta y Nombre de proyecto, y lista los registros con id_cliente igual a PROYECTO WIN con las columnas del Mockup RF19.04.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Entonces se muestra la sección de filtros
    Y presiono el botón "Buscar"
    Y la grilla muestra la misma cantidad de registros que la consulta "RF19_VISTA_RED_BACKBONE"

  @CP19_44 @RF_19
  Escenario: Validar que el botón desplegable Nuevo muestra las opciones Nuevo Cliente y Enlace Backbone
    # Resultado esperado: El botón Nuevo despliega solo Nuevo Cliente y Enlace Backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando despliego el campo "Nuevo"
    Entonces el campo "Nuevo" muestra únicamente las opciones "Nuevo Cliente, Enlace Backbone"

  @CP19_45 @RF_19
  Escenario: Validar que Nuevo Cliente conserva el formulario y la funcionalidad actuales
    # Resultado esperado: Se muestra el formulario Nuevo Cliente con el campo Nombre Cliente y los campos actuales.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Nuevo Cliente" en el botón desplegable "Nuevo"
    Entonces se muestra el formulario "Nuevo Cliente"
    Y el campo "Nombre Cliente" se muestra
    Y el campo "Código OT" se muestra
    Y el campo "Código Circuito" se muestra
    Y el campo "Descripción" se muestra
    Y el campo "Proyectos" se muestra
    Y el campo "Nombre Proyecto" se muestra
    Y el campo "Tipo Enlace" se muestra
    Y el campo "Tipo de Servicio" se muestra
    Y el campo "Motivo" se muestra
    Y el campo "Estado" se muestra
    Y el campo "Planta Externa" se muestra

  @CP19_46 @RF_19
  Escenario: Validar que Enlace Backbone muestra los campos del formulario
    # Resultado esperado: Se muestran los campos: Código de proyecto, Nombre de proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO, Tecnología empleada, Tipo de trama, Capacidad de enlace instalada, Capacidad de enlace utilizada, Servicio, Estado del proyecto y Descripción.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Entonces el campo "Código de proyecto" se muestra
    Y los campos "Tecnología empleada, Tipo de trama, Capacidad de enlace instalada, Capacidad de enlace utilizada, Servicio, Descripción" se muestran editables
    Y los campos "Nombre de proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO, Estado del proyecto" se muestran bloqueados
    Y capturo evidencia "RF19_campos_enlace_backbone"

  @CP19_47 @RF_19
  Escenario: Validar que los campos obligatorios del Enlace Backbone muestran asterisco
    # Resultado esperado: El campo Código de proyecto muestra asterisco como único campo obligatorio visible en el formulario de Enlace Backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Entonces el campo "Código de proyecto" se muestra como obligatorio
    Y el campo "Descripción" se muestra

  @CP19_48 @RF_19
  Escenario: Validar que la lupa de Código de proyecto lista solo proyectos Backbone activos con sus columnas
    # Resultado esperado: La ventana lista los proyectos Backbone activos (check Marcar para desactivar sin marcar, in_estado = 0), sin importar su Estado del proyecto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y abro la búsqueda del campo "Código de proyecto"
    Entonces la ventana emergente muestra las columnas "Codigo Proyecto, Nombre, Tipo enlace"
    Y la ventana emergente muestra los mismos registros que la consulta "RF19_PROYECTOS_BACKBONE_ACTIVOS"

  @CP19_49 @RF_19
  Escenario: Validar que un proyecto Backbone desactivado no aparece en la lupa de Código de proyecto
    # Resultado esperado: Los proyectos con in_estado distinto de 0 no se listan.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Y que existe un proyecto Backbone del dato "rf19_proyecto_inactivo"
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y abro la búsqueda del campo "Código de proyecto"
    Entonces la ventana emergente no contiene las opciones "B-00999"

  @CP19_50 @RF_19
  Escenario: Validar que al elegir el Código de proyecto se autocompletan en modo lectura los datos del proyecto
    # Resultado esperado: Los seis campos se completan con los datos del proyecto en RF-18 y no se pueden editar.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y selecciono en la búsqueda del campo "Código de proyecto" el valor del dato "rf19_proyecto_backbone"
    Entonces los campos "Nombre de proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO, Estado del proyecto" muestran los valores del dato "rf19_proyecto_backbone"
    Y los campos "Nombre de proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO, Estado del proyecto" se muestran bloqueados

  @CP19_51 @RF_19
  Escenario: Validar que Rol de enlace es obligatorio cuando el proyecto tiene Tipo de enlace Enlaces Agregación
    # Resultado esperado: Con Enlaces Agregación se muestra el Tipo de enlace correspondiente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y selecciono en la búsqueda del campo "Código de proyecto" el valor del dato "rf19_proyecto_agregacion"
    Entonces el campo "Tipo de enlace" muestra el valor "Enlaces Agregación"

  @CP19_52 @RF_19
  Escenario: Validar que Rol de enlace es obligatorio aunque el Tipo de enlace sea distinto de Enlaces Agregación
    # Resultado esperado: Con un Tipo de enlace distinto de Enlaces Agregación se muestra el Tipo de enlace correspondiente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y selecciono en la búsqueda del campo "Código de proyecto" el valor del dato "rf19_proyecto_otro_tipo"
    Entonces el campo "Tipo de enlace" muestra el valor "Enlaces Core"
    Y capturo evidencia "RF19_rol_no_obligatorio"

  @CP19_53 @RF_19
  Escenario: Validar que la lupa de Tecnología empleada muestra únicamente sus opciones definidas
    # Resultado esperado: El campo opcional Tecnología empleada se elige desde la lupa con las 11 opciones de datanet_db.m_pext_tecnologia_empleada.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y abro la búsqueda del campo "Tecnología empleada"
    Entonces la ventana emergente muestra únicamente las opciones "MPLS, IP, PDH, SDH, SONET, DWDM, CWDM, METRO ETHERNET, OTN, SR-MPLS, SRv6"
    Y la ventana emergente muestra los mismos registros que la consulta "RF19_TECNOLOGIA"

  @CP19_54 @RF_19
  Escenario: Validar que la lupa de Tipo de trama muestra únicamente sus opciones definidas
    # Resultado esperado: El campo opcional Tipo de trama se elige desde la lupa con las 16 opciones de datanet_db.m_pext_tipo_trama.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y abro la búsqueda del campo "Tipo de trama"
    Entonces la ventana emergente muestra únicamente las opciones "STM-1, STM-4, STM-16, STM-64, STM-256, OC-3, OC-12, OC-48, OC-192, OC-768, 1GE, 10 GE, 25GE, 40GE, 100GE, 400GE"
    Y la ventana emergente muestra los mismos registros que la consulta "RF19_TIPO_TRAMA"

  @CP19_55 @RF_19
  Escenario: Validar que la lupa de Servicio muestra únicamente sus opciones definidas
    # Resultado esperado: El campo opcional Servicio se elige desde la lupa con las 4 opciones de datanet_db.m_pext_emp_backbone_servicio.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y abro la búsqueda del campo "Servicio"
    Entonces la ventana emergente muestra únicamente las opciones "GESTIÓN, HSI, TV, VOIP"
    Y la ventana emergente muestra los mismos registros que la consulta "RF19_SERVICIO"

  @CP19_56 @RF_19
  Escenario: Validar que Capacidad de enlace instalada acepta hasta 2 decimales con punto y muestra el sufijo GBPS
    # Resultado esperado: Capacidad de enlace instalada admite 10.55 (2 decimales con punto) y muestra GBPS.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y ingreso "10.55" en el campo "Capacidad de enlace instalada"
    Entonces el campo "Capacidad de enlace instalada" muestra el valor "10.55"
    Y el campo "Capacidad de enlace instalada" muestra el sufijo "GBPS"

  @CP19_57 @RF_19
  Escenario: Validar que Capacidad de enlace instalada no acepta caracteres no numéricos
    # Resultado esperado: Capacidad de enlace instalada rechaza letras.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y ingreso "abc" en el campo "Capacidad de enlace instalada"
    Entonces el campo "Capacidad de enlace instalada" muestra el valor ""

  @CP19_58 @RF_19
  Escenario: Validar que Capacidad de enlace utilizada acepta decimales con punto y muestra el sufijo GBPS
    # Resultado esperado: Capacidad de enlace utilizada admite 10.5 con punto decimal y muestra GBPS.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y ingreso "10.5" en el campo "Capacidad de enlace utilizada"
    Entonces el campo "Capacidad de enlace utilizada" muestra el valor "10.5"
    Y el campo "Capacidad de enlace utilizada" muestra el sufijo "GBPS"

  @CP19_59 @RF_19
  Escenario: Validar que Capacidad de enlace utilizada no acepta caracteres no numéricos
    # Resultado esperado: Capacidad de enlace utilizada rechaza letras.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y ingreso "abc" en el campo "Capacidad de enlace utilizada"
    Entonces el campo "Capacidad de enlace utilizada" muestra el valor ""

  @CP19_60 @RF_19
  Escenario: Validar que no se guarda un Enlace Backbone sin Código de proyecto
    # Resultado esperado: No se registra el diagrama mientras falte un obligatorio.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y completo el formulario con los datos "rf19_sin_codigo"
    Y guardo el registro
    Entonces el campo "Código de proyecto" se marca como pendiente de completar
    Y el registro no se guarda

  @CP19_61 @RF_19
  Escenario: Validar el registro de un Enlace Backbone y que se guarda internamente como ENLACE BACKBONE
    # Resultado esperado: El registro se guarda con Nombre Cliente = ENLACE BACKBONE y se ve en la Vista Red Backbone.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "Enlace Backbone" en el botón desplegable "Nuevo"
    Y selecciono en la búsqueda del campo "Código de proyecto" el valor del dato "rf19_enlace_backbone_completo"
    Y completo el formulario con los datos "rf19_enlace_backbone_completo"
    Y guardo el registro
    Y confirmo la operación
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF19_ENLACE_BACKBONE_GUARDADO"
    Y cancelo la operación
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y filtro por "Nombre de proyecto" con el valor "QA RF18 otro estado 141226"
    Entonces reconsulto el registro y capturo evidencia "RF19_enlace_backbone_en_vista"
