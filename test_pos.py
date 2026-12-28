"""Pruebas del módulo POS sobre una base de datos temporal fresca.

Cubre: bloqueo por stock insuficiente con rollback total, cambio en
efectivo, secuencia y unicidad de facturas, descuentos, descuento exacto
de inventario con movimiento 'salida', anulación con devolución de stock
y movimiento 'entrada', exclusión de ventas anuladas del ingresos y
no-regresión de clientes/pagos/inventario.
"""
import tempfile, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import database, logic

tmp = os.path.join(tempfile.gettempdir(), "pos_test_01.db")
if os.path.exists(tmp):
    os.remove(tmp)
database.DB_PATH = pathlib.Path(tmp)

database.inicializar_bd()

# ------------------------------------------------------- preparación
database.crear_producto("Tornillo M8", "TOR-008", "Acero 8mm",
                        "Ferretería", 12.0, 25.0, 10, 5)
database.crear_producto("Alambre 12\"", "ALB-012", "Cobre 12 pulgadas",
                        "Ferretería", 20.0, 40.0, 5, 2)
database.crear_cliente("Juan Pérez", "8095551234", "Calle 1 #2")
p1 = database.listar_productos(query="TOR-008")[0]
p2 = database.listar_productos(query="ALB-012")[0]
cli = database.listar_clientes()[0]
database.crear_pago(cli["id"], 500.0, "2026-12-01", "Anticipo", "pagado")
pag = database.listar_pagos()[0]
print("preparación OK:", p1["nombre"], p2["nombre"], cli["nombre"])

# 1. Stock insuficiente bloquea y deja la BD intacta (rollback)
antes = dict(p1)
n_ventas_antes = len(database.listar_ventas())
try:
    logic.confirmar_venta(None, "Cliente ocasional", "efectivo", 0,
                          [{"producto": antes, "cantidad": 20}], "9999")
    print("FALLO: venta con stock insuficiente no bloqueada")
    sys.exit(1)
except logic.ValidationError as e:
    assert "Stock insuficiente" in str(e), str(e)
    assert database.obtener_producto(antes["id"])["cantidad"] == antes["cantidad"]
    assert len(database.listar_ventas()) == n_ventas_antes
    assert len(database.listar_movimientos(producto_id=antes["id"])) == 0
    print("rollback OK:", str(e)[:60])

# 2. Venta en efectivo con cambio correcto + descuento de inventario
items = [{"producto": database.obtener_producto(p1["id"]), "cantidad": 2}]
v1 = logic.confirmar_venta(None, "Cliente ocasional", "efectivo", 0,
                           items, "100")
assert v1["subtotal"] == 50.0, v1["subtotal"]
assert v1["total"] == 50.0, v1["total"]
assert v1["monto_recibido"] == 100.0
assert v1["cambio"] == 50.0, v1["cambio"]
assert round(database.resumen_caja()["total"], 2) == 550.0
assert database.obtener_producto(p1["id"])["cantidad"] == 8  # 10 - 2
assert v1["factura"].endswith("-0001"), v1["factura"]
movs = database.listar_movimientos(producto_id=p1["id"])
assert any(m["tipo"] == "salida" and m["cantidad"] == 2
           and "Venta" in m["descripcion"] for m in movs)
# 3. Secuencia de facturas (segunda venta -> 0002)
items = [{"producto": database.obtener_producto(p2["id"]), "cantidad": 1}]
v2 = logic.confirmar_venta(cli["id"], cli["nombre"], "transferencia", 0,
                           items, "")
assert v2["factura"].endswith("-0002"), v2["factura"]
assert v2["cliente_id"] == cli["id"]
assert v2["cambio"] == 0.0 and v2["monto_recibido"] == v2["total"] == 40.0
assert database.obtener_producto(p2["id"])["cantidad"] == 4
print("secuencia OK:", v2["factura"])

# 4. Descuento aplicado correctamente (10% sobre 2x25 + 1x40 = 90 -> 81)
items = [{"producto": database.obtener_producto(p1["id"]), "cantidad": 2},
         {"producto": database.obtener_producto(p2["id"]), "cantidad": 1}]
v3 = logic.confirmar_venta(None, "Cliente ocasional", "tarjeta", 10,
                           items, "")
assert v3["subtotal"] == 90.0
assert v3["descuento"] == 9.0
assert v3["total"] == 81.0, v3["total"]
assert database.obtener_producto(p1["id"])["cantidad"] == 6  # 8 - 2
assert database.obtener_producto(p2["id"])["cantidad"] == 3  # 4 - 1
print("descuento OK:", v3["factura"], v3["total"])

# 5. Validaciones de cobro y descuento
try:
    logic.validar_recibido(50.0, "30")
    print("FALLO: recibido menor al total no rechazado")
    sys.exit(1)
except logic.ValidationError:
    pass
recibido, cambio = logic.validar_recibido(50.0, "50.00")
assert (recibido, cambio) == (50.0, 0.0)
try:
    logic.validar_descuento("101")
    print("FALLO: descuento > 100 no rechazado")
    sys.exit(1)
except logic.ValidationError:
    pass
assert logic.validar_descuento("12.5") == 12.5
try:
    logic.validar_metodo_pago("bitcoin")
    print("FALLO: método inválido no rechazado")
    sys.exit(1)
except logic.ValidationError:
    pass
print("validaciones OK")

# 6. Anulación devuelve stock y registra 'entrada'; fuera de ingresos
r_mes = lambda: database.resumen_ventas(logic.fecha_hoy()[:7] + "-01",
                                        logic.fecha_hoy())
r_antes = r_mes()
assert r_antes["n_ventas"] == 3 and r_antes["ingresos"] == 50.0 + 40.0 + 81.0
v1b = logic.anular_venta(v1["id"], motivo="Producto defectuoso")
assert v1b["anulada"] == 1
assert round(database.resumen_caja()["total"], 2) == 621.0
assert v1b["motivo_anulacion"] == "Producto defectuoso"
assert database.obtener_producto(p1["id"])["cantidad"] == 8  # 6 + 2
movs = database.listar_movimientos(producto_id=p1["id"])
assert any(m["tipo"] == "entrada" and m["cantidad"] == 2
           and "Anulación" in m["descripcion"] for m in movs)
r_despues = r_mes()
assert r_despues["n_ventas"] == 2, r_despues  # anulada fuera de ingresos
assert r_despues["ingresos"] == 40.0 + 81.0
# Anular dos veces falla
try:
    logic.anular_venta(v1["id"], "otra vez")
    raise AssertionError("doble anulación no bloqueada")
except logic.ValidationError:
    pass
print("anulación OK:", v1["factura"], "stock devuelto y movimientos registrados")

# 7. Listado y detalle
ventas = database.listar_ventas(query=v3["factura"])
assert len(ventas) == 1 and ventas[0]["id"] == v3["id"]
assert len(database.listar_ventas(solo_activas=True)) == 2  # excluye anulada
det = database.detalle_venta(v3["id"])
assert len(det) == 2
assert sum(d["cantidad"] for d in det) == 3
print("listado/detalle OK")

# 8. Comprobante generado en 'reportes'
ruta = logic.generar_comprobante(v3["id"])
contenido = pathlib.Path(ruta).read_text(encoding="utf-8")
assert v3["factura"] in contenido and "TOTAL" in contenido
print("comprobante OK:", os.path.basename(ruta))

# 9. No-regresión: clientes, pagos e inventario intactos
assert len(database.listar_clientes()) == 1
assert database.obtener_cliente(cli["id"])["nombre"] == "Juan Pérez"
assert len(database.listar_pagos()) == 1
assert database.obtener_pago(pag["id"])["monto"] == 500.0
inv = database.resumen_inventario()
assert inv["n_productos"] == 2
print("no-regresión OK")

# Limpieza (puede fallar si el archivo está bloqueado; no es crítico)
try:
    os.remove(tmp)
except OSError:
    pass
print("FIN")