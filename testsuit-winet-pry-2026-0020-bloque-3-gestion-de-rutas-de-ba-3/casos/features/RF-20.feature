# language: es
# Generado desde TESTSUIT-WINET-PRY-2026-0020 - Bloque 3- Gestión de rutas de BACKBONE (RF-18 a RF-22)v2.xlsx. No editar a mano: se regenera al automatizar.
Característica: RF-20

  @CP20_62 @RF_20
  Escenario: Validar que la Vista Red Backbone muestra todos los diagramas con proyecto asociado
    # Resultado esperado: La tabla lista todos los diagramas de empalme con proyecto asociado.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Entonces la grilla muestra la misma cantidad de registros que la consulta "RF19_VISTA_RED_BACKBONE"

  @CP20_63 @RF_20
  Escenario: Validar que el doble clic abre la edición del Enlace Backbone con la información registrada
    # Resultado esperado: Se abre la ventana de edición con los campos de RF-19 y sus valores, conservando botones y tabla actuales.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Entonces los campos "Código de proyecto, Tecnología empleada, Tipo de trama, Servicio, Descripción" muestran los valores del dato "rf20_enlace_backbone"
    Y se muestran los botones "Cancelar, Guardar, Nuevo enlace, Ver Diseño Lógico, Edición Cartográfica, Ver Cartografía, Ver historial" en el panel

  @CP20_64 @RF_20
  Escenario: Validar qué campos se pueden editar y cuáles quedan en consulta en la edición del Enlace Backbone
    # Resultado esperado: Solo son editables el Código de proyecto y los campos propios del diagrama; los datos del proyecto quedan en consulta.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Entonces los campos "Código de proyecto, Tecnología empleada, Tipo de trama, Capacidad de enlace instalada, Capacidad de enlace utilizada, Servicio, Estado del proyecto, Descripción" se muestran editables
    Y los campos "Nombre Proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO" se muestran bloqueados

  @CP20_65 @RF_20
  Escenario: Validar que al cambiar el Código de proyecto se actualizan los datos asociados y la lista solo muestra proyectos habilitados
    # Resultado esperado: La lista muestra proyectos habilitados y, al cambiar el código, se cargan los datos del nuevo proyecto.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y abro la búsqueda del campo "Código de proyecto"
    Entonces la ventana emergente muestra las columnas "Codigo Proyecto, Nombre, Tipo enlace"
    Cuando selecciono en la búsqueda del campo "Código de proyecto" el valor del dato "rf20_otro_proyecto"
    Entonces los campos "Nombre Proyecto, Tipo de enlace, Rol de enlace, Tipo de intervención, VNO" muestran los valores del dato "rf20_otro_proyecto"

  @CP20_66 @RF_20
  Escenario: Validar que el Estado del proyecto modificado en el diagrama de empalme se actualiza en Creación de proyectos
    # Resultado esperado: El nuevo estado se refleja en el proyecto de RF-18.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_estado"
    Y selecciono la opción "Habilitado" en el campo "Estado del proyecto"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF20_ESTADO_SINCRONIZADO"
    Cuando ingreso al módulo "Creación de proyectos"
    Y filtro por "Nombre de Proyecto" con el valor del dato "rf20_enlace_estado"
    Entonces la columna "Estado Proyecto" de los registros muestra "Habilitado"

  @CP20_67 @RF_20
  Escenario: Validar que el Estado del proyecto modificado en Creación de proyectos se refleja en el diagrama de empalme
    # Resultado esperado: El estado cambiado en Creación de proyectos se muestra en el diagrama de empalme.
    Dado que el usuario de planificación de red ingresa a WincoreH > Proyecto de Planta > Creación de proyectos
    Cuando filtro por "Tipo de proyecto" con el valor "Backbone"
    Y doy doble clic en el registro del dato "rf20_enlace_estado"
    Y selecciono la opción "Baja" en el campo "Estado del proyecto"
    Y ingreso "2026-12-16" en el campo "Fecha de baja"
    Y guardo el registro
    Cuando ingreso al módulo "SITIO: Diagrama de empalme"
    Y selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_estado"
    Entonces el campo "Estado del proyecto" muestra el valor "Baja"

  @CP20_68 @RF_20
  Escenario: Validar que al pasar a Detenido desestimado con fibra Proyectado se elimina la ruta completa
    # Resultado esperado: Con fibra Proyectado se elimina la ruta completa y los hilos quedan sin etiqueta (estado de fibra vacío), según la tabla de RF20.CA10.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_ruta_proyectada"
    Y selecciono la opción "Detenido desestimado" en el campo "Estado del proyecto"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF20_RUTA_ELIMINADA"
    Y reconsulto el registro y capturo evidencia "RF20_RUTA_ELIMINADA"

  @CP20_69 @RF_20
  Escenario: Validar que al pasar a Detenido desestimado con fibra Existente se eliminan solo los hilos asociados y la ruta se conserva
    # Resultado esperado: Con fibra Existente se eliminan solo los hilos asociados; las etiquetas se eliminan (sin etiqueta, estado de fibra vacío) y la ruta se conserva, según la tabla de RF20.CA10.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_ruta_existente"
    Y selecciono la opción "Detenido desestimado" en el campo "Estado del proyecto"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF20_HILOS_ELIMINADOS"
    Y reconsulto el registro y capturo evidencia "RF20_HILOS_ELIMINADOS"

  @CP20_70 @RF_20
  Escenario: Validar el cambio a Detenido desestimado de un cuadro de empalme sin enlaces
    # Resultado esperado: El estado se guarda sin eliminar rutas ni hilos, porque no hay enlaces.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_sin_enlaces"
    Y selecciono la opción "Detenido desestimado" en el campo "Estado del proyecto"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y reconsulto el registro y capturo evidencia "RF20_detenido_sin_enlaces"

  @CP20_71 @RF_20
  Escenario: Validar que al pasar a Baja se conservan las etiquetas de hilos y quedan disponibles para otros proyectos
    # Resultado esperado: Con Baja las etiquetas se conservan en verde, el estado de fibra queda Existente y los hilos quedan disponibles para otros proyectos (tabla de RF20.CA10).
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_ruta_baja"
    Y selecciono la opción "Baja" en el campo "Estado del proyecto"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y valido en base de datos con la consulta "RF20_ETIQUETAS_CONSERVADAS"

  @CP20_72 @RF_20
  Escenario: Validar que el botón Nuevo enlace abre la ventana de creación de enlace actual
    # Resultado esperado: Se abre la ventana de creación de enlace vigente con el nuevo campo Proveedor de la fibra.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Nuevo enlace"
    Entonces se muestra el formulario "Nuevo enlace"
    Y el campo "Proveedor de la fibra" se muestra como obligatorio

  @CP20_73 @RF_20
  Escenario: Validar que la lupa de Proveedor de la fibra lista solo los proveedores activos
    # Resultado esperado: Se listan los proveedores activos de datanet_db.m_pext_proveedor_fibra.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Nuevo enlace"
    Y abro la búsqueda del campo "Proveedor de la fibra"
    Entonces la ventana emergente muestra únicamente las opciones "WINET, WIN, INTERNEXA, RED CONTINUA, VEMAX, ENTEL, GTD, PIT PERU, TELEFÓNICA, CLARO"
    Y la ventana emergente muestra los mismos registros que la consulta "RF20_PROVEEDORES_ACTIVOS"

  @CP20_74 @RF_20
  Escenario: Validar que un proveedor de fibra inactivado deja de listarse y los enlaces históricos lo conservan
    # Resultado esperado: El proveedor inactivo no aparece para nuevos enlaces y los enlaces anteriores lo mantienen.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Y que existe un proveedor de fibra del dato "rf20_proveedor_inactivo"
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_con_proveedor_inactivo"
    Entonces el campo "Proveedor de la fibra" muestra el valor "PROV QA INACTIVO"
    Cuando presiono el botón "Nuevo enlace"
    Y abro la búsqueda del campo "Proveedor de la fibra"
    Entonces la ventana emergente no contiene las opciones "PROV QA INACTIVO"

  @CP20_75 @RF_20
  Escenario: Validar que no se guarda un nuevo enlace sin Proveedor de la fibra
    # Resultado esperado: No se crea el enlace sin proveedor.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Nuevo enlace"
    Y completo el formulario con los datos "rf20_enlace_sin_proveedor"
    Y guardo el registro
    Entonces el campo "Proveedor de la fibra" se marca como pendiente de completar
    Y el registro no se guarda

  @CP20_76 @RF_20
  Escenario: Validar que al guardar un nuevo enlace se actualizan etiquetas de hilo y estado de fibra y se muestra la ruta en la tabla
    # Resultado esperado: Con el proyecto en HABILITADO el nuevo enlace aparece en la tabla con etiqueta de hilo verde y estado de fibra Existente. Con PREDISEÑO o CONSTRUCCIÓN sería etiqueta roja y Proyectado (tabla de RF20.CA10).
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Nuevo enlace"
    Y completo el formulario con los datos "rf20_nuevo_enlace"
    Y selecciono el hilo destino "Hilo 2" en el cuadro de empalme
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y la columna "Estado de fibra" del nuevo registro muestra "Existente"
    Y valido en base de datos con la consulta "RF20_NUEVO_ENLACE"
    Y reconsulto el registro y capturo evidencia "RF20_nuevo_enlace_tabla"

  @CP20_77 @RF_20
  Escenario: Validar que los enlaces existentes tienen asignado su Código de proyecto
    # Resultado esperado: El diagrama muestra asignado el Código de proyecto B-00318, con el que quedan identificados sus enlaces existentes.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Entonces el campo "Código de proyecto" muestra el valor "B-00318"
    Y reconsulto el registro y capturo evidencia "RF20_codigo_proyecto"

  @CP20_78 @RF_20
  Escenario: Validar que todos los enlaces existentes tienen WINET como proveedor de fibra
    # Resultado esperado: La actualización masiva deja todos los enlaces previos con proveedor WINET (ID 1).
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Entonces valido en base de datos con la consulta "RF20_ENLACES_SIN_WINET"

  @CP20_79 @RF_20
  Escenario: Validar que el botón amarillo Editar enlace mantiene su funcionalidad actual
    # Resultado esperado: El botón amarillo abre la edición de enlace con el comportamiento vigente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Editar enlace"
    Entonces se muestra el formulario "Edición de enlace"
    Y reconsulto el registro y capturo evidencia "RF20_editar_enlace"

  @CP20_80 @RF_20
  Escenario: Validar que al editar el proveedor de un enlace se actualiza en todos los enlaces de la ruta
    # Resultado esperado: Todos los enlaces de la ruta quedan con el proveedor ENTEL.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_ruta_varios_enlaces"
    Y presiono el botón "Editar enlace" de la ruta del dato "rf20_ruta_varios_enlaces"
    Y selecciono en la búsqueda del campo "Proveedor de la fibra" el valor "ENTEL"
    Y guardo el registro
    Entonces el registro se guarda correctamente
    Y la ruta del dato "rf20_ruta_varios_enlaces" muestra el proveedor "ENTEL" en todos sus enlaces
    Y valido en base de datos con la consulta "RF20_PROVEEDOR_RUTA"

  @CP20_81 @RF_20
  Escenario: Validar que el botón Eliminar enlace mantiene su funcionalidad actual
    # Resultado esperado: El botón Eliminar enlace se comporta como en la versión vigente.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Eliminar enlace"
    Entonces se muestra la ventana de confirmación
    Cuando cancelo la operación
    Entonces reconsulto el registro y capturo evidencia "RF20_eliminar_enlace"
