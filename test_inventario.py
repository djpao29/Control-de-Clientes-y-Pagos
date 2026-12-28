import tempfile, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import database, logic

tmp = os.path.join(tempfile.gettempdir(), "inv_test_01.db")
if os.path.exists(tmp): os.remove(tmp)
database.DB_PATH = __import__("pathlib").Path(tmp)

database.inicializar_bd()

# 1. Crear producto
logic.registrar_producto("Tornillo M8", "TOR-008", "Tornillo acero 8mm",
                         "Ferretería", 12.5, 18.0, 100, 20)
p = database.listar_productos()[0]
print("crear:", p["nombre"], p["cantidad"])

# 2. Código duplicado
try:
    logic.registrar_producto("Otro", "tor-008", "", "X", 1, 2, 0, 0)
    raise AssertionError("duplicado no rechazado")
except logic.ValidationError as e:
    print("duplicado OK:", str(e)[:50])

# 3. Precios inválidos
for kwargs in [dict(precio_compra=0), dict(precio_venta=-3), dict(precio_venta=1)]:
    base = dict(nombre="X", codigo="X1", descripcion="", categoria="C",
                precio_compra=10, precio_venta=20, cantidad=0, stock_minimo=0)
    base.update(kwargs)
    try:
        logic.registrar_producto(**base)
        raise AssertionError(f"precio no rechazado: {kwargs}")
    except logic.ValidationError:
        print("precio OK:", kwargs)

# 4. Cantidad no entera
try:
    logic.registrar_salida(p["id"], "Tornillos", "2.5", "")
    raise AssertionError("cantidad no entera no rechazada")
except logic.ValidationError:
    print("cantidad no entera OK")

# 5. Entrada
logic.registrar_entrada(p["id"], "Tornillos", 50, "Reposición proveedor")
p = database.obtener_producto(p["id"])
assert p["cantidad"] == 150
print("entrada:", p["cantidad"], "(esperado 150)")

# 6. Salida
logic.registrar_salida(p["id"], "Venta", 20, "Pedido cliente")
p = database.obtener_producto(p["id"])
assert p["cantidad"] == 130
print("salida:", p["cantidad"], "(esperado 130)")

# 7. Salida mayor a existencias
try:
    logic.registrar_salida(p["id"], "Ventas", 500, "")
    raise AssertionError("salida excesiva no bloqueada")
except logic.ValidationError as e:
    print("salida excesiva OK:", str(e)[:60])

# 8. Movimientos persistidos
movs = database.listar_movimientos(producto_id=p["id"])
print("movimientos:", [(m["tipo"], m["cantidad"], m["descripcion"][:20]) for m in movs])

# 9. Filtro por categoría y búsqueda
print("filtro categoria:", len(database.listar_productos(categoria="Ferretería")))
print("busca 'tor':", len(database.listar_productos(query="TOR")))
categorias = database.listar_categorias()
assert categorias == ["Ferretería"]
print("categorias:", categorias)

# 10. Resumen con agotado y stock bajo
logic.registrar_producto("Pasador", "PAS-01", "", "Ferretería", 1, 2, 0, 5)
logic.registrar_producto("Tuerca", "TUE-01", "", "Ferretería", 1, 2, 5, 10)
r = database.resumen_inventario()
assert r["n_agotados"] == 1 and r["n_bajos"] == 1
print("resumen:", r, "(esperado agotados=1, bajos=1)")
print("estados:", [logic.estado_inventario(x) for x in database.listar_productos()])

# 11. Actualizar y eliminar
logic.actualizar_producto(p["id"], "Tornillo M8", "TOR-008", "Actualizado",
                          "Ferretería", 14, 19, 25)
p = database.obtener_producto(p["id"])
assert p["descripcion"] == "Actualizado" and p["cantidad"] == 130
print("update:", p["descripcion"], p["precio_compra"], p["cantidad"], "(cantidad no debe cambiar)")
pid = database.listar_productos(query="Pasador")[0]["id"]
logic.eliminar_producto(pid)
assert database.obtener_producto(pid) is None
print("tras eliminar Pasador, movimientos totales:",
      len(database.listar_movimientos()), "(sus movimientos deben desaparecer)")

try:
    os.remove(tmp)
except OSError:
    pass  # Windows puede retener el archivo momentáneamente
print("FIN")