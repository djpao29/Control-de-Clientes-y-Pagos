'''AUDITORÍA COMPLETA sobre una base de datos de prueba (datos reales).

Cubre: CRUD de clientes/pagos/productos/movimientos, validaciones y
duplicados, cálculos POS (subtotal, descuento, impuesto, cambio),
integración ventas<->stock<->caja<->CxC, anulación con reversión completa,
informes y exportaciones, persistencia e integridad referencial final.
Imprime AUDITORIA-OK al final si todo pasa.
'''
import datetime
import os
import pathlib
import sqlite3
import shutil
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import database
import logic

TMP = pathlib.Path(os.path.join(tempfile.gettempdir(), 'auditoria_01.db'))
if TMP.exists():
    TMP.unlink()
database.DB_PATH = TMP
CARPETA_EXPORT = pathlib.Path(os.path.join(tempfile.gettempdir(), 'auditoria_reportes'))
CARPETA_EXPORT.mkdir(exist_ok=True)
logic._carpeta_reportes = lambda: CARPETA_EXPORT

database.inicializar_bd()
print('== 1. Esquema e inicialización ==')
tablas = {r[0] for r in database.conectar().execute(
    "SELECT name FROM sqlite_master WHERE type='table'")}
assert {'clientes', 'pagos', 'productos', 'movimientos_inventario',
        'ventas', 'venta_detalles', 'caja', 'cierres_caja',
        'configuracion'} <= tablas
print('tablas OK:', sorted(tablas))

print('== 2. Clientes: alta, edición, búsqueda, duplicados ==')
logic.registrar_cliente('Juan Pérez', '8095551234', 'Calle 1 #2')
logic.registrar_cliente('María Gómez', '', 'Avenida 3')
cli_juan = database.buscar_clientes('Juan')[0]
cli_maria = database.buscar_clientes('Gómez')[0]
assert cli_maria['telefono'] is None
try:
    logic.registrar_cliente('Juan Pérez', '8091112222', 'Otra calle')
    raise AssertionError('duplicado de nombre no rechazado')
except logic.ValidationError:
    pass
try:
    logic.registrar_cliente('Pedro Ruiz', '8095551234', 'Calle 9')
    raise AssertionError('duplicado de teléfono no rechazado')
except logic.ValidationError:
    pass
try:
    logic.registrar_cliente('Juan', '12345', 'x')
    raise AssertionError('validaciones de longitud no rechazadas')
except logic.ValidationError:
    pass
logic.actualizar_cliente(cli_juan['id'], 'Juan Pérez R.', '8095551234',
                         'Calle 1 #2, Santo Domingo')
assert database.obtener_cliente(cli_juan['id'])['nombre'] == 'Juan Pérez R.'
assert len(database.buscar_clientes('8095')) == 1
assert len(database.listar_clientes()) == 2
print('clientes OK')

print('== 3. Pagos: alta, caja sincronizada, estados, vencidos ==')
logic.registrar_pago(cli_maria['id'], 1500, datetime.date.today().isoformat(),
                     'Quincena')
pagos = database.listar_pagos(id_cliente=cli_maria['id'])
assert len(pagos) == 1 and pagos[0]['estado'] == 'pagado'
assert database.resumen_caja()['total'] == 1500.0
fecha_vieja = (datetime.date.today() - datetime.timedelta(days=10)).isoformat()
logic.registrar_pago(cli_juan['id'], 300, fecha_vieja, 'Anticipo atrasado',
                     estado='pendiente')
pend = database.pendientes_listado()[0]
assert logic.estado_real(pend) == 'vencido'
assert len(database.listar_pagos(estado='vencido')) == 1
logic.actualizar_pago(pend['id'], 300, fecha_vieja, 'Anticipo atrasado',
                      estado='pagado')
assert len(database.listar_pagos(estado='vencido')) == 0
assert database.resumen_caja()['total'] == 1800.0
logic.eliminar_pago(pagos[0]['id'])
assert database.resumen_caja()['total'] == 300.0
assert database.listar_pagos(id_cliente=cli_maria['id']) == []
print('pagos y caja de pagos OK')

print('== 4. Inventario: productos, entradas/salidas, validaciones ==')
logic.registrar_producto('Tornillo M8', 'TOR-008', 'Acero 8mm',
                         'Ferretería', 12.5, 18.0, 100, 20)
logic.registrar_producto('Alambre 12\"', 'ALB-012', 'Cobre',
                         'Ferretería', 20.0, 40.0, 5, 2)
p1 = database.buscar_producto_por_codigo('tor-008')
assert p1 is not None and p1['nombre'] == 'Tornillo M8'
try:
    logic.registrar_producto('Otro', 'TOR-008', '', 'X', 1, 2, 0, 0)
    raise AssertionError('código duplicado no rechazado')
except logic.ValidationError:
    pass
try:
    logic.validar_producto('X', 'X1', '', 'C', 10, 5, 0, 0)
    raise AssertionError('precios incoherentes no rechazados')
except logic.ValidationError:
    pass
assert logic.estado_inventario(p1) == 'Disponible'
logic.registrar_entrada(p1['id'], 'Tornillo M8', 25, 'reposición')
assert database.obtener_producto(p1['id'])['cantidad'] == 125
logic.registrar_salida(p1['id'], 'Tornillo M8', 5)
assert database.obtener_producto(p1['id'])['cantidad'] == 120
try:
    logic.registrar_salida(p1['id'], 'Tornillo M8', 9999)
    raise AssertionError('salida mayor al stock no bloqueada')
except logic.ValidationError:
    pass
movs = database.listar_movimientos(producto_id=p1['id'])
assert len(movs) == 2 and movs[0]['tipo'] == 'salida'
p2 = database.buscar_producto_por_codigo('ALB-012')
logic.registrar_salida(p2['id'], 'Alambre 12\"', 4)
assert logic.estado_inventario(database.obtener_producto(p2['id'])) == 'Stock bajo'
r = database.resumen_inventario()
assert r['n_productos'] == 2 and r['n_unidades'] == 121
print('inventario OK')

print('== 5. Ventas POS: cálculos, stock, caja, factura correlativa ==')
database.config_guardar('impuesto_pct', '18')
items = [{'producto': database.obtener_producto(p1['id']), 'cantidad': 3},
         {'producto': database.obtener_producto(p2['id']), 'cantidad': 1}]
c = logic.calcular_venta(items, 10, 18)
assert c['subtotal'] == 94.0
assert c['descuento'] == 9.4
assert c['impuesto'] == 15.23 and c['total'] == 99.83
v1 = logic.confirmar_venta(None, 'Cliente ocasional', 'efectivo', 10, items, '105')
assert round(v1['cambio'], 2) == 5.17 and v1['monto_recibido'] == 105.0
assert v1['factura'].startswith('F-') and v1['factura'].endswith('0001')
assert database.obtener_producto(p1['id'])['cantidad'] == 117
assert database.obtener_producto(p2['id'])['cantidad'] == 0
assert database.resumen_inventario()['n_agotados'] == 1
assert round(database.resumen_caja()['total'], 2) == 399.83
assert round(database.resumen_caja()['por_metodo']['efectivo'], 2) == 399.83  # 300 pago + 99.83 venta
antes = dict(database.obtener_producto(p1['id']))
try:
    logic.confirmar_venta(None, 'Cliente ocasional', 'efectivo', 0,
                          [{'producto': antes, 'cantidad': 99999}], '999999')
    raise AssertionError('venta con stock insuficiente no bloqueada')
except logic.ValidationError:
    pass
assert len(database.listar_ventas()) == 1
print('ventas POS OK')

print('== 6. Venta a crédito: cuenta por cobrar y bloqueos ==')
items2 = [{'producto': database.obtener_producto(p1['id']), 'cantidad': 2}]
v2 = logic.confirmar_venta(cli_juan['id'], 'Juan Pérez R.', 'efectivo', 0,
                           items2, '20')
assert round(v2['total'], 2) == 42.48
assert v2['monto_recibido'] == 20.0 and v2['cambio'] == 0.0
cxc = database.pendientes_listado()
assert len(cxc) == 1
assert cxc[0]['concepto'] == 'Venta ' + v2['factura'] + ' (pago parcial)'
assert round(cxc[0]['monto'], 2) == 22.48
assert round(database.resumen_caja()['total'], 2) == 419.83
try:
    logic.confirmar_venta(None, 'Cliente ocasional', 'efectivo', 0, items2, '1')
    raise AssertionError('parcial sin cliente no bloqueado')
except logic.ValidationError:
    pass
logic.registrar_entrada(p2['id'], 'Alambre 12\"', 3, 'reposición')
items3 = [{'producto': database.obtener_producto(p2['id']), 'cantidad': 2}]
v3 = logic.confirmar_venta(cli_maria['id'], 'María Gómez', 'transferencia',
                           0, items3, '')
assert round(v3['total'], 2) == 94.4 and v3['monto_recibido'] == 94.4
assert database.obtener_producto(p2['id'])['cantidad'] == 1
assert len(database.pendientes_listado()) == 1
print('crédito OK (parcial con CxC)')

print('== 7. Anulación: stock, caja y CxC revertidos ==')
logic.anular_venta(v2['id'], motivo='cliente devolvió')
assert database.obtener_venta(v2['id'])['anulada'] == 1
assert database.obtener_producto(p1['id'])['cantidad'] == 117
assert len(database.pendientes_listado()) == 0
assert round(database.resumen_caja()['total'], 2) == 494.23  # 300+99.83+94.4
assert len(database.listar_movimientos(producto_id=p1['id'],
                                       tipo='entrada')) == 2
try:
    logic.anular_venta(v2['id'])
    raise AssertionError('doble anulación no bloqueada')
except logic.ValidationError:
    pass
assert database.resumen_ventas()['n_ventas'] == 2
print('anulación OK')

print('== 8. Filtros de ventas y método de pago ==')
v4 = logic.confirmar_venta(cli_juan['id'], 'Juan Pérez R.', 'tarjeta', 0,
                           [{'producto': database.obtener_producto(p1['id']),
                             'cantidad': 1}], '')
assert v4['metodo_pago'] == 'tarjeta' and round(v4['total'], 2) == 21.24
assert len(database.listar_ventas(metodo='tarjeta')) == 1
assert len(database.listar_ventas(query='Juan')) == 2
assert len(database.listar_ventas(query='Tornillo')) == 3  # v1, v2 (anulada) y v4
assert len(database.listar_ventas(solo_activas=True)) == 3
assert len(database.detalle_venta(v4['id'])) == 1
assert round(database.resumen_caja()['por_metodo']['tarjeta'], 2) == 21.24
print('filtros de ventas OK')

print('== 9. Informes y exportaciones ==')
informe = logic.generar_informe()
assert informe['resumen']['total_clientes'] == 2
ruta_csv = logic.exportar_informe_csv(informe)
ruta_txt = logic.exportar_informe_txt(informe)
ruta_cli = logic.exportar_clientes_csv()
ruta_his = logic.exportar_historial_csv()
ruta_comp = logic.generar_comprobante(v1['id'])
ruta_pdf = logic.generar_comprobante_pdf(v1['id'])
assert os.path.exists(ruta_csv) and os.path.exists(ruta_txt)
assert os.path.exists(ruta_cli) and os.path.exists(ruta_his)
assert os.path.exists(ruta_comp)
assert pathlib.Path(ruta_pdf).read_bytes().startswith(b'%PDF-')
assert 'INFORME DE CLIENTES Y PAGOS' in pathlib.Path(ruta_txt).read_text(encoding='utf-8')
print('informes y exportaciones OK')

print('== 10. Configuración e identidad ==')
logic.guardar_ajustes('Ferretería del Norte', 'Ana', 18.0, 'es_ES')
assert logic.obtener_identidad() == {
    'empresa': 'Ferretería del Norte', 'usuario': 'Ana'}
assert logic.obtener_impuesto_pct() == 18.0
importe_original = database.listar_pagos()[0]['monto']
assert database.config_obtener('region') == 'es_ES'
assert '€' in logic.formatear_dinero(1234.5)
assert logic.parsear_numero('1.234,50') == 1234.5
assert logic.parsear_numero('1234.50') == 1234.5
fecha_local = logic.formatear_fecha('2026-12-24')
assert logic.validar_fecha(fecha_local) == '2026-12-24'
assert database.listar_pagos()[0]['monto'] == importe_original
logic.guardar_region('en_US')
assert logic.parsear_numero('1,234.50') == 1234.5
logic.guardar_region('es_DO')
print('configuración OK')

print('== 11. Respaldo SQLite y respaldo diario ==')
carpeta_datos_original = database.DATA_DIR
carpeta_datos_prueba = pathlib.Path(tempfile.mkdtemp(prefix='respaldo_auditoria_'))
database.DATA_DIR = carpeta_datos_prueba
ruta_respaldo = pathlib.Path(logic.respaldar_base_de_datos())
respaldo = sqlite3.connect(ruta_respaldo)
try:
    assert respaldo.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    assert respaldo.execute('SELECT COUNT(*) FROM clientes').fetchone()[0] == 2
finally:
    respaldo.close()
ruta_diaria = logic.respaldar_automaticamente()
assert ruta_diaria and pathlib.Path(ruta_diaria).exists()
assert logic.respaldar_automaticamente() is None
database.DATA_DIR = carpeta_datos_original
shutil.rmtree(carpeta_datos_prueba)
print('respaldos OK')

print('== 12. Cierre diario de caja ==')
hoy = logic.fecha_hoy()
resumen_hoy = database.resumen_caja(hoy, hoy)
efectivo_esperado = resumen_hoy['por_metodo'].get('efectivo', 0)
cierre = logic.cerrar_caja(efectivo_esperado + 3, hoy)
assert cierre['efectivo_esperado'] == efectivo_esperado
assert cierre['diferencia'] == 3
assert cierre['movimientos'] == resumen_hoy['movimientos']
assert logic.obtener_cierre_caja(hoy)['usuario'] == 'Ana'
try:
    logic.cerrar_caja(efectivo_esperado, hoy)
    raise AssertionError('segundo cierre del día no rechazado')
except logic.ValidationError:
    pass
print('cierre de caja OK')

print('== 13. Cobranza: antigüedad de cuentas por cobrar ==')
# Deuda vieja (vencida) y pago pendiente con fecha futura (no vencido):
# así la prueba no depende del desfase local/UTC de SQLite date('now')
fecha_vieja_cxb = (datetime.date.today() - datetime.timedelta(days=120)).isoformat()
fecha_futura_cxb = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
logic.registrar_pago(cli_juan['id'], 500, fecha_vieja_cxb, 'Deuda vieja',
                     estado='pendiente')
logic.registrar_pago(cli_maria['id'], 200, fecha_futura_cxb, 'Pago próximo',
                     estado='pendiente')
cobranza = logic.listar_cobranza()
assert len(cobranza) == 2
assert cobranza[0]['concepto'] == 'Deuda vieja'  # más antiguo primero
assert cobranza[0]['dias'] > 90
assert logic.estado_real(cobranza[0]) == 'vencido'
assert logic.estado_real(cobranza[1]) == 'pendiente'
assert cobranza[1]['dias'] <= 0
assert len(logic.listar_cobranza(solo_vencidos=True)) == 1
datos_cxb = logic.antiguedad_cxc()
assert datos_cxb['total_por_cobrar'] == 700.0
assert datos_cxb['monto_vencido'] == 500.0
assert datos_cxb['pagos_pendientes'] == 2 and datos_cxb['pagos_vencidos'] == 1
assert datos_cxb['clientes_con_deuda'] == 2
# Los tramos de antigüedad deben sumar el total pendiente
assert round(sum(t['monto'] for t in datos_cxb['tramos']), 2) == \
    round(datos_cxb['total_por_cobrar'], 2)
assert sum(t['pagos'] for t in datos_cxb['tramos']) == 2
viejo = next(t for t in datos_cxb['tramos'] if t['monto'] == 500.0)
assert viejo['etiqueta'] == 'Más de 90 días' and viejo['pagos'] == 1
ruta_cxb = logic.exportar_cobranza_csv()
assert os.path.exists(ruta_cxb)
contenido_cxb = pathlib.Path(ruta_cxb).read_text(encoding='utf-8-sig')
assert 'Deuda vieja' in contenido_cxb
assert contenido_cxb.splitlines()[0].startswith('ID,Cliente')
print('cobranza OK')

print('== 14. Persistencia y respaldo ==')
assert len(database.listar_clientes()) == 2
assert len(database.listar_ventas()) == 4
assert len(database.listar_movimientos()) == 10
assert database.resumen_actual()['total_clientes'] == 2
shutil.copy2(database.DB_PATH, pathlib.Path(CARPETA_EXPORT) / 'respaldo.db')
assert (pathlib.Path(CARPETA_EXPORT) / 'respaldo.db').exists()
print('persistencia OK')

print('== 15. Integridad final: sin huérfanos ni duplicados ==')
conn = database.conectar()
assert conn.execute('SELECT COUNT(*) FROM venta_detalles d LEFT JOIN '
                    'ventas v ON v.id = d.venta_id WHERE v.id IS NULL').fetchone()[0] == 0
assert conn.execute('SELECT COUNT(*) FROM caja c LEFT JOIN ventas v ON '
                    "v.id = c.venta_id WHERE c.origen = 'venta' "
                    'AND c.venta_id IS NOT NULL AND v.id IS NULL').fetchone()[0] == 0
assert conn.execute('SELECT COUNT(*) FROM pagos p LEFT JOIN clientes c '
                    'ON c.id = p.cliente_id WHERE c.id IS NULL').fetchone()[0] == 0
assert conn.execute('SELECT COUNT(*) FROM movimientos_inventario m LEFT JOIN '
                    'productos p ON p.id = m.producto_id '
                    'WHERE p.id IS NULL').fetchone()[0] == 0
assert conn.execute('SELECT factura FROM ventas GROUP BY factura '
                    'HAVING COUNT(*) > 1').fetchall() == []
assert round(database.resumen_caja()['total'], 2) == 515.47
conn.close()
print('integridad OK')

try:
    database.eliminar_producto(p1['id'])
    raise AssertionError('producto con ventas se eliminó')
except database.DatabaseError:
    pass
assert database.obtener_producto(p1['id']) is not None

conn = database.conectar()
conn.execute("UPDATE caja SET monto = 105 WHERE venta_id = ?", (v1['id'],))
conn.commit()
conn.close()
database.inicializar_bd()
conn = database.conectar()
monto_v1 = conn.execute(
    "SELECT monto FROM caja WHERE venta_id = ?", (v1['id'],)
).fetchone()['monto']
conn.close()
assert round(monto_v1, 2) == 99.83

items_reg = [{
    'producto': database.obtener_producto(p1['id']), 'cantidad': 1}]
v_reg = logic.confirmar_venta(
    cli_juan['id'], database.obtener_cliente(cli_juan['id'])['nombre'],
    'efectivo', 0, items_reg, '0')
concepto_reg = f"Venta {v_reg['factura']} (pago parcial)"
logic.registrar_pago(
    cli_juan['id'], 7, logic.fecha_hoy(), concepto_reg, estado='pagado')
logic.anular_venta(v_reg['id'], motivo='regresion')
pagos_reg = database.listar_pagos(id_cliente=cli_juan['id'])
assert any(p['concepto'] == concepto_reg and p['estado'] == 'pagado'
           for p in pagos_reg)
assert not any(p['concepto'] == concepto_reg and p['estado'] == 'pendiente'
               for p in pagos_reg)

print('AUDITORIA-OK')
