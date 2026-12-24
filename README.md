# Control de Clientes y Pagos

## Ejecución

En Windows, abre `Ejecutar.bat`. El lanzador verifica las dependencias de la
interfaz y los comprobantes PDF antes de iniciar.

## Copias de seguridad

Al iniciar, el sistema crea automáticamente una copia diaria de SQLite en
`respaldos`. Conserva las 30 copias diarias más recientes. También se puede
crear una copia manual desde **Configuración > Mantenimiento de datos**.

## Comprobantes PDF

El POS genera el comprobante en PDF y lo abre con el visor predeterminado de
Windows. Para imprimir, usa `Ctrl+P` desde ese visor. Se conserva también el
comprobante de texto en `reportes`.

## Cierre de caja

En la sección **Caja**, pulsa **Cerrar día**, introduce el efectivo contado y
confirma. El cierre guarda los ingresos, el efectivo esperado y contado, la
diferencia, el desglose por método de pago y el usuario. Solo se permite un
cierre por fecha.

## País, moneda y formatos

En **Configuración**, selecciona un país para mostrar moneda, números y fechas
con su formato regional. Este ajuste no convierte ni modifica los importes
guardados: al cambiar de moneda, también cambia cómo se etiqueta el historial.
Las fechas se siguen almacenando internamente en formato ISO y solo se adaptan
al mostrarlas. Hay perfiles disponibles para República Dominicana, Estados
Unidos, España, México, Colombia, Argentina, Chile, Perú, Brasil, Guatemala,
Costa Rica, Canadá, Reino Unido y Japón.