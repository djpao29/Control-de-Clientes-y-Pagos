import sys, os, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import database
import logic
import ui
import sqlite3

# Verificar la migración en la BD real (ya aplicada, solo lectura)
conn = sqlite3.connect(database.DB_PATH)
cols = {r[1] for r in conn.execute("PRAGMA table_info(ventas)")}
tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
conn.close()
assert "impuesto" in cols, cols
assert "caja" in tablas, tablas
print("migración OK:", sorted(cols))

# Funcional sobre una BD temporal (no contaminar la real)
tmp = os.path.join(tempfile.gettempdir(), "smoke_ui_01.db")
if os.path.exists(tmp):
    os.remove(tmp)
database.DB_PATH = pathlib.Path(tmp)
database.inicializar_bd()
database.crear_producto("Prueba Modal", "PM-001", "x", "General",
                        10.0, 20.0, 5, 1)
app = ui.App()
for destino in ["dashboard", "clientes", "pagos", "historial", "cobranza",
                "inventario", "pos", "ventas", "caja", "reportes", "configuracion"]:
    app.mostrar(destino)
    app.update()
print("UI-OK")

# Cobranza funcional sobre la BD temporal: deuda vieja aparece vencida
import datetime
logic.registrar_cliente("Cliente Cobranza", "8095550000", "Calle Prueba")
cli_cobranza = database.buscar_clientes("Cobranza")[0]
fecha_antigua = (datetime.date.today() - datetime.timedelta(days=45)).isoformat()
logic.registrar_pago(cli_cobranza["id"], 250, fecha_antigua,
                     "Deuda de prueba", estado="pendiente")
app.mostrar("dashboard")
app.update()
pagina_dashboard = app.paginas["dashboard"]
assert "por_cobrar" in pagina_dashboard.kpis
assert pagina_dashboard.kpis["por_cobrar"][0].cget("text") == ui.fmt_dinero(250)
app.mostrar("cobranza")
app.update()
pagina_cobranza = app.paginas["cobranza"]
assert len(pagina_cobranza.tabla._filas) == 1
assert len(pagina_cobranza.tabla_tramos._filas) == 4  # los tramos siempre cargan
assert pagina_cobranza.kpis["vencido"].cget("text") == ui.fmt_dinero(250)
pagina_cobranza.combo_filtro.set("Solo vencidos")
pagina_cobranza.refrescar()
assert len(pagina_cobranza.tabla._filas) == 1  # 45 días => vencido
pagina_cobranza.combo_filtro.set("Todo")
pagina_cobranza.refrescar()
print("pagina cobranza OK")

config = app.paginas["configuracion"]
assert config.combo_region.get() == "República Dominicana (DOP)"
assert config.btn_aplicar_region is not None
askyesno_original = ui.messagebox.askyesno
showinfo_original = ui.messagebox.showinfo
ui.messagebox.askyesno = lambda *args, **kwargs: True
ui.messagebox.showinfo = lambda *args, **kwargs: None
try:
    config.combo_region.set("España (EUR)")
    config.aplicar_region()
    assert database.config_obtener("region") == "es_ES"
    assert "€" in ui.fmt_dinero(1234.5)
finally:
    ui.messagebox.askyesno = askyesno_original
    ui.messagebox.showinfo = showinfo_original
print("selector regional y persistencia OK")

# ------- Los formularios modales deben mostrar sus botones sin cortarse
ventana_principal = app.winfo_toplevel()
ventana_principal.update()

# Formulario de producto: alto suficiente y guardar funcional
assert ui._categorias_menu(["punto de pago", "General", "Ferretería"]) == [
    "punto de venta", "General", "Ferretería", "punto de pago"]
assert ui._categorias_menu(["Zinc", "Aluminio", "Ferretería"]) == [
    "punto de venta", "General", "Aluminio", "Ferretería", "Zinc"]
form = ui.FormularioProducto(ventana_principal, "Nuevo producto",
                             ["General"], guardar=lambda d: True)
ventana_principal.update()
form.update()
ventana_principal.update_idletasks()
form.update_idletasks()
# La geometría declarada debe contener el pie de botones (content ~790 px)
geo = form.geometry()  # "470x800+x+y"
alto = int(geo.split("+")[0].split("x")[1])
print("geometría ventana producto:", geo)
assert alto >= 780, alto

# El botón de guardar existe en el árbol y es visible al final del cuerpo
def _descendientes(widget):
    yield widget
    for hijo in widget.winfo_children():
        yield from _descendientes(hijo)

def _texto(widget):
    try:
        return str(widget.cget("text"))
    except Exception:
        return ""

boton_guardar = [w for w in _descendientes(form) if "Guardar" in _texto(w)]
assert boton_guardar, "no se encontró el botón Guardar producto"
print("botón Guardar producto presente:", _texto(boton_guardar[0]))

form.campos["nombre"].insert(0, "Tornillo Prueba")
form.campos["codigo"].insert(0, "TOR-PRB")
form.campos["precio_compra"].insert(0, "10")
form.campos["precio_venta"].insert(0, "20")
form.campos["cantidad"].insert(0, "5")
form.campos["stock_minimo"].insert(0, "1")
form.campos["descripcion"].insert(0, "prueba")
form._guardar_accion()
form.update()
assert not form.winfo_exists()  # se cerró al guardar
print("formulario producto OK")

# Movimiento sobre un producto de la BD temporal
lista = database.listar_productos(query="PM-001")
mov_form = ui.FormularioMovimiento(ventana_principal, "Entrada de stock",
                                   lista[0])
ventana_principal.update()
mov_form.update()
assert mov_form.winfo_children()  # tiene contenido
geo_mov = mov_form.geometry()
assert int(geo_mov.split("+")[0].split("x")[1]) >= 460, geo_mov
print("geometría ventana movimiento:", geo_mov)
mov_form.destroy()
print("formulario movimiento OK")

app.destroy()
print("SMOKE-OK")