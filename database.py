"""
Capa de datos: gestiona la base de datos SQLite del sistema.
Crea la base de datos automáticamente si no existe y provee
las operaciones CRUD para clientes y pagos.
"""
import datetime
import os
import sqlite3
import sys
from pathlib import Path


def _app_data_dir():
    """Carpeta persistente para los datos del sistema.

    En desarrollo se usa la carpeta del código; cuando la aplicación
    está empaquetada (PyInstaller/onefile) se usa %LOCALAPPDATA% para
    que los datos no se pierdan al cerrar el programa ni requieran
    permisos de administrador.
    """
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "ControlDeClientesYPagos"
        base.mkdir(parents=True, exist_ok=True)
        return base
    return Path(__file__).resolve().parent


DATA_DIR = _app_data_dir()
DB_PATH = DATA_DIR / "clientes_pagos.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    telefono      TEXT UNIQUE,
    direccion     TEXT NOT NULL,
    fecha_registro TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pagos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL
               REFERENCES clientes(id) ON DELETE CASCADE,
    monto      REAL NOT NULL CHECK (monto > 0),
    fecha      TEXT NOT NULL,
    concepto   TEXT NOT NULL,
    estado     TEXT NOT NULL DEFAULT 'pagado'
               CHECK (estado IN ('pagado', 'pendiente'))
);

CREATE TABLE IF NOT EXISTS configuracion (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS productos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre         TEXT NOT NULL,
    codigo         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    descripcion    TEXT NOT NULL DEFAULT '',
    categoria      TEXT NOT NULL DEFAULT 'General',
    precio_compra  REAL NOT NULL CHECK (precio_compra > 0),
    precio_venta   REAL NOT NULL CHECK (precio_venta > 0),
    cantidad       INTEGER NOT NULL DEFAULT 0 CHECK (cantidad >= 0),
    stock_minimo   INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0),
    fecha_registro TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS movimientos_inventario (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL
                REFERENCES productos(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida')),
    cantidad    INTEGER NOT NULL CHECK (cantidad > 0),
    fecha       TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_pagos_cliente ON pagos(cliente_id);
CREATE INDEX IF NOT EXISTS idx_pagos_fecha ON pagos(fecha);
CREATE INDEX IF NOT EXISTS idx_clientes_nombre ON clientes(nombre);
CREATE INDEX IF NOT EXISTS idx_clientes_telefono ON clientes(telefono);
CREATE INDEX IF NOT EXISTS idx_productos_nombre ON productos(nombre);
CREATE INDEX IF NOT EXISTS idx_productos_categoria ON productos(categoria);
CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos_inventario(producto_id);

CREATE TABLE IF NOT EXISTS ventas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    factura         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    cliente_id      INTEGER REFERENCES clientes(id) ON DELETE SET NULL,
    cliente_nombre  TEXT NOT NULL,
    metodo_pago     TEXT NOT NULL CHECK (metodo_pago IN
                    ('efectivo', 'transferencia', 'tarjeta')),
    subtotal        REAL NOT NULL CHECK (subtotal > 0),
    descuento       REAL NOT NULL DEFAULT 0 CHECK (descuento >= 0),
    impuesto        REAL NOT NULL DEFAULT 0 CHECK (impuesto >= 0),
    total           REAL NOT NULL CHECK (total > 0),
    monto_recibido  REAL NOT NULL DEFAULT 0 CHECK (monto_recibido >= 0),
    cambio          REAL NOT NULL DEFAULT 0 CHECK (cambio >= 0),
    fecha           TEXT NOT NULL,
    hora            TEXT NOT NULL,
    anulada         INTEGER NOT NULL DEFAULT 0 CHECK (anulada IN (0, 1)),
    motivo_anulacion TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS venta_detalles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id        INTEGER NOT NULL
                    REFERENCES ventas(id) ON DELETE CASCADE,
    producto_id     INTEGER NOT NULL
                    REFERENCES productos(id) ON DELETE CASCADE,
    cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario REAL NOT NULL CHECK (precio_unitario > 0),
    subtotal        REAL NOT NULL CHECK (subtotal > 0)
);

CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha);
CREATE INDEX IF NOT EXISTS idx_ventas_cliente ON ventas(cliente_id);
CREATE INDEX IF NOT EXISTS idx_ventas_factura ON ventas(factura);
CREATE INDEX IF NOT EXISTS idx_venta_detalles_venta ON venta_detalles(venta_id);
CREATE INDEX IF NOT EXISTS idx_venta_detalles_producto ON venta_detalles(producto_id);

CREATE TABLE IF NOT EXISTS caja (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    venta_id    INTEGER REFERENCES ventas(id) ON DELETE SET NULL,
    pago_id     INTEGER REFERENCES pagos(id) ON DELETE SET NULL,
    fecha       TEXT NOT NULL,
    hora        TEXT NOT NULL,
    metodo_pago TEXT NOT NULL CHECK (metodo_pago IN
                ('efectivo', 'transferencia', 'tarjeta')),
    monto       REAL NOT NULL CHECK (monto > 0),
    origen      TEXT NOT NULL DEFAULT 'venta' CHECK (origen IN
                ('venta', 'pago')),
    detalle     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_caja_fecha ON caja(fecha);
CREATE INDEX IF NOT EXISTS idx_caja_metodo ON caja(metodo_pago);

CREATE TABLE IF NOT EXISTS cierres_caja (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha              TEXT NOT NULL UNIQUE,
    ingresos_totales   REAL NOT NULL CHECK (ingresos_totales >= 0),
    efectivo_esperado  REAL NOT NULL CHECK (efectivo_esperado >= 0),
    transferencia      REAL NOT NULL CHECK (transferencia >= 0),
    tarjeta            REAL NOT NULL CHECK (tarjeta >= 0),
    efectivo_contado   REAL NOT NULL CHECK (efectivo_contado >= 0),
    diferencia         REAL NOT NULL,
    movimientos        INTEGER NOT NULL CHECK (movimientos >= 0),
    usuario            TEXT NOT NULL,
    cerrado_en         TEXT NOT NULL
);
"""

# Valores por defecto de la configuración del sistema
_CONFIG_DEFECTOS = {
    "empresa": "Mi Empresa",
    "usuario": "Administrador",
    "impuesto_pct": "0",
    "region": "es_DO",
}


class DatabaseError(Exception):
    """Error general de la base de datos."""


class DuplicateError(DatabaseError):
    """Se intentó guardar un registro duplicado."""


def conectar():
    """Abre una conexión con claves foreign keys activadas."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_bd():
    """Crea las tablas si la base de datos no existe y migra versiones anteriores."""
    try:
        with conectar() as conn:
            conn.executescript(_SCHEMA)
            _migrar_clientes(conn)
            _migrar_pagos(conn)
            _migrar_ventas(conn)
            _migrar_caja(conn)
            _semillar_configuracion(conn)
            conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"No se pudo crear la base de datos: {e}") from e


def _migrar_clientes(conn):
    """Hace el teléfono opcional en bases creadas con versiones anteriores."""
    filas = conn.execute("PRAGMA table_info(clientes)").fetchall()
    not_null = any(f["notnull"] and f["name"] == "telefono" for f in filas)
    if not not_null:
        return
    conn.executescript("""
        PRAGMA foreign_keys = OFF;
        CREATE TABLE clientes_new (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre        TEXT NOT NULL UNIQUE COLLATE NOCASE,
            telefono      TEXT UNIQUE,
            direccion     TEXT NOT NULL,
            fecha_registro TEXT NOT NULL DEFAULT (date('now', 'localtime'))
        );
        INSERT INTO clientes_new (id, nombre, telefono, direccion, fecha_registro)
            SELECT id, nombre, NULLIF(telefono, ''), direccion, fecha_registro FROM clientes;
        DROP TABLE clientes;
        ALTER TABLE clientes_new RENAME TO clientes;
        CREATE INDEX IF NOT EXISTS idx_clientes_nombre ON clientes(nombre);
        CREATE INDEX IF NOT EXISTS idx_clientes_telefono ON clientes(telefono);
        PRAGMA foreign_keys = ON;
    """)


def _migrar_pagos(conn):
    """Añade la columna 'estado' a bases de datos creadas con versiones anteriores."""
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(pagos)")}
    if "estado" not in columnas:
        conn.execute(
            "ALTER TABLE pagos ADD COLUMN estado TEXT NOT NULL DEFAULT 'pagado'"
        )


def _migrar_ventas(conn):
    """Añade la columna 'impuesto' a bases creadas con versiones anteriores."""
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(ventas)")}
    if "impuesto" not in columnas:
        conn.execute(
            "ALTER TABLE ventas ADD COLUMN impuesto REAL NOT NULL DEFAULT 0"
        )


def _migrar_caja(conn):
    """Mantiene la caja sincronizada y normaliza el importe neto de las ventas."""
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(caja)")}
    if "pago_id" not in columnas:
        conn.execute(
            "ALTER TABLE caja ADD COLUMN pago_id INTEGER "
            "REFERENCES pagos(id) ON DELETE SET NULL"
        )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_caja_pago ON caja(pago_id)")
    conn.execute(
        "UPDATE caja SET monto = ROUND((SELECT v.monto_recibido - v.cambio "
        "FROM ventas v WHERE v.id = caja.venta_id), 2) "
        "WHERE origen = 'venta' AND venta_id IS NOT NULL AND EXISTS "
        "(SELECT 1 FROM ventas v WHERE v.id = caja.venta_id)"
    )


def _semillar_configuracion(conn):
    """Garantiza que existan los valores de configuración por defecto."""
    for clave, valor in _CONFIG_DEFECTOS.items():
        conn.execute(
            "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?, ?)",
            (clave, valor),
        )


def config_obtener(clave, defecto=""):
    """Lee un valor de la tabla de configuración."""
    conn = conectar()
    try:
        fila = conn.execute(
            "SELECT valor FROM configuracion WHERE clave = ?", (clave,)
        ).fetchone()
        return fila["valor"] if fila else defecto
    finally:
        conn.close()


def config_guardar_varias(valores):
    conn = conectar()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for clave, valor in valores.items():
            conn.execute(
                "INSERT INTO configuracion (clave, valor) VALUES (?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
                (clave, valor),
            )
        conn.commit()
    except sqlite3.Error as e:
        conn.rollback()
        raise DatabaseError(f"Error al guardar la configuración: {e}") from e
    finally:
        conn.close()


def config_guardar(clave, valor):
    """Guarda (o crea) un valor en la tabla de configuración."""
    config_guardar_varias({clave: valor})


# ---------------------------------------------------------------- CLIENTES
def listar_clientes():
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, nombre, telefono, direccion, fecha_registro "
            "FROM clientes ORDER BY nombre COLLATE NOCASE"
        ).fetchall()
    finally:
        conn.close()


def buscar_clientes(query):
    """Busca clientes cuyo nombre o teléfono contengan el texto."""
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, nombre, telefono, direccion, fecha_registro "
            "FROM clientes "
            "WHERE nombre LIKE ? OR telefono LIKE ? "
            "ORDER BY nombre COLLATE NOCASE",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
    finally:
        conn.close()


def obtener_cliente(id_cliente):
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, nombre, telefono, direccion, fecha_registro "
            "FROM clientes WHERE id = ?",
            (id_cliente,),
        ).fetchone()
    finally:
        conn.close()


def todos_nombres_y_telefonos():
    """(id, nombre, telefono) de todos los clientes, para validar duplicados."""
    conn = conectar()
    try:
        return conn.execute("SELECT id, nombre, telefono FROM clientes").fetchall()
    finally:
        conn.close()


def crear_cliente(nombre, telefono, direccion):
    conn = conectar()
    try:
        conn.execute(
            "INSERT INTO clientes (nombre, telefono, direccion) VALUES (?, ?, ?)",
            (nombre, telefono, direccion),
        )
        conn.commit()
    except sqlite3.IntegrityError as e:
        raise DuplicateError(
            "Ya existe un cliente con ese nombre o ese teléfono."
        ) from e
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al guardar el cliente: {e}") from e
    finally:
        conn.close()


def actualizar_cliente(id_cliente, nombre, telefono, direccion):
    conn = conectar()
    try:
        conn.execute(
            "UPDATE clientes SET nombre = ?, telefono = ?, direccion = ? "
            "WHERE id = ?",
            (nombre, telefono, direccion, id_cliente),
        )
        conn.commit()
    except sqlite3.IntegrityError as e:
        raise DuplicateError(
            "Ya existe otro cliente con ese nombre o ese teléfono."
        ) from e
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al actualizar el cliente: {e}") from e
    finally:
        conn.close()


def eliminar_cliente(id_cliente):
    """Elimina el cliente y sus pagos (ON DELETE CASCADE)."""
    conn = conectar()
    try:
        conn.execute("DELETE FROM clientes WHERE id = ?", (id_cliente,))
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al eliminar el cliente: {e}") from e
    finally:
        conn.close()


# ------------------------------------------------------------------ PAGOS
def listar_pagos(id_cliente=None, estado=None, desde=None, hasta=None):
    """Historial de pagos con filtros opcionales.

    - id_cliente: solo pagos de ese cliente.
    - estado: 'pagado' | 'pendiente' | 'vencido' (pendientes con fecha pasada).
    - desde/hasta: rango de fechas (AAAA-MM-DD, inclusivo).
    """
    conn = conectar()
    try:
        sql = (
            "SELECT p.id, p.cliente_id, c.nombre, p.monto, p.fecha, p.concepto, p.estado "
            "FROM pagos p JOIN clientes c ON c.id = p.cliente_id WHERE 1=1"
        )
        params = []
        if id_cliente is not None:
            sql += " AND p.cliente_id = ?"
            params.append(id_cliente)
        if estado == "vencido":
            sql += " AND p.estado = 'pendiente' AND p.fecha < date('now', 'localtime')"
        elif estado in ("pagado", "pendiente"):
            sql += " AND p.estado = ?"
            params.append(estado)
        if desde:
            sql += " AND p.fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND p.fecha <= ?"
            params.append(hasta)
        sql += " ORDER BY p.fecha DESC, p.id DESC"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def obtener_pago(id_pago):
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, cliente_id, monto, fecha, concepto, estado "
            "FROM pagos WHERE id = ?",
            (id_pago,),
        ).fetchone()
    finally:
        conn.close()


def crear_pago(id_cliente, monto, fecha, concepto, estado="pagado"):
    conn = conectar()
    try:
        cursor = conn.execute(
            "INSERT INTO pagos (cliente_id, monto, fecha, concepto, estado) "
            "VALUES (?, ?, ?, ?, ?)",
            (id_cliente, monto, fecha, concepto, estado),
        )
        # Un pago cobrado entra a la CAJA con su método efectivo por defecto.
        if estado == "pagado":
            conn.execute(
                "INSERT INTO caja (venta_id, pago_id, fecha, hora, metodo_pago, monto, "
                "origen, detalle) VALUES (NULL, ?, ?, '00:00:00', 'efectivo', ?, "
                "'pago', ?)",
                (cursor.lastrowid, fecha, monto, concepto),
            )
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al registrar el pago: {e}") from e
    finally:
        conn.close()


def actualizar_pago(id_pago, monto, fecha, concepto, estado="pagado"):
    conn = conectar()
    try:
        antes = conn.execute(
            "SELECT estado FROM pagos WHERE id = ?", (id_pago,)
        ).fetchone()
        conn.execute(
            "UPDATE pagos SET monto = ?, fecha = ?, concepto = ?, estado = ? WHERE id = ?",
            (monto, fecha, concepto, estado, id_pago),
        )
        if antes and antes["estado"] == "pagado" and estado == "pendiente":
            conn.execute("DELETE FROM caja WHERE pago_id = ?", (id_pago,))
        elif antes and antes["estado"] == "pendiente" and estado == "pagado":
            import datetime
            conn.execute("DELETE FROM caja WHERE pago_id = ?", (id_pago,))
            conn.execute(
                "INSERT INTO caja (venta_id, pago_id, fecha, hora, metodo_pago, monto, "
                "origen, detalle) VALUES (NULL, ?, ?, ?, 'efectivo', ?, "
                "'pago', ?)",
                (id_pago, fecha, datetime.datetime.now().strftime("%H:%M:%S"),
                 monto, concepto),
            )
        elif antes and antes["estado"] == "pagado" and estado == "pagado":
            conn.execute(
                "UPDATE caja SET fecha = ?, monto = ?, detalle = ? "
                "WHERE pago_id = ?",
                (fecha, monto, concepto, id_pago),
            )
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al actualizar el pago: {e}") from e
    finally:
        conn.close()


def eliminar_pago(id_pago):
    conn = conectar()
    try:
        conn.execute("DELETE FROM caja WHERE pago_id = ?", (id_pago,))
        conn.execute("DELETE FROM pagos WHERE id = ?", (id_pago,))
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al eliminar el pago: {e}") from e
    finally:
        conn.close()


# ------------------------------------------------------------- ESTADÍSTICAS
def estadisticas():
    """(total_clientes, total_pagos, suma_montos_pagos)."""
    conn = conectar()
    try:
        row = conn.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM clientes) AS clientes, "
            "COUNT(*) AS pagos, "
            "COALESCE(SUM(monto), 0) AS total "
            "FROM pagos"
        ).fetchone()
        return row["clientes"], row["pagos"], row["total"]
    finally:
        conn.close()


def resumen_actual():
    """Estadísticas del dashboard con datos reales de SQLite.

    Incluye: total de clientes, clientes activos (con pagos en los
    últimos 30 días), ingresos del mes actual, pagos pendientes y
    vencidos, y totales históricos.
    """
    hoy = datetime.date.today().isoformat()
    mes_actual = hoy[:7]
    limite_30 = (datetime.date.today() - datetime.timedelta(days=30)).isoformat()
    conn = conectar()
    try:
        row = conn.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM clientes) AS total_clientes, "
            "(SELECT COUNT(DISTINCT cliente_id) FROM pagos WHERE fecha >= ?) "
            "  AS clientes_activos, "
            "(SELECT COALESCE(SUM(monto), 0) FROM pagos "
            "  WHERE estado = 'pagado' AND strftime('%Y-%m', fecha) = ?) "
            "  AS ingresos_mes, "
            "(SELECT COUNT(*) FROM pagos "
            "  WHERE estado = 'pagado' AND strftime('%Y-%m', fecha) = ?) AS pagos_mes, "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'pendiente') AS pendientes, "
            "(SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE estado = 'pendiente') "
            "  AS pendientes_monto, "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'pendiente' AND fecha < ?) "
            "  AS vencidos, "
            "(SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE estado = 'pagado') "
            "  AS total_recibido, "
            "(SELECT COUNT(*) FROM pagos) AS total_pagos",
            (limite_30, mes_actual, mes_actual, hoy),
        ).fetchone()
        return {
            "total_clientes": row["total_clientes"],
            "clientes_activos": row["clientes_activos"],
            "ingresos_mes": row["ingresos_mes"],
            "pagos_mes": row["pagos_mes"],
            "pendientes": row["pendientes"],
            "pendientes_monto": row["pendientes_monto"],
            "vencidos": row["vencidos"],
            "total_recibido": row["total_recibido"],
            "total_pagos": row["total_pagos"],
        }
    finally:
        conn.close()


def datos_periodo(desde, hasta):
    """Filas por mes dentro del rango: (mes, cantidad, ingresos, pendiente).

    Solo agrupa meses que contienen pagos reales en la base de datos.
    """
    conn = conectar()
    try:
        rows = conn.execute(
            "SELECT strftime('%Y-%m', fecha) AS mes, "
            "COUNT(*) AS cantidad, "
            "COALESCE(SUM(CASE WHEN estado = 'pagado' THEN monto END), 0) AS ingresos, "
            "COALESCE(SUM(CASE WHEN estado = 'pendiente' THEN monto END), 0) AS pendiente "
            "FROM pagos WHERE fecha >= ? AND fecha <= ? "
            "GROUP BY mes ORDER BY mes",
            (desde, hasta),
        ).fetchall()
        return [
            {
                "mes": r["mes"],
                "cantidad": r["cantidad"],
                "ingresos": r["ingresos"],
                "pendiente": r["pendiente"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def totales_periodo(desde, hasta):
    """Totales de pagos pagados y pendientes dentro del rango."""
    hoy = datetime.date.today().isoformat()
    conn = conectar()
    try:
        row = conn.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'pagado' "
            "  AND fecha >= ? AND fecha <= ?) AS n_pagados, "
            "(SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE estado = 'pagado' "
            "  AND fecha >= ? AND fecha <= ?) AS total_pagados, "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'pendiente' "
            "  AND fecha >= ? AND fecha <= ?) AS n_pendientes, "
            "(SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE estado = 'pendiente' "
            "  AND fecha >= ? AND fecha <= ?) AS total_pendientes, "
            "(SELECT COUNT(*) FROM pagos WHERE estado = 'pendiente' "
            "  AND fecha >= ? AND fecha <= ? AND fecha < ?) AS n_vencidos",
            (desde, hasta, desde, hasta, desde, hasta, desde, hasta,
             desde, hasta, hoy),
        ).fetchone()
        return {
            "n_pagados": row["n_pagados"],
            "total_pagados": row["total_pagados"],
            "n_pendientes": row["n_pendientes"],
            "total_pendientes": row["total_pendientes"],
            "n_vencidos": row["n_vencidos"],
        }
    finally:
        conn.close()


def top_clientes(desde, hasta, limite=10):
    """Clientes con mayores ingresos de pagos confirmados en el rango."""
    conn = conectar()
    try:
        rows = conn.execute(
            "SELECT c.id, c.nombre, COUNT(p.id) AS pagos, "
            "COALESCE(SUM(p.monto), 0) AS total "
            "FROM clientes c "
            "LEFT JOIN pagos p ON p.cliente_id = c.id "
            "  AND p.estado = 'pagado' AND p.fecha >= ? AND p.fecha <= ? "
            "GROUP BY c.id, c.nombre "
            "HAVING pagos > 0 "
            "ORDER BY total DESC, pagos DESC, c.nombre COLLATE NOCASE "
            "LIMIT ?",
            (desde, hasta, limite),
        ).fetchall()
        return [
            {"id": r["id"], "nombre": r["nombre"],
             "pagos": r["pagos"], "total": r["total"]}
            for r in rows
        ]
    finally:
        conn.close()


def pendientes_listado(desde=None, hasta=None):
    """Pagos pendientes (o vencidos) del sistema, ordenados por fecha."""
    conn = conectar()
    try:
        sql = (
            "SELECT p.id, p.cliente_id, c.nombre, p.monto, p.fecha, p.concepto, p.estado "
            "FROM pagos p JOIN clientes c ON c.id = p.cliente_id "
            "WHERE p.estado = 'pendiente'"
        )
        params = []
        if desde:
            sql += " AND p.fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND p.fecha <= ?"
            params.append(hasta)
        sql += " ORDER BY p.fecha ASC, p.id ASC"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------- INVENTARIO
# Todo se guarda en SQLite; las existencias se actualizan dentro de la misma
# transacción que registra el movimiento, para que nunca quede desfasado.


def listar_productos(categoria=None, query=None):
    """Productos con filtros opcionales de categoría y búsqueda.

    - categoria: nombre exacto de categoría.
    - query: texto buscado en nombre o código (sin importar mayúsculas).
    """
    conn = conectar()
    try:
        sql = ("SELECT id, nombre, codigo, descripcion, categoria, "
               "precio_compra, precio_venta, cantidad, stock_minimo, "
               "fecha_registro FROM productos")
        params = []
        condiciones = []
        if categoria:
            condiciones.append("categoria = ?")
            params.append(categoria)
        if query:
            condiciones.append("(nombre LIKE ? COLLATE NOCASE OR "
                               "codigo LIKE ? COLLATE NOCASE)")
            q = f"%{query.strip()}%"
            params += [q, q]
        if condiciones:
            sql += " WHERE " + " AND ".join(condiciones)
        sql += " ORDER BY nombre COLLATE NOCASE ASC"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def obtener_producto(id_producto):
    """Un producto por su id, o None si no existe."""
    conn = conectar()
    try:
        fila = conn.execute(
            "SELECT id, nombre, codigo, descripcion, categoria, "
            "precio_compra, precio_venta, cantidad, stock_minimo, "
            "fecha_registro FROM productos WHERE id = ?",
            (id_producto,),
        ).fetchone()
        return fila
    finally:
        conn.close()


def listar_categorias():
    """Lista de categorías existentes en orden alfabético."""
    conn = conectar()
    try:
        filas = conn.execute(
            "SELECT DISTINCT categoria FROM productos ORDER BY categoria"
        ).fetchall()
        return [f["categoria"] for f in filas]
    finally:
        conn.close()


def crear_producto(nombre, codigo, descripcion, categoria,
                   precio_compra, precio_venta, cantidad, stock_minimo):
    """Crea un producto nuevo. Lanza DuplicateError si el código existe."""
    conn = conectar()
    try:
        conn.execute(
            "INSERT INTO productos (nombre, codigo, descripcion, categoria, "
            "precio_compra, precio_venta, cantidad, stock_minimo) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (nombre, codigo, descripcion, categoria,
             precio_compra, precio_venta, cantidad, stock_minimo),
        )
        conn.commit()
    except sqlite3.Error as e:
        if "UNIQUE" in str(e).upper():
            raise DuplicateError(
                f"Ya existe un producto con el código '{codigo}'.") from e
        raise DatabaseError(f"Error al crear el producto: {e}") from e
    finally:
        conn.close()


def actualizar_producto(id_producto, nombre, codigo, descripcion, categoria,
                        precio_compra, precio_venta, stock_minimo):
    """Actualiza los datos del producto (la cantidad se mueve solo con
    entradas/salidas registradas, nunca editándola directamente)."""
    conn = conectar()
    try:
        conn.execute(
            "UPDATE productos SET nombre = ?, codigo = ?, descripcion = ?, "
            "categoria = ?, precio_compra = ?, precio_venta = ?, "
            "stock_minimo = ? WHERE id = ?",
            (nombre, codigo, descripcion, categoria,
             precio_compra, precio_venta, stock_minimo, id_producto),
        )
        conn.commit()
    except sqlite3.Error as e:
        if "UNIQUE" in str(e).upper():
            raise DuplicateError(
                f"Ya existe otro producto con el código '{codigo}'.") from e
        raise DatabaseError(f"Error al actualizar el producto: {e}") from e
    finally:
        conn.close()


def eliminar_producto(id_producto):
    """Elimina el producto y sus movimientos si no tiene ventas registradas."""
    conn = conectar()
    try:
        conn.execute("BEGIN IMMEDIATE")
        tiene_ventas = conn.execute(
            "SELECT 1 FROM venta_detalles WHERE producto_id = ? LIMIT 1",
            (id_producto,),
        ).fetchone()
        if tiene_ventas:
            raise DatabaseError(
                "No se puede eliminar el producto porque tiene ventas registradas; "
                "se conserva su historial."
            )
        conn.execute("DELETE FROM productos WHERE id = ?", (id_producto,))
        conn.commit()
    except DatabaseError:
        conn.rollback()
        raise
    except sqlite3.Error as e:
        conn.rollback()
        raise DatabaseError(f"Error al eliminar el producto: {e}") from e
    finally:
        conn.close()


def registrar_entrada(id_producto, cantidad, descripcion=""):
    """Entrada de mercancía: suma existencias y persiste el movimiento.
    Devuelve el producto con sus existencias ya actualizadas."""
    conn = conectar()
    try:
        producto = conn.execute(
            "SELECT cantidad FROM productos WHERE id = ?", (id_producto,)
        ).fetchone()
        if producto is None:
            raise DatabaseError("El producto no existe.")
        conn.execute(
            "UPDATE productos SET cantidad = cantidad + ? WHERE id = ?",
            (cantidad, id_producto),
        )
        conn.execute(
            "INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, "
            "fecha, descripcion) VALUES (?, 'entrada', ?, ?, ?)",
            (id_producto, cantidad, datetime.date.today().isoformat(), descripcion),
        )
        conn.commit()
        fila = conn.execute(
            "SELECT id, nombre, codigo, descripcion, categoria, "
            "precio_compra, precio_venta, cantidad, stock_minimo, "
            "fecha_registro FROM productos WHERE id = ?",
            (id_producto,),
        ).fetchone()
        return fila
    finally:
        conn.close()


def registrar_salida(id_producto, cantidad, descripcion=""):
    """Salida de mercancía: resta existencias y persiste el movimiento.
    Rechaza salidas mayores a lo disponible."""
    conn = conectar()
    try:
        producto = conn.execute(
            "SELECT nombre, cantidad FROM productos WHERE id = ?",
            (id_producto,),
        ).fetchone()
        if producto is None:
            raise DatabaseError("El producto no existe.")
        if cantidad > producto["cantidad"]:
            raise DatabaseError(
                f"No hay suficiente stock de '{producto['nombre']}': "
                f"disponibles {producto['cantidad']}, solicitadas {cantidad}.")
        conn.execute(
            "UPDATE productos SET cantidad = cantidad - ? WHERE id = ?",
            (cantidad, id_producto),
        )
        conn.execute(
            "INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, "
            "fecha, descripcion) VALUES (?, 'salida', ?, ?, ?)",
            (id_producto, cantidad, datetime.date.today().isoformat(), descripcion),
        )
        conn.commit()
        fila = conn.execute(
            "SELECT id, nombre, codigo, descripcion, categoria, "
            "precio_compra, precio_venta, cantidad, stock_minimo, "
            "fecha_registro FROM productos WHERE id = ?",
            (id_producto,),
        ).fetchone()
        return fila
    finally:
        conn.close()


def listar_movimientos(producto_id=None, tipo=None, limite=None):
    """Historial de movimientos de inventario con filtros opcionales.
    Más recientes primero."""
    conn = conectar()
    try:
        sql = ("SELECT m.id, m.producto_id, p.nombre, m.tipo, m.cantidad, "
               "m.fecha, m.descripcion FROM movimientos_inventario m "
               "JOIN productos p ON p.id = m.producto_id")
        params = []
        condiciones = []
        if producto_id is not None:
            condiciones.append("m.producto_id = ?")
            params.append(producto_id)
        if tipo:
            condiciones.append("m.tipo = ?")
            params.append(tipo)
        if condiciones:
            sql += " WHERE " + " AND ".join(condiciones)
        sql += " ORDER BY m.fecha DESC, m.id DESC"
        if limite:
            sql += f" LIMIT {int(limite)}"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def resumen_inventario():
    """KPIs reales del inventario para el dashboard."""
    conn = conectar()
    try:
        fila = conn.execute(
            "SELECT COUNT(*) AS n_productos, "
            "COALESCE(SUM(cantidad), 0) AS n_unidades, "
            "SUM(CASE WHEN cantidad = 0 THEN 1 ELSE 0 END) AS n_agotados, "
            "SUM(CASE WHEN cantidad > 0 AND cantidad <= stock_minimo "
            "     THEN 1 ELSE 0 END) AS n_bajos "
            "FROM productos"
        ).fetchone()
        return {
            "n_productos": fila["n_productos"],
            "n_unidades": fila["n_unidades"],
            "n_agotados": fila["n_agotados"] or 0,
            "n_bajos": fila["n_bajos"] or 0,
        }
    finally:
        conn.close()


# ------------------------------------------------------------------- VENTAS
# La venta completa (cabecera + detalles + descuento de stock + movimientos
# de inventario) se guarda en UNA sola transacción: si algo falla, se
# revierte todo y nunca queda una venta incompleta ni stock desfasado.


def _numero_factura(conn):
    """Siguiente número de factura correlativo por año: F-2026-0001."""
    ano = datetime.date.today().year
    filas = conn.execute(
        "SELECT factura FROM ventas WHERE factura LIKE ?",
        (f"F-{ano}-%",),
    ).fetchall()
    ultimo = 0
    prefijo = f"F-{ano}-"
    for fila in filas:
        factura = str(fila["factura"])
        if factura.startswith(prefijo):
            try:
                ultimo = max(ultimo, int(factura[len(prefijo):]))
            except ValueError:
                continue
    return f"{prefijo}{ultimo + 1:04d}"


def listar_ventas(desde=None, hasta=None, query=None, solo_activas=False,
                  metodo=None, producto_id=None):
    """Historial de ventas con filtros opcionales. Más recientes primero.

    - desde/hasta: rango de fechas (AAAA-MM-DD, inclusivo).
    - query: texto buscado en factura, nombre de cliente o producto vendido.
    - solo_activas: True excluye las ventas anuladas.
    - metodo: filtra por método de pago ('efectivo', 'transferencia', 'tarjeta').
    - producto_id: ventas que incluyan ese producto.
    """
    conn = conectar()
    try:
        sql = ("SELECT v.id, v.factura, v.cliente_id, v.cliente_nombre, "
               "v.metodo_pago, v.subtotal, v.descuento, v.impuesto, v.total, "
               "v.monto_recibido, v.cambio, v.fecha, v.hora, v.anulada, "
               "v.motivo_anulacion FROM ventas v WHERE 1=1")
        params = []
        if solo_activas:
            sql += " AND v.anulada = 0"
        if desde:
            sql += " AND v.fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND v.fecha <= ?"
            params.append(hasta)
        if metodo:
            sql += " AND v.metodo_pago = ?"
            params.append(metodo)
        if producto_id:
            sql += (" AND EXISTS (SELECT 1 FROM venta_detalles d "
                    "WHERE d.venta_id = v.id AND d.producto_id = ?)")
            params.append(producto_id)
        if query:
            sql += (" AND (v.factura LIKE ? COLLATE NOCASE OR "
                    "v.cliente_nombre LIKE ? COLLATE NOCASE OR "
                    "EXISTS (SELECT 1 FROM venta_detalles d "
                    "JOIN productos p ON p.id = d.producto_id "
                    "WHERE d.venta_id = v.id AND p.nombre LIKE ? COLLATE NOCASE))")
            q = f"%{query.strip()}%"
            params += [q, q, q]
        sql += " ORDER BY v.fecha DESC, v.id DESC"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def obtener_venta(id_venta):
    """Una venta por su id, o None si no existe."""
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, factura, cliente_id, cliente_nombre, metodo_pago, "
            "subtotal, descuento, impuesto, total, monto_recibido, cambio, "
            "fecha, hora, anulada, motivo_anulacion FROM ventas WHERE id = ?",
            (id_venta,),
        ).fetchone()
    finally:
        conn.close()


def detalle_venta(id_venta):
    """Líneas de una venta con nombre y código del producto."""
    conn = conectar()
    try:
        return conn.execute(
            "SELECT d.id, d.venta_id, d.producto_id, p.nombre, p.codigo, "
            "d.cantidad, d.precio_unitario, d.subtotal "
            "FROM venta_detalles d JOIN productos p ON p.id = d.producto_id "
            "WHERE d.venta_id = ? ORDER BY d.id",
            (id_venta,),
        ).fetchall()
    finally:
        conn.close()


def resumen_ventas(desde=None, hasta=None):
    """KPIs reales de ventas: número de ventas activas y ingresos."""
    conn = conectar()
    try:
        sql = ("SELECT COUNT(*) AS n_ventas, "
               "COALESCE(SUM(total), 0) AS ingresos "
               "FROM ventas WHERE anulada = 0")
        params = []
        if desde:
            sql += " AND fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND fecha <= ?"
            params.append(hasta)
        fila = conn.execute(sql, params).fetchone()
        return {"n_ventas": fila["n_ventas"], "ingresos": fila["ingresos"]}
    finally:
        conn.close()


def _concepto_credito(factura):
    """Concepto determinista del cargo por cuenta cuando una venta es parcial."""
    return f"Venta {factura} (pago parcial)"


def crear_venta(cliente_id, cliente_nombre, metodo_pago,
                subtotal, descuento, total, monto_recibido, cambio,
                items, impuesto=0.0):
    """Guarda una venta completa en una sola transacción.

    - items: lista de dicts con 'producto_id' y 'cantidad'.
    - Verifica el stock de cada producto ANTES de escribir cualquier cosa.
    - Descuenta existencias y registra el movimiento 'salida' por producto.
    - Registra en la CAJA el monto neto recibido menos el cambio devuelto.
    - Si el pago es parcial y hay cliente registrado, crea la cuenta por
      cobrar (pago 'pendiente') por la diferencia, todo en la misma
      transacción.
    - Si cualquier paso falla, se revierte todo (rollback).
    Devuelve la venta creada (con su factura asignada).
    """
    conn = conectar()
    try:
        conn.execute("BEGIN IMMEDIATE")
        # --- Validación de stock dentro de la misma transacción ---
        agregado = {}
        for item in items:
            agregado[item["producto_id"]] = \
                agregado.get(item["producto_id"], 0) + item["cantidad"]
        for producto_id, cantidad in agregado.items():
            fila = conn.execute(
                "SELECT nombre, cantidad FROM productos WHERE id = ?",
                (producto_id,),
            ).fetchone()
            if fila is None:
                raise DatabaseError("Uno de los productos ya no existe.")
            if cantidad > fila["cantidad"]:
                raise DatabaseError(
                    f"Stock insuficiente de '{fila['nombre']}': "
                    f"hay {fila['cantidad']} disponibles y se piden {cantidad}."
                )
        # --- Cabecera de la venta ---
        factura = _numero_factura(conn)
        hoy = datetime.date.today().isoformat()
        ahora = datetime.datetime.now().strftime("%H:%M:%S")
        cursor = conn.execute(
            "INSERT INTO ventas (factura, cliente_id, cliente_nombre, "
            "metodo_pago, subtotal, descuento, impuesto, total, "
            "monto_recibido, cambio, fecha, hora) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (factura, cliente_id, cliente_nombre, metodo_pago,
             subtotal, descuento, impuesto, total, monto_recibido, cambio,
             hoy, ahora),
        )
        id_venta = cursor.lastrowid
        # --- Detalles y descuento de inventario (por producto agregado) ---
        for producto_id, cantidad in agregado.items():
            producto = conn.execute(
                "SELECT nombre, precio_venta FROM productos WHERE id = ?",
                (producto_id,),
            ).fetchone()
            subtotal_linea = round(producto["precio_venta"] * cantidad, 2)
            conn.execute(
                "INSERT INTO venta_detalles (venta_id, producto_id, cantidad, "
                "precio_unitario, subtotal) VALUES (?, ?, ?, ?, ?)",
                (id_venta, producto_id, cantidad, producto["precio_venta"],
                 subtotal_linea),
            )
            conn.execute(
                "UPDATE productos SET cantidad = cantidad - ? WHERE id = ?",
                (cantidad, producto_id),
            )
            conn.execute(
                "INSERT INTO movimientos_inventario (producto_id, tipo, "
                "cantidad, fecha, descripcion) VALUES (?, 'salida', ?, ?, ?)",
                (producto_id, cantidad, hoy, f"Venta {factura}"),
            )
        # --- Cobro en la CAJA (solo si se recibió dinero) ---
        if monto_recibido > 0:
            conn.execute(
                "INSERT INTO caja (venta_id, fecha, hora, metodo_pago, monto, "
                "origen, detalle) VALUES (?, ?, ?, ?, ?, 'venta', ?)",
                (id_venta, hoy, ahora, metodo_pago,
                 round(monto_recibido - cambio, 2), f"Venta {factura}"),
            )
        # --- Venta a crédito: cuenta por cobrar por la diferencia ---
        pendiente = round(total - monto_recibido, 2)
        if pendiente > 0 and cliente_id is not None:
            conn.execute(
                "INSERT INTO pagos (cliente_id, monto, fecha, concepto, estado) "
                "VALUES (?, ?, ?, ?, 'pendiente')",
                (cliente_id, pendiente, hoy, _concepto_credito(factura)),
            )
        conn.commit()
        return obtener_venta(id_venta)
    except DatabaseError:
        conn.rollback()
        raise
    except sqlite3.Error as e:
        conn.rollback()
        raise DatabaseError(f"La venta no se completó: {e}") from e
    finally:
        conn.close()


def anular_venta(id_venta, motivo=""):
    """Anula una venta de forma segura y reversible.

    Marca la venta como anulada (se conserva el historial), devuelve las
    unidades al inventario y registra el movimiento 'entrada' por producto.
    Sincroniza la caja y las cuentas por cobrar:
    - borra el movimiento de caja generado por el cobro de la venta;
    - cancela el cargo por cuenta por cobrar si el pago quedó pendiente.
    Todo en una sola transacción: si algo falla, no se modifica nada.
    """
    conn = conectar()
    try:
        conn.execute("BEGIN IMMEDIATE")
        venta = conn.execute(
            "SELECT factura, anulada FROM ventas WHERE id = ?",
            (id_venta,),
        ).fetchone()
        if venta is None:
            raise DatabaseError("La venta no existe.")
        if venta["anulada"]:
            raise DatabaseError("Esta venta ya fue anulada.")
        detalles = conn.execute(
            "SELECT producto_id, cantidad FROM venta_detalles "
            "WHERE venta_id = ?",
            (id_venta,),
        ).fetchall()
        hoy = datetime.date.today().isoformat()
        for det in detalles:
            # El producto podría haber sido eliminado; se conserva la venta.
            existe = conn.execute(
                "SELECT 1 FROM productos WHERE id = ?",
                (det["producto_id"],),
            ).fetchone()
            if existe:
                conn.execute(
                    "UPDATE productos SET cantidad = cantidad + ? WHERE id = ?",
                    (det["cantidad"], det["producto_id"]),
                )
                conn.execute(
                    "INSERT INTO movimientos_inventario (producto_id, tipo, "
                    "cantidad, fecha, descripcion) VALUES (?, 'entrada', ?, ?, ?)",
                    (det["producto_id"], det["cantidad"], hoy,
                     f"Anulación de la venta {venta['factura']}"),
                )
        # --- Sincronización con la CAJA ---
        conn.execute("DELETE FROM caja WHERE venta_id = ?", (id_venta,))
        # --- Sincronización con cuentas por cobrar (solo si sigue pendiente) ---
        concepto = _concepto_credito(venta["factura"])
        pago_ids = conn.execute(
            "SELECT id FROM pagos WHERE concepto = ? AND estado = 'pendiente'",
            (concepto,),
        ).fetchall()
        for pago in pago_ids:
            conn.execute("DELETE FROM caja WHERE pago_id = ?", (pago["id"],))
            conn.execute("DELETE FROM pagos WHERE id = ?", (pago["id"],))
        conn.execute(
            "UPDATE ventas SET anulada = 1, motivo_anulacion = ? WHERE id = ?",
            (motivo.strip(), id_venta),
        )
        conn.commit()
        return obtener_venta(id_venta)
    except DatabaseError:
        conn.rollback()
        raise
    except sqlite3.Error as e:
        conn.rollback()
        raise DatabaseError(f"No se pudo anular la venta: {e}") from e
    finally:
        conn.close()


# ------------------------------------------------------------- CAJA Y REPORTES POS
def buscar_producto_por_codigo(codigo):
    """Busca un producto por código de barras exacto (para escáneres POS).

    Los lectores de códigos envían el código y la tecla Enter; si el código
    existe se devuelve la fila del producto, si no None.
    """
    codigo = str(codigo).strip()
    if not codigo:
        return None
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, nombre, codigo, descripcion, categoria, precio_venta, "
            "cantidad, stock_minimo FROM productos WHERE codigo = ? COLLATE NOCASE",
            (codigo,),
        ).fetchone()
    finally:
        conn.close()


def listar_caja(desde=None, hasta=None, metodo=None):
    """Movimientos de caja: cobros de ventas y pagos de clientes. Más nuevos primero."""
    conn = conectar()
    try:
        sql = ("SELECT c.id, c.venta_id, c.fecha, c.hora, c.metodo_pago, "
               "c.monto, c.origen, c.detalle FROM caja c WHERE 1=1")
        params = []
        if desde:
            sql += " AND c.fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND c.fecha <= ?"
            params.append(hasta)
        if metodo:
            sql += " AND c.metodo_pago = ?"
            params.append(metodo)
        sql += " ORDER BY c.fecha DESC, c.id DESC"
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def resumen_caja(desde=None, hasta=None):
    """Totales de caja del período: ingresos, movimiento y desglose por método."""
    conn = conectar()
    try:
        sql = ("SELECT COALESCE(SUM(monto), 0) AS total, COUNT(*) AS n "
               "FROM caja WHERE 1=1")
        params = []
        if desde:
            sql += " AND fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND fecha <= ?"
            params.append(hasta)
        fila = conn.execute(sql, params).fetchone()
        por_metodo = {}
        sql2 = ("SELECT metodo_pago, COALESCE(SUM(monto), 0) AS total "
                "FROM caja WHERE 1=1")
        params2 = []
        if desde:
            sql2 += " AND fecha >= ?"
            params2.append(desde)
        if hasta:
            sql2 += " AND fecha <= ?"
            params2.append(hasta)
        sql2 += " GROUP BY metodo_pago"
        for f in conn.execute(sql2, params2):
            por_metodo[f["metodo_pago"]] = f["total"]
        return {"total": fila["total"], "movimientos": fila["n"],
                "por_metodo": por_metodo}
    finally:
        conn.close()


def obtener_cierre_caja(fecha):
    """Devuelve el cierre de caja de una fecha, si ya existe."""
    conn = conectar()
    try:
        return conn.execute(
            "SELECT id, fecha, ingresos_totales, efectivo_esperado, "
            "transferencia, tarjeta, efectivo_contado, diferencia, "
            "movimientos, usuario, cerrado_en "
            "FROM cierres_caja WHERE fecha = ?",
            (fecha,),
        ).fetchone()
    finally:
        conn.close()


def cerrar_caja(fecha, efectivo_contado, usuario):
    """Guarda una sola instantánea de cierre por día."""
    conn = conectar()
    try:
        conn.execute("BEGIN IMMEDIATE")
        totales = conn.execute(
            "SELECT COALESCE(SUM(monto), 0) AS ingresos_totales, "
            "COALESCE(SUM(CASE WHEN metodo_pago = 'efectivo' THEN monto "
            "ELSE 0 END), 0) AS efectivo, "
            "COALESCE(SUM(CASE WHEN metodo_pago = 'transferencia' THEN monto "
            "ELSE 0 END), 0) AS transferencia, "
            "COALESCE(SUM(CASE WHEN metodo_pago = 'tarjeta' THEN monto "
            "ELSE 0 END), 0) AS tarjeta, COUNT(*) AS movimientos "
            "FROM caja WHERE fecha = ?",
            (fecha,),
        ).fetchone()
        diferencia = round(efectivo_contado - totales["efectivo"], 2)
        conn.execute(
            "INSERT INTO cierres_caja "
            "(fecha, ingresos_totales, efectivo_esperado, transferencia, "
            "tarjeta, efectivo_contado, diferencia, movimientos, usuario, "
            "cerrado_en) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (fecha, totales["ingresos_totales"], totales["efectivo"],
             totales["transferencia"], totales["tarjeta"], efectivo_contado,
             diferencia, totales["movimientos"], usuario,
             datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        cierre = conn.execute(
            "SELECT id, fecha, ingresos_totales, efectivo_esperado, "
            "transferencia, tarjeta, efectivo_contado, diferencia, "
            "movimientos, usuario, cerrado_en "
            "FROM cierres_caja WHERE fecha = ?",
            (fecha,),
        ).fetchone()
        conn.commit()
        return cierre
    except sqlite3.IntegrityError as e:
        conn.rollback()
        if conn.execute(
                "SELECT 1 FROM cierres_caja WHERE fecha = ?", (fecha,)
        ).fetchone():
            raise DatabaseError(f"La caja del {fecha} ya fue cerrada.") from e
        raise DatabaseError(f"No se pudo cerrar la caja: {e}") from e
    except sqlite3.Error as e:
        conn.rollback()
        raise DatabaseError(f"No se pudo cerrar la caja: {e}") from e
    finally:
        conn.close()


def ventas_por_metodo(desde=None, hasta=None):
    """Ventas activas desglosadas por método de pago (para reportes)."""
    conn = conectar()
    try:
        sql = ("SELECT metodo_pago, COUNT(*) AS n_ventas, "
               "COALESCE(SUM(total), 0) AS ingresos "
               "FROM ventas WHERE anulada = 0")
        params = []
        if desde:
            sql += " AND fecha >= ?"
            params.append(desde)
        if hasta:
            sql += " AND fecha <= ?"
            params.append(hasta)
        sql += " GROUP BY metodo_pago"
        filas = conn.execute(sql, params).fetchall()
        return [{"metodo": f["metodo_pago"], "n_ventas": f["n_ventas"],
                 "ingresos": f["ingresos"]} for f in filas]
    finally:
        conn.close()


# ------------------------------------------------------------- COBRANZA
def listar_cobranza(solo_vencidos=False):
    """Cuentas por cobrar: pagos pendientes con su antigüedad en días.

    `dias` se calcula en SQLite (julianday) y la lista se ordena del más
    antiguo al más reciente, que es el orden de urgencia de cobro.
    """
    conn = conectar()
    try:
        sql = (
            "SELECT p.id, p.cliente_id, c.nombre, c.telefono, p.monto, "
            "p.fecha, p.concepto, p.estado, "
            "CAST(julianday(date('now', 'localtime')) - julianday(p.fecha) AS INTEGER) "
            "AS dias "
            "FROM pagos p JOIN clientes c ON c.id = p.cliente_id "
            "WHERE p.estado = 'pendiente'"
        )
        if solo_vencidos:
            sql += " AND p.fecha < date('now', 'localtime')"
        sql += " ORDER BY p.fecha ASC, p.id ASC"
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def resumen_cobranza():
    """Resumen de cuentas por cobrar en una sola consulta: totales,
    vencidos, clientes con deuda y tramos de antigüedad (0-30, 31-60,
    61-90 y más de 90 días) con su conteo y monto."""
    conn = conectar()
    try:
        fila = conn.execute(
            "SELECT COUNT(*) AS n_pagos, "
            "COALESCE(SUM(monto), 0) AS total, "
            "COALESCE(SUM(CASE WHEN fecha < date('now', 'localtime') THEN monto "
            "ELSE 0 END), 0) AS monto_vencido, "
            "COUNT(CASE WHEN fecha < date('now', 'localtime') THEN 1 END) AS n_vencidos, "
            "COUNT(DISTINCT cliente_id) AS clientes_con_deuda, "
            "COALESCE(SUM(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "<= 30 THEN monto ELSE 0 END), 0) AS monto_0_30, "
            "COUNT(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "<= 30 THEN 1 END) AS n_0_30, "
            "COALESCE(SUM(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 30 AND julianday(date('now', 'localtime')) - julianday(fecha) <= 60 "
            "THEN monto ELSE 0 END), 0) AS monto_31_60, "
            "COUNT(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 30 AND julianday(date('now', 'localtime')) - julianday(fecha) <= 60 "
            "THEN 1 END) AS n_31_60, "
            "COALESCE(SUM(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 60 AND julianday(date('now', 'localtime')) - julianday(fecha) <= 90 "
            "THEN monto ELSE 0 END), 0) AS monto_61_90, "
            "COUNT(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 60 AND julianday(date('now', 'localtime')) - julianday(fecha) <= 90 "
            "THEN 1 END) AS n_61_90, "
            "COALESCE(SUM(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 90 THEN monto ELSE 0 END), 0) AS monto_90_mas, "
            "COUNT(CASE WHEN julianday(date('now', 'localtime')) - julianday(fecha) "
            "> 90 THEN 1 END) AS n_90_mas "
            "FROM pagos WHERE estado = 'pendiente'"
        ).fetchone()
        return dict(fila)
    finally:
        conn.close()