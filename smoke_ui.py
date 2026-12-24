import sys
sys.path.insert(0, r"c:\Users\PC\Desktop\CONTROL DE CLIENTES Y PAGOS")
import database
database.inicializar_bd()  # aplica la migración aditiva a la BD real
import ui

# Verificar la migración de la columna 'impuesto'
import sqlite3
conn = sqlite3.connect(database.DB_PATH)
cols = {r[1] for r in conn.execute("PRAGMA table_info(ventas)")}
tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
conn.close()
assert "impuesto" in cols, cols
assert "caja" in tablas, tablas
print("migración OK:", sorted(cols))

app = ui.App()
for destino in ["dashboard", "clientes", "pagos", "historial", "inventario",
                "pos", "ventas", "caja", "reportes", "configuracion"]:
    app.mostrar(destino)
    app.update()
print("UI-OK")
app.destroy()