"""
Capa de datos: gestiona la base de datos SQLite del sistema.
Crea la base de datos automáticamente si no existe y provee
las operaciones CRUD para clientes y pagos.
"""
import datetime
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "clientes_pagos.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    telefono      TEXT UNIQUE,
    direccion     TEXT NOT NULL,
    fecha_registro TEXT NOT NULL DEFAULT (date('now'))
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

CREATE INDEX IF NOT EXISTS idx_pagos_cliente ON pagos(cliente_id);
CREATE INDEX IF NOT EXISTS idx_pagos_fecha ON pagos(fecha);
CREATE INDEX IF NOT EXISTS idx_clientes_nombre ON clientes(nombre);
CREATE INDEX IF NOT EXISTS idx_clientes_telefono ON clientes(telefono);
"""

# Valores por defecto de la configuración del sistema
_CONFIG_DEFECTOS = {
    "empresa": "Mi Empresa",
    "usuario": "Administrador",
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
            fecha_registro TEXT NOT NULL DEFAULT (date('now'))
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


def config_guardar(clave, valor):
    """Guarda (o crea) un valor en la tabla de configuración."""
    conn = conectar()
    try:
        conn.execute(
            "INSERT INTO configuracion (clave, valor) VALUES (?, ?) "
            "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            (clave, valor),
        )
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al guardar la configuración: {e}") from e
    finally:
        conn.close()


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
            sql += " AND p.estado = 'pendiente' AND p.fecha < date('now')"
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
        conn.execute(
            "INSERT INTO pagos (cliente_id, monto, fecha, concepto, estado) "
            "VALUES (?, ?, ?, ?, ?)",
            (id_cliente, monto, fecha, concepto, estado),
        )
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al registrar el pago: {e}") from e
    finally:
        conn.close()


def actualizar_pago(id_pago, monto, fecha, concepto, estado="pagado"):
    conn = conectar()
    try:
        conn.execute(
            "UPDATE pagos SET monto = ?, fecha = ?, concepto = ?, estado = ? WHERE id = ?",
            (monto, fecha, concepto, estado, id_pago),
        )
        conn.commit()
    except sqlite3.Error as e:
        raise DatabaseError(f"Error al actualizar el pago: {e}") from e
    finally:
        conn.close()


def eliminar_pago(id_pago):
    conn = conectar()
    try:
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