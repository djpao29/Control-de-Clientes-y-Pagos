# Control de Clientes y Pagos

Aplicación de escritorio para Windows (Python + CustomTkinter + SQLite) con una
interfaz administrativa profesional en tema oscuro: menú lateral con perfil,
dashboard con gráficos sobre datos reales, tablas con estados de color,
formularios validados y secciones de reportes y configuración.

## Estructura del proyecto

| Archivo        | Responsabilidad                                         |
|----------------|---------------------------------------------------------|
| `main.py`      | Punto de entrada de la aplicación                       |
| `database.py`  | Capa de datos: SQLite, CRUD, migraciones y estadísticas |
| `logic.py`     | Capa de lógica: validaciones y reglas de negocio        |
| `ui.py`        | Interfaz: sidebar, dashboard, tablas, gráficos y modales |
| `Ejecutar.bat` | Lanzador con verificación de Python y dependencias      |
| `clientes_pagos.db` | Base de datos (se crea y migra automáticamente)  |

## Requisitos

- Python 3.10 o superior
- `customtkinter`

```powershell
pip install customtkinter
```

## Ejecución

Opción 1 (doble clic): ejecuta `Ejecutar.bat`.

Opción 2:

```powershell
python main.py
```

## Secciones

1. **Dashboard**: KPIs reales (total de clientes, clientes activos, ingresos del
   mes, pagos pendientes), gráficos de ingresos por mes, evolución de pagos y
   comparación recibidos vs. pendientes, más actividad reciente. Selector de
   período (3/6/12 meses), botón de actualizar y generación de informes.
2. **Clientes**: tabla con búsqueda, alta, edición y eliminación con
   confirmación. El teléfono es opcional.
3. **Pagos**: registro con selector de cliente, filtros por cliente y estado,
   acciones por fila (editar, confirmar como pagado, eliminar).
4. **Historial de pagos**: todos los movimientos con badges de estado
   (verde = pagado, amarillo = pendiente, rojo = vencido) y exportación CSV.
5. **Reportes**: informes por período con totales reales, top de clientes y
   exportación a CSV/TXT.
6. **Configuración**: identidad del sistema (empresa y usuario del sidebar),
   respaldo de la base de datos con fecha e información técnica.

## Validaciones y reglas

- Nombre: mínimo 2 caracteres, único (sin importar mayúsculas).
- Teléfono: opcional; si se indica, solo dígitos (8 a 15) y único.
- Dirección: obligatoria.
- Monto: número mayor que cero.
- Fecha: formato AAAA-MM-DD (por defecto la fecha de hoy).
- Concepto: obligatorio.
- Estado de pago: `pagado` o `pendiente`; un pendiente con fecha pasada se
  muestra como vencido. Todo se guarda en SQLite; no hay datos simulados.

## Notas

- La base de datos se crea sola en la primera ejecución y se migra
  automáticamente entre versiones (columna `estado`, teléfono opcional).
- Para empezar de cero basta con borrar `clientes_pagos.db`.
- Los informes se exportan a la carpeta `reportes/` y los respaldos a
  `respaldos/` (ambas excluidas del repositorio por `.gitignore`).