# language: es
# Generado desde TESTSUIT-WINET-PRY-2026-0020 - Bloque 3- Gestión de rutas de BACKBONE (RF-18 a RF-22)v2.xlsx. No editar a mano: se regenera al automatizar.
Característica: RF-21

  @CP21_82 @RF_21
  Escenario: Validar que el botón Edición Cartográfica abre la ventana con mapa y recorrido de un registro PROYECTO WIN
    # Resultado esperado: Se abre la ventana con el mapa del recorrido de enlaces, sin cambios en su comportamiento actual.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Entonces se muestra el formulario "Edición Cartográfica"
    Y reconsulto el registro y capturo evidencia "RF21_mapa_recorrido"

  @CP21_83 @RF_21
  Escenario: Validar que la ventana Edición Cartográfica muestra 6 botones
    # Resultado esperado: Se muestran los 6 botones del Mockup RF21-02: Cancelar, Grabar Edición, Limpiar todo, Mostrar Ocultos, Fusionar ruta y Dividir ruta.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Entonces se muestran los botones "Cancelar, Grabar Edición, Limpiar todo, Mostrar Ocultos, Fusionar ruta, Dividir ruta" en el panel

  @CP21_84 @RF_21
  Escenario: Validar que el panel de recorrido agrupa enlaces por ruta en nivel 1 y nivel 2
    # Resultado esperado: Cada ruta se muestra en nivel 1 con su código y el botón Mostrar/Ocultar la fibra; dentro, cada enlace se muestra en nivel 2 con su botón de selección, Terminal de inicio, Capacidad de cable, Terminal de fin y Proveedor de la fibra.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Entonces valido en base de datos con la consulta "RF21_RUTAS_ENLACES"
    Y reconsulto el registro y capturo evidencia "RF21_panel_niveles"

  @CP21_85 @RF_21
  Escenario: Validar que Fusionar ruta muestra el panel derecho con casillas en nivel 1 y botones Cancelar y Fusionar ruta
    # Resultado esperado: Se muestra el panel con casillas por ruta y el botón Fusionar ruta deshabilitado hasta elegir rutas.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Entonces se muestran los botones "Cancelar, Fusionar ruta" en el panel
    Y el botón "Fusionar ruta" del panel está deshabilitado

  @CP21_86 @RF_21
  Escenario: Validar que Fusionar ruta se habilita solo con al menos dos rutas seleccionadas
    # Resultado esperado: Con una ruta el botón sigue deshabilitado; con dos se habilita.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Entonces el botón "Fusionar ruta" del panel está deshabilitado
    Cuando selecciono "POR_DEFINIR"
    Entonces el botón "Fusionar ruta" del panel está habilitado

  @CP21_87 @RF_21
  Escenario: Validar que Cancelar del panel de fusión desactiva el botón principal
    # Resultado esperado: El panel se cierra y el botón Fusionar ruta superior queda desactivado.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_cuadro_empalme"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y presiono el botón "Cancelar" del panel
    Entonces reconsulto el registro y capturo evidencia "RF21_cancelar_panel_fusion"

  @CP21_88 @RF_21
  Escenario: Validar que cancelar la confirmación de fusión conserva la selección y no fusiona
    # Resultado esperado: La confirmación se cierra, la selección se mantiene y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_fusionables"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Entonces se muestra la ventana de confirmación
    Y valido que se muestra el mensaje "¿Está seguro de fusionar las rutas seleccionadas? Esta acción unificará las rutas en una sola. ¿Desea continuar?"
    Cuando cancelo la operación
    Entonces el botón "Fusionar ruta" del panel está habilitado
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_89 @RF_21
  Escenario: Validar que no se fusionan rutas con enlaces asociados a otros proyectos
    # Resultado esperado: Se muestra la advertencia de RF21.CA13 con Ruta, nombre y código de proyecto; no se fusiona (Escenario 1: rutas 1 y B).
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_compartida"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "No es posible fusionar las rutas. Las siguientes rutas tienen enlaces asociados a otros proyectos"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_90 @RF_21
  Escenario: Validar la fusión de rutas continuas del mismo proyecto con igual fibra, capacidad y proveedor
    # Resultado esperado: Las rutas (Escenario 2: B y C) quedan como una sola ruta, sin cambios en los hilos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_fusionables"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "Las rutas se fusionaron correctamente."
    Y valido en base de datos con la consulta "RF21_RUTA_FUSIONADA"
    Y reconsulto el registro y capturo evidencia "RF21_ruta_fusionada"

  @CP21_91 @RF_21
  Escenario: Validar que no se fusionan rutas que no son continuas entre sí
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_no_continuas"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "No es posible fusionar las rutas. Las rutas seleccionadas no son continuas entre sí. Seleccione rutas que permitan conformar un recorrido continuo para realizar la fusión."
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_92 @RF_21
  Escenario: Validar que no se fusionan rutas con diferentes estados de fibra
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_distinta_fibra"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "No es posible fusionar las rutas. Las rutas seleccionadas tienen diferentes estados de fibra. Seleccione rutas que tengan el mismo estado de fibra: todas en estado ‘Existente’ o todas en estado ‘Proyectado’"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_93 @RF_21
  Escenario: Validar que no se fusionan rutas con diferentes capacidades de cable
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_distinta_capacidad"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "No es posible fusionar las rutas. Las rutas seleccionadas tienen diferentes capacidades de cable. Seleccione rutas con la misma capacidad (96H, 48H u otra)"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_94 @RF_21
  Escenario: Validar que no se fusionan rutas de diferentes proveedores de fibra
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_distinto_proveedor"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "No es posible fusionar las rutas. Las rutas tienen diferentes proveedores de fibra. Seleccione rutas del mismo proveedor"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_95 @RF_21
  Escenario: Validar que no se fusionan enlaces no consecutivos o sin terminal común
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_enlaces_sin_terminal_comun"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "Las rutas seleccionadas no son continuas entre sí. Seleccione rutas que permitan conformar un recorrido continuo para realizar la fusión"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_96 @RF_21
  Escenario: Validar que no se fusiona cuando el punto de conexión es una mufa intermedia de una ruta ya fusionada
    # Resultado esperado: Se impide la fusión con el mensaje indicado y las rutas no cambian.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_mufa_intermedia"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "Las rutas seleccionadas no son continuas entre sí. Seleccione rutas que permitan conformar un recorrido continuo para realizar la fusión"
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_97 @RF_21
  Escenario: Validar que se amplía una ruta fusionada con un enlace que comparte un terminal extremo
    # Resultado esperado: La ruta fusionada incorpora el nuevo enlace al cumplir capacidad y proveedor.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ampliar_ruta_fusionada"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Fusionar ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Fusionar ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "Las rutas se fusionaron correctamente."
    Y valido en base de datos con la consulta "RF21_RUTA_FUSIONADA"

  @CP21_98 @RF_21
  Escenario: Validar que Dividir ruta muestra el panel con casillas en nivel 2 y deshabilita rutas de un solo enlace
    # Resultado esperado: Las casillas de enlaces se muestran; las rutas con un solo enlace tienen la casilla deshabilitada.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_para_dividir"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Entonces se muestran los botones "Cancelar, Dividir ruta" en el panel
    Y el botón "Dividir ruta" del panel está deshabilitado
    Y reconsulto el registro y capturo evidencia "RF21_casillas_division"

  @CP21_99 @RF_21
  Escenario: Validar que al marcar un enlace de una ruta se deshabilitan las casillas de las demás rutas
    # Resultado esperado: Solo quedan disponibles los enlaces de la ruta elegida; con dos casillas se habilita Dividir ruta.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_para_dividir"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "POR_DEFINIR"
    Entonces reconsulto el registro y capturo evidencia "RF21_otras_rutas_deshabilitadas"
    Cuando selecciono "POR_DEFINIR"
    Entonces el botón "Dividir ruta" del panel está habilitado

  @CP21_100 @RF_21
  Escenario: Validar que cancelar la confirmación de división conserva la selección y no divide
    # Resultado esperado: La confirmación se cierra, la selección se conserva y la ruta no se divide.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_para_dividir"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Dividir ruta" del panel
    Entonces se muestra la ventana de confirmación
    Y valido que se muestra el mensaje "¿Está seguro de dividir la ruta? Los enlaces seleccionados conformarán una nueva ruta y se les asignará un nuevo código de ruta."
    Cuando cancelo la operación
    Entonces el botón "Dividir ruta" del panel está habilitado
    Y valido en base de datos con la consulta "RF21_RUTAS_SIN_CAMBIO"

  @CP21_101 @RF_21
  Escenario: Validar que la confirmación de división informa la ruta y los proyectos asociados
    # Resultado esperado: La confirmación muestra "La ruta [ID Ruta] se encuentra asociada a otros proyectos", el código y nombre de cada proyecto y "Al confirmar la división, los cambios se aplicarán en todos los proyectos involucrados. ¿Desea continuar?".
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_compartida"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Dividir ruta" del panel
    Entonces se muestra la ventana de confirmación
    Y valido que se muestra el mensaje "se encuentra asociada a otros proyectos"
    Y reconsulto el registro y capturo evidencia "RF21_confirmacion_proyectos_asociados"

  @CP21_102 @RF_21
  Escenario: Validar que la división de una ruta compartida actualiza los códigos de ruta en todos los proyectos
    # Resultado esperado: La división se replica en los demás proyectos (escenarios 1 a 3) y cada enlace queda con su nueva ruta.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_compartida"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Dividir ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "La división de las rutas se realizó correctamente."
    Y valido en base de datos con la consulta "RF21_DIVISION_OTROS_PROYECTOS"

  @CP21_103 @RF_21
  Escenario: Validar que la división de una ruta sin otros proyectos solo afecta el proyecto actual
    # Resultado esperado: La división se ejecuta únicamente en el proyecto actual.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_rutas_para_dividir"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "POR_DEFINIR"
    Y presiono el botón "Dividir ruta" del panel
    Entonces se muestra la ventana de confirmación
    Cuando confirmo la operación
    Entonces valido que se muestra el mensaje "La división de las rutas se realizó correctamente."

  @CP21_104 @RF_21
  Escenario: Validar que dividir la ruta E1–E5 seleccionando E1, E3 y E5 genera 5 rutas
    # Resultado esperado: Resultado E1 / E2 / E3 / E4 / E5: 5 rutas con códigos únicos y distintos al original; los enlaces conservan sus códigos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_cinco_enlaces"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "E1, E3 y E5"
    Y presiono el botón "Dividir ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "La división de las rutas se realizó correctamente."
    Y valido en base de datos con la consulta "RF21_DIVISION_E1_E3_E5"
    Y reconsulto el registro y capturo evidencia "RF21_division_e1_e3_e5"

  @CP21_105 @RF_21
  Escenario: Validar que dividir la ruta E1–E5 seleccionando E2 y E3 genera 3 rutas
    # Resultado esperado: Resultado E1 / E2 – E3 / E4 – E5: 3 rutas con códigos únicos y distintos al original; los enlaces conservan sus códigos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_cinco_enlaces"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "E2 y E3"
    Y presiono el botón "Dividir ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "La división de las rutas se realizó correctamente."
    Y valido en base de datos con la consulta "RF21_DIVISION_E2_E3"
    Y reconsulto el registro y capturo evidencia "RF21_division_e2_e3"

  @CP21_106 @RF_21
  Escenario: Validar que dividir la ruta E1–E5 seleccionando E2 y E4 genera 5 rutas
    # Resultado esperado: Resultado E1 / E2 / E3 / E4 / E5: 5 rutas con códigos únicos y distintos al original; los enlaces conservan sus códigos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_cinco_enlaces"
    Y presiono el botón "Edición Cartográfica"
    Cuando presiono el botón "Dividir ruta"
    Y selecciono "E2 y E4"
    Y presiono el botón "Dividir ruta" del panel
    Y confirmo la operación
    Entonces valido que se muestra el mensaje "La división de las rutas se realizó correctamente."
    Y valido en base de datos con la consulta "RF21_DIVISION_E2_E4"
    Y reconsulto el registro y capturo evidencia "RF21_division_e2_e4"

  @CP21_107 @RF_21
  Escenario: Validar que las rutas generadas por la división tienen códigos únicos y distintos al original
    # Resultado esperado: Ningún enlace dividido conserva el código de la ruta original y los códigos nuevos son numéricos y no se repiten.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y doy doble clic en el registro del dato "rf21_ruta_cinco_enlaces"
    Y presiono el botón "Edición Cartográfica"
    Entonces valido en base de datos con la consulta "RF21_CODIGO_ORIGINAL_NO_REUTILIZADO"
