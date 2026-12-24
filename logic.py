"""
Capa de lógica de negocio: validaciones y reglas del sistema.
La interfaz nunca toca la base de datos directamente; usa esta capa.
"""
import csv
import datetime
import shutil
from pathlib import Path

import database


class ValidationError(Exception):
    """Dato introducido por el usuario no válido."""


# ------------------------------------------------------------- VALIDACIONES
def validar_nombre(nombre):
    nombre = nombre.strip()
    if len(nombre) < 2:
        raise ValidationError("El nombre debe tener al menos 2 caracteres.")
    if len(nombre) > 80:
        raise ValidationError("El nombre no puede superar los 80 caracteres.")
    return nombre


def validar_telefono(telefono):
    """El teléfono es opcional: vacío/None -> None; con texto -> solo dígitos."""
    telefono = (telefono or "").strip().replace(" ", "").replace("-", "")
    if not telefono:
        return None
    if not telefono.isdigit():
        raise ValidationError("El teléfono solo debe contener dígitos.")
    if not (8 <= len(telefono) <= 15):
        raise ValidationError("El teléfono debe tener entre 8 y 15 dígitos.")
    return telefono


def validar_direccion(direccion):
    direccion = direccion.strip()
    if not direccion:
        raise ValidationError("La dirección no puede estar vacía.")
    if len(direccion) > 120:
        raise ValidationError("La dirección no puede superar los 120 caracteres.")
    return direccion


def validar_monto(texto):
    try:
        monto = float(str(texto).replace(",", ".").strip())
    except ValueError:
        raise ValidationError("El monto debe ser un número válido.")
    if monto <= 0:
        raise ValidationError("El monto debe ser mayor que cero.")
    if monto > 1_000_000_000:
        raise ValidationError("El monto es demasiado grande.")
    return round(monto, 2)


def validar_fecha(texto):
    texto = texto.strip()
    try:
        datetime.datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        raise ValidationError("La fecha debe tener el formato AAAA-MM-DD (ej. 2026-12-20).")
    return texto


def validar_concepto(concepto):
    concepto = concepto.strip()
    if not concepto:
        raise ValidationError("El concepto no puede estar vacío.")
    if len(concepto) > 100:
        raise ValidationError("El concepto no puede superar los 100 caracteres.")
    return concepto


ESTADOS_VALIDOS = ("pagado", "pendiente")


def validar_estado(estado):
    if estado not in ESTADOS_VALIDOS:
        raise ValidationError("El estado del pago debe ser 'Pagado' o 'Pendiente'.")
    return estado


def estado_real(pago):
    """Estado visible del pago: un pendiente con fecha pasada es 'vencido'."""
    if pago["estado"] == "pendiente" and pago["fecha"] < fecha_hoy():
        return "vencido"
    return pago["estado"]


def fecha_hoy():
    return datetime.date.today().strftime("%Y-%m-%d")


# -------------------------------------------------------------- CLIENTES
def _sin_duplicados(nombre, telefono, id_actual=None):
    """Comprueba que el nombre y teléfono no pertenezcan a otro cliente.
    El teléfono es opcional: si es None solo se valida el nombre."""
    nombre_low = nombre.lower()
    for fila in database.todos_nombres_y_telefonos():
        if fila["id"] == id_actual:
            continue
        if fila["nombre"].lower() == nombre_low:
            raise ValidationError("Ya existe un cliente con ese nombre.")
        if telefono and fila["telefono"] == telefono:
            raise ValidationError("Ya existe un cliente con ese teléfono.")


def registrar_cliente(nombre, telefono, direccion):
    nombre = validar_nombre(nombre)
    telefono = validar_telefono(telefono)
    direccion = validar_direccion(direccion)
    _sin_duplicados(nombre, telefono)
    database.crear_cliente(nombre, telefono, direccion)


def actualizar_cliente(id_cliente, nombre, telefono, direccion):
    nombre = validar_nombre(nombre)
    telefono = validar_telefono(telefono)
    direccion = validar_direccion(direccion)
    _sin_duplicados(nombre, telefono, id_actual=id_cliente)
    database.actualizar_cliente(id_cliente, nombre, telefono, direccion)


def eliminar_cliente(id_cliente):
    tiene_pagos = bool(database.listar_pagos(id_cliente))
    database.eliminar_cliente(id_cliente)  # elimina sus pagos en cascada
    return tiene_pagos


def buscar_clientes(query):
    query = query.strip()
    if not query:
        return database.listar_clientes()
    return database.buscar_clientes(query)


# ------------------------------------------------------------------ PAGOS
def registrar_pago(id_cliente, monto, fecha, concepto, estado="pagado"):
    monto = validar_monto(monto)
    fecha = validar_fecha(fecha)
    concepto = validar_concepto(concepto)
    estado = validar_estado(estado)
    if not database.obtener_cliente(id_cliente):
        raise ValidationError("Selecciona un cliente válido.")
    database.crear_pago(id_cliente, monto, fecha, concepto, estado)


def actualizar_pago(id_pago, monto, fecha, concepto, estado="pagado"):
    monto = validar_monto(monto)
    fecha = validar_fecha(fecha)
    concepto = validar_concepto(concepto)
    estado = validar_estado(estado)
    if not database.obtener_pago(id_pago):
        raise ValidationError("El pago seleccionado ya no existe.")
    database.actualizar_pago(id_pago, monto, fecha, concepto, estado)


def eliminar_pago(id_pago):
    if not database.obtener_pago(id_pago):
        raise ValidationError("El pago seleccionado ya no existe.")
    database.eliminar_pago(id_pago)


def historial_pagos(id_cliente=None, estado=None, desde=None, hasta=None):
    """Historial de pagos con filtros opcionales."""
    return database.listar_pagos(id_cliente, estado, desde, hasta)


def estadisticas():
    """(total_clientes, cantidad_pagos, total_recibido)."""
    return database.estadisticas()


# ------------------------------------------- PERÍODOS Y ESTADÍSTICAS
def rango_defecto(meses=6):
    """(desde, hasta): primeros días del mes hace 'meses-1' hasta hoy."""
    hoy = datetime.date.today()
    total = hoy.year * 12 + (hoy.month - 1) - (meses - 1)
    ano, mes_cero = divmod(total, 12)
    return datetime.date(ano, mes_cero + 1, 1).isoformat(), hoy.isoformat()


def resumen_actual():
    """Estadísticas reales para las tarjetas del dashboard."""
    return database.resumen_actual()


def datos_periodo(desde, hasta):
    """Datos mensuales reales para los gráficos del dashboard."""
    desde = validar_fecha(desde)
    hasta = validar_fecha(hasta)
    return database.datos_periodo(desde, hasta)


def totales_periodo(desde, hasta):
    """Totales de pagados/pendientes/vencidos de un rango."""
    desde = validar_fecha(desde)
    hasta = validar_fecha(hasta)
    return database.totales_periodo(desde, hasta)


def top_clientes(desde, hasta, limite=10):
    """Clientes con mayores ingresos confirmados en un rango."""
    desde = validar_fecha(desde)
    hasta = validar_fecha(hasta)
    return database.top_clientes(desde, hasta, limite)


def pendientes_listado(desde=None, hasta=None):
    """Pagos pendientes/vencidos del sistema."""
    if desde:
        desde = validar_fecha(desde)
    if hasta:
        hasta = validar_fecha(hasta)
    return database.pendientes_listado(desde, hasta)


# ------------------------------------------------------- INFORMES
def _carpeta_reportes():
    """Crea y devuelve la carpeta 'reportes' junto a la aplicación."""
    ruta = database.DATA_DIR / "reportes"
    ruta.mkdir(exist_ok=True)
    return ruta


def _nombre_archivo(base, extension=""):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    nombre = f"{base}_{stamp}" + (extension or "")
    return _carpeta_reportes() / nombre


def generar_informe(desde=None, hasta=None):
    """Construye el contenido de un informe con datos reales de SQLite."""
    if not desde or not hasta:
        desde, hasta = rango_defecto()
    desde = validar_fecha(desde)
    hasta = validar_fecha(hasta)
    return {
        "desde": desde,
        "hasta": hasta,
        "generado": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "resumen": database.resumen_actual(),
        "periodo": database.totales_periodo(desde, hasta),
        "meses": database.datos_periodo(desde, hasta),
        "top": database.top_clientes(desde, hasta),
        "pendientes": database.pendientes_listado(desde, hasta),
        "ventas": database.resumen_ventas(desde, hasta),
    }


def exportar_informe_csv(informe):
    """Exporta el informe a CSV (una sección por bloque de datos)."""
    ruta = _nombre_archivo("informe_clientes_pagos", ".csv")
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        r = informe["resumen"]
        p = informe["periodo"]
        w.writerow(["INFORME DE CLIENTES Y PAGOS"])
        w.writerow(["Período", informe["desde"], "hasta", informe["hasta"]])
        w.writerow(["Generado", informe["generado"]])
        w.writerow([])
        w.writerow(["RESUMEN GENERAL"])
        w.writerow(["Total de clientes", r["total_clientes"]])
        w.writerow(["Clientes activos (30 días)", r["clientes_activos"]])
        w.writerow(["Ingresos del mes actual (RD$)", f"{r['ingresos_mes']:.2f}"])
        w.writerow(["Pagos del mes actual", r["pagos_mes"]])
        w.writerow(["Pagos pendientes", r["pendientes"]])
        w.writerow(["Monto pendiente (RD$)", f"{r['pendientes_monto']:.2f}"])
        w.writerow(["Pagos vencidos", r["vencidos"]])
        w.writerow(["Total recibido histórico (RD$)", f"{r['total_recibido']:.2f}"])
        w.writerow([])
        w.writerow(["TOTALES DEL PERÍODO"])
        w.writerow(["Pagados", p["n_pagados"], f"{p['total_pagados']:.2f}"])
        w.writerow(["Pendientes", p["n_pendientes"], f"{p['total_pendientes']:.2f}"])
        w.writerow(["Vencidos", p["n_vencidos"]])
        w.writerow([])
        w.writerow(["INGRESOS POR MES"])
        w.writerow(["Mes", "Pagos", "Ingresos (RD$)", "Pendiente (RD$)"])
        for m in informe["meses"]:
            w.writerow([m["mes"], m["cantidad"],
                        f"{m['ingresos']:.2f}", f"{m['pendiente']:.2f}"])
        w.writerow([])
        w.writerow(["TOP CLIENTES"])
        w.writerow(["Cliente", "Pagos confirmados", "Ingresos (RD$)"])
        for t in informe["top"]:
            w.writerow([t["nombre"], t["pagos"], f"{t['total']:.2f}"])
        w.writerow([])
        w.writerow(["PAGOS PENDIENTES / VENCIDOS"])
        w.writerow(["Cliente", "Fecha", "Monto (RD$)", "Concepto", "Estado"])
        for pag in informe["pendientes"]:
            w.writerow([pag["nombre"], pag["fecha"],
                        f"{pag['monto']:.2f}", pag["concepto"],
                        estado_real(pag)])
        w.writerow([])
        w.writerow(["VENTAS DEL PERÍODO (POS)"])
        v = informe.get("ventas", {})
        w.writerow(["Ventas activas", v.get("n_ventas", 0)])
        w.writerow(["Ingresos de ventas (RD$)", f"{v.get('ingresos', 0):.2f}"])
    return str(ruta)


def exportar_informe_txt(informe):
    """Exporta el informe a texto plano con formato legible."""
    ruta = _nombre_archivo("informe_clientes_pagos", ".txt")
    r = informe["resumen"]
    p = informe["periodo"]
    lineas = [
        "INFORME DE CLIENTES Y PAGOS",
        "=" * 50,
        f"Período analizado : {informe['desde']} al {informe['hasta']}",
        f"Generado          : {informe['generado']}",
        "",
        "RESUMEN GENERAL",
        "-" * 50,
        f"Total de clientes................: {r['total_clientes']}",
        f"Clientes activos (últ. 30 días)..: {r['clientes_activos']}",
        f"Ingresos del mes actual..........: RD$ {r['ingresos_mes']:,.2f}",
        f"Pagos del mes actual.............: {r['pagos_mes']}",
        f"Pagos pendientes.................: {r['pendientes']}",
        f"Monto pendiente..................: RD$ {r['pendientes_monto']:,.2f}",
        f"Pagos vencidos...................: {r['vencidos']}",
        f"Total recibido (histórico).......: RD$ {r['total_recibido']:,.2f}",
        "",
        f"TOTALES DEL PERÍODO ({informe['desde']} al {informe['hasta']})",
        "-" * 50,
        f"Pagados     : {p['n_pagados']:>4}  por RD$ {p['total_pagados']:,.2f}",
        f"Pendientes  : {p['n_pendientes']:>4}  por RD$ {p['total_pendientes']:,.2f}",
        f"Vencidos    : {p['n_vencidos']:>4}",
        "",
        "INGRESOS POR MES",
        "-" * 50,
    ]
    for m in informe["meses"]:
        lineas.append(
            f"{m['mes']}  |  pagos: {m['cantidad']:>3}  |  "
            f"ingresos: RD$ {m['ingresos']:>12,.2f}  |  "
            f"pendiente: RD$ {m['pendiente']:>12,.2f}"
        )
    if not informe["meses"]:
        lineas.append("(sin pagos registrados en el período)")
    lineas.append("")
    lineas.append("TOP CLIENTES POR INGRESOS")
    lineas.append("-" * 50)
    for i, t in enumerate(informe["top"], 1):
        lineas.append(
            f"{i:>2}. {t['nombre']:<30} pagos: {t['pagos']:>3}  "
            f"ingresos: RD$ {t['total']:>12,.2f}"
        )
    if not informe["top"]:
        lineas.append("(sin pagos confirmados en el período)")
    lineas.append("")
    lineas.append("PAGOS PENDIENTES / VENCIDOS")
    lineas.append("-" * 50)
    for pag in informe["pendientes"]:
        lineas.append(
            f"{pag['nombre']:<30} {pag['fecha']}  "
            f"RD$ {pag['monto']:>12,.2f}  [{estado_real(pag)}]  {pag['concepto']}"
        )
    if not informe["pendientes"]:
        lineas.append("(sin pagos pendientes)")
    lineas.append("")
    lineas.append("VENTAS DEL PERÍODO (POS)")
    lineas.append("-" * 50)
    v = informe.get("ventas", {})
    lineas.append(f"Ventas activas.............: {v.get('n_ventas', 0)}")
    lineas.append(f"Ingresos de ventas.........: RD$ {v.get('ingresos', 0):,.2f}")
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return str(ruta)


def exportar_clientes_csv(query=""):
    """Exporta la lista de clientes (filtrada por búsqueda opcional) a CSV.

    CSV con BOM para que Excel abra los acentos correctamente.
    Devuelve la ruta del archivo generado.
    """
    ruta = _nombre_archivo("clientes", ".csv")
    clientes = database.buscar_clientes(query) if query else database.listar_clientes()
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Nombre", "Teléfono", "Dirección", "Fecha de registro",
                    "Total pagado (RD$)", "Pagos pendientes (RD$)"])
        for cli in clientes:
            pagos_cli = database.listar_pagos(id_cliente=cli["id"])
            recibido = sum(p["monto"] for p in pagos_cli
                           if p["estado"] == "pagado")
            pendiente = sum(p["monto"] for p in pagos_cli
                            if p["estado"] == "pendiente")
            w.writerow([cli["nombre"], cli["telefono"] or "", cli["direccion"],
                        cli["fecha_registro"], f"{recibido:.2f}",
                        f"{pendiente:.2f}"])
    return str(ruta)


def exportar_historial_csv():
    """Exporta todo el historial de pagos a CSV."""
    ruta = _nombre_archivo("historial_pagos", ".csv")
    pagos = database.listar_pagos()
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ID", "Cliente", "Fecha", "Monto (RD$)", "Concepto", "Estado"])
        for pag in pagos:
            w.writerow([pag["id"], pag["nombre"], pag["fecha"],
                        f"{pag['monto']:.2f}", pag["concepto"], estado_real(pag)])
    return str(ruta)


# ------------------------------------------------------ MANTENIMIENTO
def respaldar_base_de_datos():
    """Copia la base de datos a la carpeta 'respaldos' con fecha."""
    carpeta = database.DATA_DIR / "respaldos"
    carpeta.mkdir(exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    destino = carpeta / f"clientes_pagos_{stamp}.db"
    shutil.copy2(database.DB_PATH, destino)
    return str(destino)


# -------------------------------------------------------- IDENTIDAD
def obtener_identidad():
    """Datos de identidad guardados en la configuración del sistema."""
    return {
        "empresa": database.config_obtener("empresa", "Mi Empresa"),
        "usuario": database.config_obtener("usuario", "Administrador"),
    }


def guardar_identidad(empresa, usuario):
    """Valida y guarda los datos mostrados en la barra lateral."""
    empresa = empresa.strip()
    usuario = usuario.strip()
    if not empresa:
        raise ValidationError("El nombre de la empresa no puede estar vacío.")
    if len(empresa) > 40:
        raise ValidationError("La empresa no puede superar los 40 caracteres.")
    if not usuario:
        raise ValidationError("El nombre del usuario no puede estar vacío.")
    if len(usuario) > 40:
        raise ValidationError("El usuario no puede superar los 40 caracteres.")
    database.config_guardar("empresa", empresa)
    database.config_guardar("usuario", usuario)


# ------------------------------------------------------------ INVENTARIO
def _numero_positivo(texto, campo):
    """Convierte texto a float positivo; error claro si no lo es."""
    try:
        valor = float(str(texto).replace(",", ".").strip())
    except ValueError:
        raise ValidationError(f"{campo}: introduce un número válido.")
    if valor <= 0:
        raise ValidationError(f"{campo}: debe ser mayor que cero.")
    return valor


def _entero_valido(texto, campo, minimo=0):
    """Convierte texto a entero con mínimo permitido."""
    try:
        valor = int(str(texto).strip())
    except ValueError:
        raise ValidationError(f"{campo}: introduce un número entero válido.")
    if valor < minimo:
        raise ValidationError(f"{campo}: debe ser al menos {minimo}.")
    return valor


def validar_producto(nombre, codigo, descripcion, categoria,
                     precio_compra, precio_venta, cantidad, stock_minimo):
    """Valida todos los datos de un producto y devuelve un dict limpio.

    Las reglas de negocio (precios coherentes, cantidades enteras y
    códigos únicos) se aplican aquí; el código único lo verifica además
    la base de datos (columna UNIQUE)."""
    nombre = nombre.strip()
    if len(nombre) < 2:
        raise ValidationError("El nombre del producto debe tener al menos 2 caracteres.")
    if len(nombre) > 80:
        raise ValidationError("El nombre del producto no puede superar los 80 caracteres.")
    codigo = codigo.strip()
    if not codigo:
        raise ValidationError("El código del producto no puede estar vacío.")
    if len(codigo) > 30:
        raise ValidationError("El código no puede superar los 30 caracteres.")
    categoria = categoria.strip() or "General"
    if len(categoria) > 40:
        raise ValidationError("La categoría no puede superar los 40 caracteres.")
    p_compra = _numero_positivo(precio_compra, "El precio de compra")
    p_venta = _numero_positivo(precio_venta, "El precio de venta")
    if p_venta < p_compra:
        raise ValidationError("El precio de venta no puede ser menor que el precio de compra.")
    cant = _entero_valido(cantidad, "La cantidad inicial", minimo=0)
    minimo = _entero_valido(stock_minimo, "El stock mínimo", minimo=0)
    return {
        "nombre": nombre,
        "codigo": codigo,
        "descripcion": descripcion.strip(),
        "categoria": categoria,
        "precio_compra": p_compra,
        "precio_venta": p_venta,
        "cantidad": cant,
        "stock_minimo": minimo,
    }


def validar_movimiento(cantidad):
    """Valida la cantidad de un movimiento de inventario."""
    try:
        valor = int(str(cantidad).strip())
    except ValueError:
        raise ValidationError("La cantidad debe ser un número entero.")
    if valor <= 0:
        raise ValidationError("La cantidad debe ser mayor que cero.")
    return valor


def registrar_producto(nombre, codigo, descripcion, categoria,
                       precio_compra, precio_venta, cantidad, stock_minimo):
    """Valida y crea un producto. Si el código ya existe, el error se
    traduce a un mensaje claro del usuario."""
    datos = validar_producto(nombre, codigo, descripcion, categoria,
                             precio_compra, precio_venta, cantidad, stock_minimo)
    try:
        return database.crear_producto(**datos)
    except database.DuplicateError as e:
        raise ValidationError(str(e)) from e


def actualizar_producto(id_producto, nombre, codigo, descripcion, categoria,
                        precio_compra, precio_venta, stock_minimo):
    """Valida y actualiza un producto (la cantidad no se toca aquí)."""
    datos = validar_producto(nombre, codigo, descripcion, categoria,
                             precio_compra, precio_venta, 0, stock_minimo)
    try:
        return database.actualizar_producto(id_producto, **{
            k: datos[k] for k in ("nombre", "codigo", "descripcion",
                                  "categoria", "precio_compra", "precio_venta")
        }, stock_minimo=datos["stock_minimo"])
    except database.DuplicateError as e:
        raise ValidationError(str(e)) from e


def registrar_entrada(id_producto, nombre, cantidad, descripcion=""):
    """Valida y registra una entrada; suma las existencias automáticamente."""
    n_cant = validar_movimiento(cantidad)
    producto = database.obtener_producto(id_producto)
    if producto is None:
        raise ValidationError("El producto seleccionado no existe.")
    try:
        return database.registrar_entrada(
            id_producto, n_cant,
            f"{nombre}: entrada de {n_cant} uds." +
            (f" ({descripcion.strip()})" if descripcion.strip() else ""))
    except database.DatabaseError as e:
        raise ValidationError(str(e)) from e


def registrar_salida(id_producto, nombre, cantidad, descripcion=""):
    """Valida y registra una salida; resta existencias automáticamente.
    Impide salidas mayores a lo disponible."""
    n_cant = validar_movimiento(cantidad)
    producto = database.obtener_producto(id_producto)
    if producto is None:
        raise ValidationError("El producto seleccionado no existe.")
    if n_cant > producto["cantidad"]:
        raise ValidationError(
            f"No hay suficiente stock de '{producto['nombre']}': "
            f"hay {producto['cantidad']} disponibles y se piden {n_cant}.")
    try:
        return database.registrar_salida(
            id_producto, n_cant,
            f"{nombre}: salida de {n_cant} uds." +
            (f" ({descripcion.strip()})" if descripcion.strip() else ""))
    except database.DatabaseError as e:
        raise ValidationError(str(e)) from e


def eliminar_producto(id_producto):
    """Elimina un producto y su historial de movimientos (con la
    confirmación ya hecha desde la interfaz)."""
    producto = database.obtener_producto(id_producto)
    if producto is None:
        raise ValidationError("El producto seleccionado no existe.")
    try:
        database.eliminar_producto(id_producto)
    except database.DatabaseError as e:
        raise ValidationError(str(e)) from e


def estado_inventario(producto):
    """Clifica el stock de un producto para los badges de la tabla."""
    if producto["cantidad"] == 0:
        return "Agotado"
    if producto["cantidad"] <= producto["stock_minimo"]:
        return "Stock bajo"
    return "Disponible"
# --------------------------------------------------------- PUNTO DE VENTA
METODOS_PAGO = ("efectivo", "transferencia", "tarjeta")
METODOS_PAGO_ES = {"efectivo": "Efectivo",
                   "transferencia": "Transferencia",
                   "tarjeta": "Tarjeta"}
CLIENTE_OCASIONAL = "Cliente ocasional"


def validar_metodo_pago(metodo):
    if metodo not in METODOS_PAGO:
        raise ValidationError("Método de pago no válido: use efectivo, "
                              "transferencia o tarjeta.")
    return metodo


def validar_descuento(texto):
    """Porcentaje de descuento entre 0 y 100."""
    try:
        pct = float(str(texto).replace(",", ".").strip() or 0)
    except ValueError:
        raise ValidationError("El descuento debe ser un porcentaje válido.")
    if not (0 <= pct <= 100):
        raise ValidationError("El descuento debe estar entre 0% y 100%.")
    return round(pct, 2)


def obtener_impuesto_pct():
    """Porcentaje de impuesto configurado (0 por defecto)."""
    texto = database.config_obtener("impuesto_pct", "0")
    try:
        pct = float(str(texto).replace(",", ".").strip() or 0)
    except ValueError:
        pct = 0.0
    if not (0 <= pct <= 100):
        pct = 0.0
    return round(pct, 2)


def calcular_venta(items, descuento_pct, impuesto_pct=0):
    """Calcula líneas, subtotal, descuento, impuesto y total del carrito.

    items: lista de dicts {'producto': fila, 'cantidad': int}.
    """
    if not items:
        raise ValidationError("El carrito está vacío: agregue al menos un producto.")
    lineas = []
    subtotal = 0.0
    for item in items:
        cant = validar_movimiento(item["cantidad"])
        precio = float(item["producto"]["precio_venta"])
        sub_linea = round(precio * cant, 2)
        lineas.append({
            "producto_id": item["producto"]["id"],
            "nombre": item["producto"]["nombre"],
            "cantidad": cant,
            "precio_unitario": precio,
            "subtotal": sub_linea,
        })
        subtotal += sub_linea
    subtotal = round(subtotal, 2)
    if subtotal <= 0:
        raise ValidationError("El total de la venta debe ser mayor que cero.")
    descuento = round(subtotal * descuento_pct / 100, 2)
    neto = round(subtotal - descuento, 2)
    impuesto = round(neto * impuesto_pct / 100, 2)
    total = round(neto + impuesto, 2)
    return {"lineas": lineas, "subtotal": subtotal,
            "descuento": descuento, "impuesto": impuesto, "total": total}


def validar_recibido(total, texto):
    """Monto recibido en efectivo y el cambio correspondiente."""
    try:
        recibido = float(str(texto).replace(",", ".").strip())
    except ValueError:
        raise ValidationError("El monto recibido debe ser un número válido.")
    if recibido <= 0:
        raise ValidationError("El monto recibido debe ser mayor que cero.")
    if recibido + 0.005 < total:
        raise ValidationError(
            f"El monto recibido (RD$ {recibido:,.2f}) es menor que el total "
            f"(RD$ {total:,.2f}).")
    return round(recibido, 2), round(recibido - total, 2)


def confirmar_venta(cliente_id, cliente_nombre, metodo_pago,
                    descuento_pct, items, recibido_texto="", impuesto_pct=None):
    """Valida y registra una venta completa en una sola transacción.

    - cliente_id None -> se usa el nombre indicado (p. ej. 'Cliente ocasional').
    - En efectivo se calcula el cambio; si se recibe menos que el total se
      trata como pago parcial y, con cliente registrado, se genera la cuenta
      por cobrar automáticamente (venta a crédito). Cliente ocasional debe
      pagar completo.
    - El impuesto se toma de la configuración si no se indica.
    - Descuenta el inventario, registra los movimientos de salida y el cobro
      en la caja.
    Devuelve la venta creada (con su factura asignada).
    """
    metodo_pago = validar_metodo_pago(metodo_pago)
    descuento_pct = validar_descuento(descuento_pct)
    if impuesto_pct is None:
        impuesto_pct = obtener_impuesto_pct()
    nombre = cliente_nombre.strip() or CLIENTE_OCASIONAL
    if len(nombre) > 80:
        raise ValidationError("El nombre del cliente no puede superar los 80 caracteres.")
    calculo = calcular_venta(items, descuento_pct, impuesto_pct)
    if metodo_pago == "efectivo":
        try:
            recibido = float(str(recibido_texto).replace(",", ".").strip())
        except ValueError:
            raise ValidationError("El monto recibido debe ser un número válido.")
        if recibido < 0:
            raise ValidationError("El monto recibido no puede ser negativo.")
        recibido = round(recibido, 2)
        if recibido + 0.005 < calculo["total"]:
            if cliente_id is None:
                raise ValidationError(
                    "El pago parcial (venta a crédito) requiere un cliente "
                    "registrado; para el cliente ocasional el pago debe ser completo.")
            cambio = 0.0
        else:
            cambio = round(recibido - calculo["total"], 2)
    else:
        recibido, cambio = calculo["total"], 0.0
    datos_db = [{"producto_id": linea["producto_id"],
                 "cantidad": linea["cantidad"]}
                for linea in calculo["lineas"]]
    try:
        venta = database.crear_venta(cliente_id, nombre, metodo_pago,
                                     calculo["subtotal"], calculo["descuento"],
                                     calculo["total"], recibido, cambio,
                                     datos_db,
                                     impuesto=calculo["impuesto"])
    except database.DatabaseError as e:
        raise ValidationError(str(e)) from e
    return venta


def anular_venta(id_venta, motivo=""):
    """Anula una venta y devuelve las unidades al inventario."""
    try:
        return database.anular_venta(id_venta, motivo)
    except database.DatabaseError as e:
        raise ValidationError(str(e)) from e


def generar_comprobante(id_venta):
    """Escribe el comprobante de una venta en 'reportes' y devuelve la ruta."""
    venta = database.obtener_venta(id_venta)
    if venta is None:
        raise ValidationError("La venta seleccionada no existe.")
    detalles = database.detalle_venta(id_venta)
    empresa = database.config_obtener("empresa", "Mi Empresa")
    ancho = 46
    lineas = [
        empresa.upper(),
        "=" * ancho,
        f"COMPROBANTE DE VENTA {venta['factura']}",
        f"Fecha : {venta['fecha']}   Hora: {venta['hora']}",
        f"Cliente: {venta['cliente_nombre']}",
        f"Método: {METODOS_PAGO_ES.get(venta['metodo_pago'], venta['metodo_pago'])}",
        "-" * ancho,
    ]
    if venta["anulada"]:
        lineas.append("*** VENTA ANULADA ***")
        if venta["motivo_anulacion"]:
            lineas.append(f"Motivo: {venta['motivo_anulacion']}")
    for det in detalles:
        lineas.append(
            f"{det['nombre'][:26]:<26} {det['cantidad']:>3} x "
            f"RD$ {det['precio_unitario']:>9,.2f} = RD$ {det['subtotal']:>10,.2f}")
    lineas.append("-" * ancho)
    lineas.append(f"{'Subtotal':<{ancho - 12}}RD$ {venta['subtotal']:>10,.2f}")
    if venta["descuento"]:
        lineas.append(f"{'Descuento':<{ancho - 12}}RD$ {venta['descuento']:>10,.2f}")
    if venta["impuesto"]:
        lineas.append(f"{'Impuesto':<{ancho - 12}}RD$ {venta['impuesto']:>10,.2f}")
    lineas.append(f"{'TOTAL':<{ancho - 12}}RD$ {venta['total']:>10,.2f}")
    if venta["metodo_pago"] == "efectivo":
        lineas.append(f"{'Recibido':<{ancho - 12}}RD$ {venta['monto_recibido']:>10,.2f}")
        lineas.append(f"{'Cambio':<{ancho - 12}}RD$ {venta['cambio']:>10,.2f}")
        pendiente = round(venta["total"] - venta["monto_recibido"], 2)
        if pendiente > 0:
            lineas.append(f"{'Pendiente (crédito)':<{ancho - 12}}"
                          f"RD$ {pendiente:>10,.2f}")
            lineas.append("Quedará como cuenta por cobrar del cliente.")
    lineas.append("=" * ancho)
    lineas.append("¡Gracias por su compra!")
    ruta = _nombre_archivo(f"comprobante_{venta['factura']}", ".txt")
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return str(ruta)


def imprimir_comprobante(id_venta):
    """Genera el comprobante y lo envía a la impresora predeterminada.

    'os.startfile(ruta, \"print\")' es específico de Windows; si el sistema
    no lo soporta se lanza un error claro y el archivo queda generado.
    """
    import os
    ruta = generar_comprobante(id_venta)
    try:
        os.startfile(ruta, "print")
    except AttributeError:
        raise ValidationError(
            "Impresión no disponible en este sistema, pero el comprobante "
            f"se generó en: {ruta}")
    except OSError as e:
        raise ValidationError(
            f"No se pudo enviar a la impresora ({e}), pero el comprobante "
            f"se generó en: {ruta}")
    return ruta