"""Pruebas de facturación avanzada del POS sobre una base temporal fresca.

Cubre: impuesto por configuración, escáner de código de barras, cobro con
impuesto y caja sincronizada, venta a crédito (pago parcial) con cuenta por
cobrar automática, bloqueo de parcial sin cliente, crédito al 100%, anulación
sincronizada (caja + cuentas por cobrar), pagos de clientes en caja, filtros
de ventas por fecha/producto/método y comprobante con impuesto y pendiente.
"""
import tempfile, os, sys, pathlib, datetime
sys.path.insert(0, r"c:\Users\PC\Desktop\CONTROL DE CLIENTES Y PAGOS")
import database, logic

tmp = os.path.join(tempfile.gettempdir(), "facturacion_test_01.db")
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
print("preparación OK:", p1["nombre"], p2["nombre"], cli["nombre"])

# 1. Impuesto por configuración (0 por defecto, se ajusta a 18%)
assert logic.obtener_impuesto_pct() == 0.0
database.config_guardar("impuesto_pct", "18")
assert logic.obtener_impuesto_pct() == 18.0
c = logic.calcular_venta([{"producto": p1, "cantidad": 2}], 0, 18)
assert c["subtotal"] == 50.0 and c["impuesto"] == 9.0 and c["total"] == 59.0
c2 = logic.calcular_venta([{"producto": p1, "cantidad": 2}], 10, 18)
assert c2["descuento"] == 5.0 and c2["impuesto"] == 8.1 and c2["total"] == 53.1
print("impuestos OK")

# 2. Escáner de código de barras (exacto, sin mayúsculas y con error claro)
prod = database.buscar_producto_por_codigo("TOR-008")
assert prod is not None and prod["nombre"] == "Tornillo M8"
assert database.buscar_producto_por_codigo("  tor-008 ") is not None
assert database.buscar_producto_por_codigo("NO-EXISTE") is None
assert database.buscar_producto_por_codigo("") is None
print("escáner OK")

# 3. Venta con impuesto + cobro en caja
items = [{"producto": database.obtener_producto(p1["id"]), "cantidad": 2}]
v1 = logic.confirmar_venta(None, "Cliente ocasional", "efectivo", 0, items, "60")
assert v1["impuesto"] == 9.0 and v1["total"] == 59.0
assert v1["monto_recibido"] == 60.0 and v1["cambio"] == 1.0
caja = database.resumen_caja()
assert caja["total"] == 60.0 and caja["movimientos"] == 1
assert caja["por_metodo"]["efectivo"] == 60.0
print("venta con impuesto y caja OK:", v1["factura"])

# 4. Venta a crédito (pago parcial) genera cuenta por cobrar
items2 = [{"producto": database.obtener_producto(p2["id"]), "cantidad": 2}]
v2 = logic.confirmar_venta(cli["id"], cli["nombre"], "efectivo", 0, items2, "50")
assert v2["total"] == 94.4, v2["total"]          # 80 + 18%
assert v2["monto_recibido"] == 50.0 and v2["cambio"] == 0.0
pends = database.listar_pagos(id_cliente=cli["id"], estado="pendiente")
assert len(pends) == 1
assert pends[0]["monto"] == 44.4
assert "pago parcial" in pends[0]["concepto"] and v2["factura"] in pends[0]["concepto"]
caja2 = database.resumen_caja()
assert caja2["total"] == 110.0 and caja2["movimientos"] == 2  # solo lo recibido
print("crédito OK:", v2["factura"], "pendiente", pends[0]["monto"])

# 5. Pago parcial con cliente ocasional se bloquea (rollback total)
n_ventas = len(database.listar_ventas())
stock_p1 = database.obtener_producto(p1["id"])["cantidad"]
try:
    logic.confirmar_venta(None, "Cliente ocasional", "efectivo", 0,
                          [{"producto": database.obtener_producto(p1["id"]),
                            "cantidad": 1}], "5")
    print("FALLO: parcial sin cliente no bloqueado")
    sys.exit(1)
except logic.ValidationError as e:
    assert "crédito" in str(e), str(e)
assert len(database.listar_ventas()) == n_ventas
assert database.obtener_producto(p1["id"])["cantidad"] == stock_p1
print("parcial sin cliente bloqueado OK")

# 6. Crédito al 100% (recibido 0 con cliente registrado)
items4 = [{"producto": database.obtener_producto(p2["id"]), "cantidad": 1}]
v3 = logic.confirmar_venta(cli["id"], cli["nombre"], "efectivo", 0, items4, "0")
assert v3["total"] == 47.2 and v3["monto_recibido"] == 0.0
assert database.resumen_caja()["movimientos"] == 2   # sin dinero, sin entrada
pends = database.listar_pagos(id_cliente=cli["id"], estado="pendiente")
assert len(pends) == 2
assert any(p["concepto"] == f"Venta {v3['factura']} (pago parcial)"
           and p["monto"] == 47.2 for p in pends)
print("crédito 100% OK:", v3["factura"])

# 7. Anulación sincroniza caja y cuentas por cobrar + devuelve stock
database.anular_venta(v3["id"], motivo="Prueba de anulación")
assert database.obtener_producto(p2["id"])["cantidad"] == 3   # 3 - 1 + 1
assert len(database.listar_pagos(id_cliente=cli["id"],
                                 estado="pendiente")) == 1    # solo la de v2
assert database.resumen_caja()["movimientos"] == 2
print("anulación sincronizada OK")

# 8. Pagos de clientes entran a la caja (crear y transición a pagado)
database.crear_pago(cli["id"], 100.0, datetime.date.today().isoformat(),
                    "Pago de cuenta", "pagado")
caja4 = database.resumen_caja()
assert caja4["total"] == 210.0 and caja4["movimientos"] == 3
pag_v2 = database.listar_pagos(id_cliente=cli["id"], estado="pendiente")[0]
database.actualizar_pago(pag_v2["id"], pag_v2["monto"], pag_v2["fecha"],
                         pag_v2["concepto"], "pagado")
caja5 = database.resumen_caja()
assert abs(caja5["total"] - 254.4) < 0.005 and caja5["movimientos"] == 4
assert abs(caja5["por_metodo"]["efectivo"] - 254.4) < 0.005
print("pagos en caja OK")

# 9. Reportes: filtros por método, producto, fecha y búsqueda por producto
v4 = logic.confirmar_venta(None, "Cliente ocasional", "tarjeta", 0,
                           [{"producto": database.obtener_producto(p1["id"]),
                             "cantidad": 1}], "")
assert len(database.listar_ventas(metodo="tarjeta")) == 1
assert len(database.listar_ventas(metodo="efectivo")) == 3     # incluye anulada
assert len(database.listar_ventas(metodo="efectivo", solo_activas=True)) == 2
assert len(database.listar_ventas(producto_id=p2["id"])) == 2  # v2 y v3
hoy = datetime.date.today().isoformat()
assert len(database.listar_ventas(desde=hoy, hasta=hoy)) == 4
assert any(v["factura"] == v2["factura"]
           for v in database.listar_ventas(query="alambre"))
vm = database.ventas_por_metodo()
ef = [r for r in vm if r["metodo"] == "efectivo"][0]
assert ef["n_ventas"] == 2
assert round(ef["ingresos"], 2) == round(v1["total"] + v2["total"], 2)
print("filtros de reportes OK")

# 10. Comprobante con impuesto y pendiente por cobrar
ruta = logic.generar_comprobante(v2["id"])
texto = pathlib.Path(ruta).read_text(encoding="utf-8")
assert "Impuesto" in texto and "Pendiente (crédito)" in texto
assert v2["factura"] in texto and cli["nombre"] in texto
print("comprobante OK:", ruta)

print("FIN")