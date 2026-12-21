# language: es
# Generado desde TESTSUIT-WINET-PRY-2026-0020 - Bloque 3- Gestión de rutas de BACKBONE (RF-18 a RF-22)v2.xlsx. No editar a mano: se regenera al automatizar.
Característica: RF-22

  @CP22_108 @RF_22
  Escenario: Validar que Mantenimiento de mufa muestra todas las terminales creadas
    # Resultado esperado: Se listan todas las terminales del módulo.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Entonces la grilla muestra la misma cantidad de registros que la consulta "RF22_TERMINALES"

  @CP22_109 @RF_22
  Escenario: Validar que el campo Proveedor reemplaza a Empresa, es obligatorio y lista solo proveedores activos
    # Resultado esperado: Proveedor sustituye a Empresa, es obligatorio y muestra los proveedores de fibra activos.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando presiono el botón "Nuevo"
    Entonces el campo "Proveedor" se muestra como obligatorio
    Y el campo "Empresa" no se muestra
    Cuando abro la búsqueda del campo "Proveedor"
    Entonces la ventana emergente muestra únicamente las opciones "WINET, WIN, INTERNEXA, RED CONTINUA, VEMAX, ENTEL, GTD, PIT PERU, TELEFÓNICA, CLARO"
    Y la ventana emergente muestra los mismos registros que la consulta "RF20_PROVEEDORES_ACTIVOS"

  @CP22_110 @RF_22
  Escenario: Validar que una mufa con proveedor inactivado conserva su valor y el proveedor no se lista
    # Resultado esperado: El histórico conserva el proveedor inactivo, que no aparece en la lista de selección.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Y que existe un proveedor de fibra del dato "rf22_proveedor_inactivo"
    Cuando doy doble clic en el registro del dato "rf22_mufa_proveedor_inactivo"
    Entonces el campo "Proveedor" muestra el valor "PROV QA INACTIVO"
    Cuando abro la búsqueda del campo "Proveedor"
    Entonces la ventana emergente no contiene las opciones "PROV QA INACTIVO"

  @CP22_111 @RF_22
  Escenario: Validar que no se guarda una mufa sin Proveedor
    # Resultado esperado: No se registra la mufa sin Proveedor.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando presiono el botón "Nuevo"
    Y completo el formulario con los datos "rf22_mufa_sin_proveedor"
    Y guardo el registro
    Entonces el campo "Proveedor" se marca como pendiente de completar
    Y el registro no se guarda

  @CP22_112 @RF_22
  Escenario: Validar que al seleccionar WINET se muestra el formulario actual de WIN
    # Resultado esperado: Con WINET se muestra el formulario que hoy se usa para WIN.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando presiono el botón "Nuevo"
    Y selecciono en la búsqueda del campo "Proveedor" el valor "WINET"
    Entonces se muestra el formulario "WIN"
    Y reconsulto el registro y capturo evidencia "RF22_formulario_winet"

  @CP22_113 @RF_22
  Escenario: Validar que al seleccionar WIN se muestra el formulario actual de WIN EMPRESAS
    # Resultado esperado: Con WIN se muestra el formulario que hoy se usa para WIN EMPRESAS.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando presiono el botón "Nuevo"
    Y selecciono en la búsqueda del campo "Proveedor" el valor "WIN"
    Entonces se muestra el formulario "WIN EMPRESAS"
    Y reconsulto el registro y capturo evidencia "RF22_formulario_win"

  @CP22_114 @RF_22
  Escenario: Validar que al seleccionar ENTEL se muestra el formulario actual de WIN EMPRESAS
    # Resultado esperado: Con ENTEL se muestra el formulario que hoy se usa para WIN EMPRESAS.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando presiono el botón "Nuevo"
    Y selecciono en la búsqueda del campo "Proveedor" el valor "ENTEL"
    Entonces se muestra el formulario "WIN EMPRESAS"
    Y reconsulto el registro y capturo evidencia "RF22_formulario_entel"

  @CP22_115 @RF_22
  Escenario: Validar que la edición de una mufa existente muestra Proveedor en lugar de Empresa
    # Resultado esperado: Las mufas existentes muestran Proveedor con el valor migrado desde Empresa.
    Dado que el usuario de planificación de red ingresa a WincoreH > Sitios > Mantenimiento de mufa
    Cuando doy doble clic en el registro del dato "rf22_mufa_existente"
    Entonces el campo "Proveedor" se muestra
    Y el campo "Empresa" no se muestra
    Y el campo "Proveedor" muestra el valor "WIN"

  @CP22_116 @RF_22
  Escenario: Validar que Unifilar de sitio – diagrama de empalme muestra Proveedor en lugar de Empresa
    # Resultado esperado: En el diagrama de empalme el dato se rotula Proveedor (Proveedor de la fibra) y no Empresa.
    Dado que el usuario de planificación de red ingresa a WincoreH > Unifilar > SITIO: Diagrama de empalme
    Cuando selecciono la opción "VISTA RED BACKBONE" en el botón desplegable "Vista"
    Y presiono el botón "Buscar"
    Y doy doble clic en el registro del dato "rf20_enlace_backbone"
    Y presiono el botón "Nuevo enlace"
    Entonces el campo "Empresa" no se muestra
    Y reconsulto el registro y capturo evidencia "RF22_unifilar_proveedor"
