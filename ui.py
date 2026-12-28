"""
Capa de interfaz profesional: menú lateral con perfil, dashboard con
gráficos sobre datos reales de SQLite, tablas con estados de color,
formularios validados y secciones de reportes y configuración.
Solo llama a la capa de lógica (logic.py) y lectura puntual de datos.
"""
import math
import tkinter as tk
from tkinter import messagebox, simpledialog

import customtkinter as ctk

import database
import logic

# ------------------------------------------------------------------ TEMA
C_FONDO = "#0B1120"       # fondo principal (azul marino muy oscuro)
C_SIDEBAR = "#172235"     # menú lateral
C_PANEL = "#1B2433"       # paneles y tarjetas
C_PANEL2 = "#161E2B"      # filas alternadas / fondo de entradas
C_CARD2 = "#22304A"       # hover y elementos elevados
C_BORDE = "#2A3B52"       # bordes sutiles
C_ACENTO = "#3B82F6"      # azul principal
C_ACENTO_H = "#2563EB"    # hover del acento
C_CLARO = "#93C5FD"       # azul claro para hovers de barras
C_TEXTO = "#E6EDF7"
C_SUB = "#93A4C3"
C_VERDE = "#2EA043"       # pagos realizados
C_AMARILLO = "#D29922"    # pagos pendientes
C_ROJO = "#F85149"        # pagos vencidos / error
C_VIOLETA = "#8B5CF6"     # acento para ingresos
C_SELECCION = "#27406B"

FONT = ("Segoe UI", 13)
FONT_TITULO = ("Segoe UI", 22, "bold")
FONT_SUB = ("Segoe UI", 14)
FONT_MED = ("Segoe UI", 13, "bold")
FONT_SMALL = ("Segoe UI", 11)
FONT_CIFRA = ("Segoe UI", 26, "bold")
FONT_ICONO = ("Segoe UI Emoji", 16)
FONT_SIMBOLO = ("Segoe UI Symbol", 13)

ICONOS_NAV = {
    "dashboard": "📊",
    "clientes": "👥",
    "pagos": "💳",
    "historial": "📜",
    "cobranza": "📞",
    "inventario": "📦",
    "pos": "🛒",
    "ventas": "🧾",
    "caja": "🪙",
    "reportes": "📈",
    "configuracion": "⚙",
}
ICONOS_TARJETAS = {
    "clientes": "👥",
    "activos": "⚡",
    "ingresos": "💰",
    "pendientes": "⏳",
    "por_cobrar": "📞",
    "ventas_mes": "🧾",
    "ingresos_ventas": "💰",
}

ESTADOS_TEXTO = {"pagado": "Pagado", "pendiente": "Pendiente", "vencido": "Vencido"}
ESTADOS_FILTRO = {"Todos": None, "Pagados": "pagado",
                  "Pendientes": "pendiente", "Vencidos": "vencido"}


# -------------------------------------------------------------- UTILIDADES
def _rgb(color):
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _mezclar(c1, c2, factor):
    """Interpola dos colores hex (factor 0..1) para animaciones suaves."""
    r1, g1, b1 = _rgb(c1)
    r2, g2, b2 = _rgb(c2)
    r = round(r1 + (r2 - r1) * factor)
    g = round(g1 + (g2 - g1) * factor)
    b = round(b1 + (b2 - b1) * factor)
    return f"#{r:02x}{g:02x}{b:02x}"


def _categorias_menu(categorias):
    """Mantiene las categorías de la base y aplica el orden de la interfaz."""
    categorias = list(categorias or [])
    for categoria in ("punto de venta", "General"):
        if categoria not in categorias:
            categorias.append(categoria)
    prioridad = {"punto de venta": 0, "General": 1}
    return sorted(categorias, key=lambda categoria: (
        prioridad.get(categoria, 2), categoria.casefold()))


def animar_fondo(widget, desde, hasta, pasos=5, intervalo=26):
    """Transición suave de color de fondo (animación discreta)."""
    def paso(i):
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        widget.configure(fg_color=_mezclar(desde, hasta, i / pasos))
        if i < pasos:
            widget.after(intervalo, lambda: paso(i + 1))
    paso(0)


def fmt_dinero(valor):
    return logic.formatear_dinero(valor)


def fmt_diferencia(valor):
    signo = "+" if valor >= 0 else "-"
    return f"{signo}{fmt_dinero(abs(valor))}"


def fmt_corto(valor):
    """Formato compacto para ejes y etiquetas de gráficos."""
    if abs(valor) >= 1_000_000:
        return f"{logic.formatear_numero(valor / 1_000_000, 1)}M"
    if abs(valor) >= 1_000:
        return f"{logic.formatear_numero(valor / 1_000, 1)}K"
    decimales = 0 if float(valor).is_integer() else 1
    return logic.formatear_numero(valor, decimales)


def etiqueta_mes(mes):
    """Devuelve el nombre del mes según la región seleccionada."""
    return logic.formatear_mes(mes)


def meses_entre(desde, hasta, maximo=12):
    """Lista de meses 'AAAA-MM' del rango (máximo los últimos 'maximo').
    Acepta fechas completas 'AAAA-MM-DD' o solo 'AAAA-MM'."""
    y1, m1 = [int(p) for p in desde[:7].split("-")]
    y2, m2 = [int(p) for p in hasta[:7].split("-")]
    total = (y2 * 12 + m2 - 1) - (y1 * 12 + m1 - 1) + 1
    total = min(total, maximo)
    inicio = (y2 * 12 + m2 - 1) - (total - 1)
    resultado = []
    for indice in range(total):
        pos = inicio + indice
        resultado.append(f"{pos // 12:04d}-{pos % 12 + 1:02d}")
    return resultado


def valor_max_bonito(valor):
    """Redondea el máximo del eje hacia un número 'limpio' para el gráfico."""
    if valor <= 0:
        return 1.0
    exponente = math.floor(math.log10(valor))
    base = 10 ** exponente
    for multiplicador in (1, 1.5, 2, 2.5, 5, 10):
        if valor <= base * multiplicador:
            return base * multiplicador
    return base * 10


def iniciales(texto):
    """Iniciales para el avatar: 'Juan Pérez' -> 'JP'."""
    partes = [p for p in texto.split() if p]
    if not partes:
        return "•"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[1][0]).upper()


def _color_de_estado(texto):
    """Color del badge según el estado (verde/amarillo/rojo; azul por defecto)."""
    t = str(texto).strip().lower()
    if "pagado" in t:
        return C_VERDE, str(texto)
    if "pendiente" in t:
        return C_AMARILLO, str(texto)
    if "vencido" in t:
        return C_ROJO, str(texto)
    if "agotado" in t:
        return C_ROJO, str(texto)
    if "anulada" in t:
        return C_ROJO, str(texto)
    if "activa" in t:
        return C_VERDE, str(texto)
    if "stock bajo" in t:
        return C_AMARILLO, str(texto)
    if "entrada" in t:
        return C_VERDE, str(texto)
    if "salida" in t:
        return C_ROJO, str(texto)
    if "disponible" in t:
        return C_VERDE, str(texto)
    return C_ACENTO, str(texto)


# --------------------------------------------------------- BOTÓN CON ICONO
class BotonAccion(ctk.CTkFrame):
    """Botón estilo con icono opcional y efecto hover animado."""

    def __init__(self, master, texto, comando=None, icono=None,
                 fuente_icono=FONT_ICONO, fg_color=C_PANEL2, hover_color="#2C3E5C",
                 texto_color=C_TEXTO, altura=38, **kw):
        super().__init__(master, fg_color=fg_color, corner_radius=10,
                     border_width=1, border_color=C_BORDE, height=altura, **kw)
        self._fg = fg_color
        self._hover = hover_color
        self._comando = comando
        interior = ctk.CTkFrame(self, fg_color="transparent")
        interior.pack(fill="both", expand=True)
        if icono:
            ctk.CTkLabel(interior, text=icono, font=fuente_icono,
                         text_color=texto_color).pack(side="left", padx=(14, 0))
        ctk.CTkLabel(interior, text=texto, font=FONT,
                     text_color=texto_color).pack(
            side="left", padx=(8 if icono else 14, 14), pady=7)
        self._bindar(interior, self._clic)
        self.bind("<Button-1>", self._clic)
        self.bind("<Enter>", self._entrar)
        self.bind("<Leave>", self._salir)

    def _bindar(self, widget, comando):
        widget.bind("<Button-1>", lambda e: comando())
        for hijo in widget.winfo_children():
            self._bindar(hijo, comando)

    def _clic(self, evento=None):
        if self._comando:
            self._comando()

    def _entrar(self, evento=None):
        if not getattr(self, "_ocupado", False):
            animar_fondo(self, self._fg, self._hover, 3, 20)

    def _salir(self, evento=None):
        if not getattr(self, "_ocupado", False):
            animar_fondo(self, self._hover, self._fg, 3, 20)


def _estilo_entrada(entrada):
    """Aplica el estilo oscuro consistente a un CTkEntry."""
    entrada.configure(fg_color=C_PANEL2, border_color=C_BORDE,
                      border_width=1, text_color=C_TEXTO)
    return entrada


def _estilo_combo(desplegable):
    """Aplica el estilo oscuro consistente a un CTkComboBox."""
    desplegable.configure(fg_color=C_PANEL2, border_color=C_BORDE,
                          border_width=1, text_color=C_TEXTO,
                          button_color=C_CARD2, button_hover_color="#2C3E5C")
    return desplegable


# --------------------------------------------------- TABLA PROFESIONAL
class TablaProfesional(ctk.CTkFrame):
    """Tabla con cabecera destacada, filas alternadas, badges de estado,
    selección por clic, hover animado y botones de acción por fila."""

    def __init__(self, master, columnas, anchos=None, alto_fila=44,
                 badge_col=None, acciones=False, scrolleable=True, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        self.columnas = columnas
        self.anchos = anchos or [1] * len(columnas)
        self.badge_col = badge_col
        self.acciones = acciones
        self.alto_fila = alto_fila
        self._filas = []          # (id_registro, frame, color_base)
        self._seleccion = None
        self._frame_sel = None
        self._callback = None
        self._edit = None
        self._borrar = None
        self._marcar = None
        self._datos = []          # filas actuales (para ordenar por columna)
        self._lbls_cab = []       # (label de cabecera, índice de columna)
        self._desc = {}           # sentido de orden por columna

        # Cabecera destacada
        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=10,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x")
        for indice, (col, ancho) in enumerate(zip(self.columnas, self.anchos)):
            lbl = ctk.CTkLabel(cabecera, text=col, text_color=C_TEXTO,
                               font=("Segoe UI", 12, "bold"),
                               width=int(ancho * 130), anchor="w")
            lbl.pack(side="left", padx=12, pady=9)
            lbl.bind("<Button-1>", lambda e, i=indice: self.ordenar(i))
            self._lbls_cab.append((lbl, indice))
        if self.acciones:
            ctk.CTkLabel(cabecera, text="Acciones", text_color=C_TEXTO,
                         font=("Segoe UI", 12, "bold"), width=110,
                         anchor="w").pack(side="left", padx=4, pady=9)

        # Cuerpo
        if scrolleable:
            self.cuerpo = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                                 corner_radius=10, height=380)
        else:
            self.cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        self.cuerpo.pack(fill="both", expand=True, pady=(8, 0))
        self._vacio = ctk.CTkLabel(self.cuerpo, text="Sin registros para mostrar.",
                                   text_color=C_SUB, font=FONT_SMALL)

    def conectar_callback(self, callback):
        """callback(id_registro) al hacer clic en una fila."""
        self._callback = callback

    def conectar_acciones(self, editar, borrar, marcar=None):
        """Botones de acción por fila: editar(id), borrar(id) y opcional marcar(id)."""
        self._edit = editar
        self._borrar = borrar
        self._marcar = marcar

    def limpiar(self):
        for _, frame, _ in self._filas:
            frame.destroy()
        self._filas = []
        self._datos = []
        self._seleccion = None
        self._frame_sel = None
        for lbl, indice in self._lbls_cab:
            lbl.configure(text=self.columnas[indice])
        self._vacio.pack(fill="x", pady=12)

    def cargar(self, filas):
        """filas: lista de (id_registro, [texto por columna])."""
        self.limpiar()
        self._datos = list(filas)
        if not filas:
            self._vacio.pack(fill="x", pady=12)
            return
        for i, (id_registro, celdas) in enumerate(filas):
            base = C_PANEL if i % 2 else C_PANEL2
            frame = ctk.CTkFrame(self.cuerpo, fg_color=base, corner_radius=8,
                                 height=self.alto_fila)
            frame.pack(fill="x", pady=2)
            if self.acciones and self._edit and self._borrar:
                caja_acciones = ctk.CTkFrame(frame, fg_color="transparent")
                caja_acciones.pack(side="right", padx=10)
                if self._marcar:
                    ctk.CTkButton(caja_acciones, text="✓", width=34, height=28,
                                  font=FONT_SIMBOLO, fg_color="transparent",
                                  hover_color="#1E4D2B", text_color="#3FB950",
                                  command=lambda k=id_registro: self._marcar(k)).pack(
                        side="left", padx=(0, 4))
                ctk.CTkButton(caja_acciones, text="✎", width=34, height=28,
                              font=FONT_SIMBOLO, fg_color="transparent",
                              hover_color=C_CARD2, text_color=C_SUB,
                              command=lambda k=id_registro: self._edit(k)).pack(
                    side="left", padx=(0, 4))
                ctk.CTkButton(caja_acciones, text="✕", width=34, height=28,
                              font=FONT_SIMBOLO, fg_color="transparent",
                              hover_color="#4A2026", text_color="#F16A63",
                              command=lambda k=id_registro: self._borrar(k)).pack(
                    side="left")
            for indice, (texto, ancho) in enumerate(zip(celdas, self.anchos)):
                if indice == self.badge_col:
                    color, etiqueta = _color_de_estado(texto)
                    lbl = ctk.CTkLabel(frame, text=etiqueta, fg_color=color,
                                       text_color="#FFFFFF", corner_radius=8,
                                       font=("Segoe UI", 11, "bold"),
                                       width=int(ancho * 100), anchor="w")
                else:
                    lbl = ctk.CTkLabel(frame, text=str(texto), text_color=C_TEXTO,
                                       font=FONT, width=int(ancho * 130),
                                       anchor="w")
                lbl.pack(side="left", padx=12, pady=6)
                lbl.bind("<Button-1>", lambda e, f=frame, k=id_registro: self._clic(f, k))
            frame.bind("<Button-1>", lambda e, f=frame, k=id_registro: self._clic(f, k))
            frame.bind("<Enter>", lambda e, f=frame, b=base: self._hover(f, b))
            frame.bind("<Leave>", lambda e, f=frame, b=base: self._fin_hover(f, b))
            self._filas.append((id_registro, frame, base))

    def _clave(self, texto):
        """Clave de ordenación: números primero, luego texto."""
        t = str(texto).strip()
        try:
            return (0, logic.parsear_numero(t))
        except logic.ValidationError:
            return (1, t.lower())

    def ordenar(self, col):
        """Ordena por la columna; un segundo clic sobre ella invierte el sentido."""
        if not self._datos:
            return
        descendente = self._desc.get(col, False)
        self._desc[col] = not descendente
        filas = sorted(self._datos, key=lambda f: self._clave(f[1][col]),
                       reverse=descendente)
        for lbl, indice in self._lbls_cab:
            base = self.columnas[indice]
            if indice == col:
                lbl.configure(text=base + ("  ▼" if descendente else "  ▲"))
            else:
                lbl.configure(text=base)
        self.cargar(filas)

    def _clic(self, frame, id_registro):
        self._seleccion = id_registro
        self._frame_sel = frame
        for _, f, base in self._filas:
            f.configure(fg_color=C_SELECCION if f is frame else base)
        if self._callback:
            self._callback(id_registro)

    def _hover(self, frame, base):
        if self._frame_sel is not frame:
            animar_fondo(frame, base, "#22304A", 3, 18)

    def _fin_hover(self, frame, base):
        if self._frame_sel is not frame:
            animar_fondo(frame, "#22304A", base, 3, 18)

    def seleccion(self):
        return self._seleccion


# ------------------------------------------------------------ GRÁFICOS
class GraficoBarras(ctk.CTkFrame):
    """Gráfico de barras dibujado con Canvas de Tkinter.

    Los datos provienen siempre de SQLite (capa logic/database);
    se anima el crecimiento de las barras y se muestra un tooltip
    al pasar el cursor sobre cada barra.
    """

    def __init__(self, master, titulo, subtitulo="", fmt=fmt_corto, **kw):
        super().__init__(master, fg_color=C_PANEL, corner_radius=12,
                     border_width=1, border_color=C_BORDE, **kw)
        self._datos = []
        self._factor = 1.0
        self._hover = None
        self._zonas = []
        self._pendiente = False
        self._fmt = fmt
        superior = ctk.CTkFrame(self, fg_color="transparent")
        superior.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(superior, text=titulo, font=FONT_SUB,
                     text_color=C_TEXTO).pack(side="left")
        self.lbl_info = ctk.CTkLabel(superior, text=subtitulo, font=FONT_SMALL,
                                     text_color=C_SUB)
        self.lbl_info.pack(side="right")
        self.canvas = tk.Canvas(self, bg=C_PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=(6, 12))
        self.canvas.bind("<Configure>", self._al_redimensionar)
        self.canvas.bind("<Motion>", self._al_mover)
        self.canvas.bind("<Leave>", self._al_salir)

    def set_datos(self, datos):
        """datos: [(etiqueta, valor)] con valores reales de la base."""
        self._datos = list(datos)
        self._hover = None
        self._animar()

    def _animar(self):
        pasos, intervalo = 8, 26

        def paso(i):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self._factor = i / pasos
            self._dibujar()
            if i < pasos:
                self.after(intervalo, lambda: paso(i + 1))
        paso(0)

    def _al_redimensionar(self, evento):
        if self._pendiente:
            return
        self._pendiente = True
        self.after(140, self._redibujar)

    def _redibujar(self):
        self._pendiente = False
        self._dibujar()

    def _al_mover(self, evento):
        indice, texto = None, None
        for x0, x1, y_top, i, tip in self._zonas:
            if x0 - 8 <= evento.x <= x1 + 8 and evento.y >= y_top - 12:
                indice, texto = i, tip
                break
        if indice != self._hover:
            self._hover = indice
            self._dibujar()
            self._tooltip(evento, texto)

    def _al_salir(self, evento):
        self._hover = None
        self._dibujar()
        self.canvas.delete("tip")

    def _tooltip(self, evento, texto):
        self.canvas.delete("tip")
        if texto is None:
            return
        ancho_tip = len(texto) * 7 + 24
        x = min(evento.x + 14, self.canvas.winfo_width() - ancho_tip - 4)
        y = max(evento.y - 38, 4)
        self.canvas.create_rectangle(x, y, x + ancho_tip, y + 26,
                                     fill=C_BORDE, outline=C_ACENTO, tags=("tip",))
        self.canvas.create_text(x + ancho_tip / 2, y + 13, text=texto,
                                tags=("tip",), fill=C_TEXTO, font=FONT_SMALL)

    def _dibujar(self):
        self.canvas.delete("all")
        ancho = self.canvas.winfo_width()
        alto = self.canvas.winfo_height()
        if ancho < 80 or alto < 80:
            return
        if not self._datos or max(v for _, v in self._datos) <= 0:
            self.canvas.create_text(ancho / 2, alto / 2,
                                    text="Sin datos en el período seleccionado",
                                    fill=C_SUB, font=("Segoe UI", 12))
            self._zonas = []
            return
        ml, mr, mt, mb = 56, 14, 18, 32
        pw = ancho - ml - mr
        ph = alto - mt - mb
        maximo = valor_max_bonito(max(v for _, v in self._datos))
        divisiones = 4
        for d in range(divisiones + 1):
            y = mt + ph * d / divisiones
            valor = maximo * (1 - d / divisiones)
            self.canvas.create_line(ml, y, ancho - mr, y, fill="#243447")
            self.canvas.create_text(ml - 8, y, text=self._fmt(valor),
                                    anchor="e", fill=C_SUB, font=("Segoe UI", 10))
        n = len(self._datos)
        ranura = pw / n
        ancho_bar = min(48, ranura * 0.55)
        self._zonas = []
        for i, (etiqueta, valor) in enumerate(self._datos):
            centro = ml + ranura * i + ranura / 2
            altura = ph * (valor / maximo) * self._factor
            x0, x1 = centro - ancho_bar / 2, centro + ancho_bar / 2
            y0, y1 = mt + ph - altura, mt + ph
            color = C_CLARO if self._hover == i else C_ACENTO
            self.canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            self._zonas.append((x0, x1, y0, i, f"{etiqueta}: {self._fmt(valor)}"))
            if self._factor > 0.9 and valor > 0:
                self.canvas.create_text(centro, y0 - 10, text=self._fmt(valor),
                                        fill=C_TEXTO, font=("Segoe UI", 10, "bold"))
            self.canvas.create_text(centro, y1 + 14, text=etiqueta,
                                    fill=C_SUB, font=("Segoe UI", 10))


class GraficoLinea(ctk.CTkFrame):
    """Evolución en el tiempo (línea + área) con datos reales de SQLite."""

    def __init__(self, master, titulo, subtitulo="", fmt=fmt_corto, **kw):
        super().__init__(master, fg_color=C_PANEL, corner_radius=12,
                     border_width=1, border_color=C_BORDE, **kw)
        self._datos = []
        self._factor = 1.0
        self._hover = None
        self._puntos = []
        self._pendiente = False
        self._fmt = fmt
        superior = ctk.CTkFrame(self, fg_color="transparent")
        superior.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(superior, text=titulo, font=FONT_SUB,
                     text_color=C_TEXTO).pack(side="left")
        self.lbl_info = ctk.CTkLabel(superior, text=subtitulo, font=FONT_SMALL,
                                     text_color=C_SUB)
        self.lbl_info.pack(side="right")
        self.canvas = tk.Canvas(self, bg=C_PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=(6, 12))
        self.canvas.bind("<Configure>", self._al_redimensionar)
        self.canvas.bind("<Motion>", self._al_mover)
        self.canvas.bind("<Leave>", self._al_salir)

    def set_datos(self, datos):
        """datos: [(etiqueta, valor)] con valores reales de la base."""
        self._datos = list(datos)
        self._hover = None
        self._animar()

    def _animar(self):
        pasos, intervalo = 8, 26

        def paso(i):
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self._factor = i / pasos
            self._dibujar()
            if i < pasos:
                self.after(intervalo, lambda: paso(i + 1))
        paso(0)

    def _al_redimensionar(self, evento):
        if self._pendiente:
            return
        self._pendiente = True
        self.after(140, self._redibujar)

    def _redibujar(self):
        self._pendiente = False
        self._dibujar()

    def _al_mover(self, evento):
        indice, texto = None, None
        mejor = 26
        for x, y, i, tip in self._puntos:
            distancia = abs(evento.x - x)
            if distancia < mejor and abs(evento.y - y) < 60:
                mejor = distancia
                indice, texto = i, tip
        if indice != self._hover:
            self._hover = indice
            self._dibujar()
            self._tooltip(evento, texto)

    def _al_salir(self, evento):
        self._hover = None
        self._dibujar()
        self.canvas.delete("tip")

    def _tooltip(self, evento, texto):
        self.canvas.delete("tip")
        if texto is None:
            return
        ancho_tip = len(texto) * 7 + 24
        x = min(evento.x + 14, self.canvas.winfo_width() - ancho_tip - 4)
        y = max(evento.y - 38, 4)
        self.canvas.create_rectangle(x, y, x + ancho_tip, y + 26,
                                     fill=C_BORDE, outline=C_ACENTO, tags=("tip",))
        self.canvas.create_text(x + ancho_tip / 2, y + 13, text=texto,
                                tags=("tip",), fill=C_TEXTO, font=FONT_SMALL)
    def _dibujar(self):
        self.canvas.delete("all")
        ancho = self.canvas.winfo_width()
        alto = self.canvas.winfo_height()
        if ancho < 80 or alto < 80:
            return
        if not self._datos:
            self.canvas.create_text(ancho / 2, alto / 2,
                                    text="Sin datos en el período seleccionado",
                                    fill=C_SUB, font=("Segoe UI", 12))
            self._puntos = []
            return
        ml, mr, mt, mb = 44, 14, 16, 30
        pw = ancho - ml - mr
        ph = alto - mt - mb
        maximo = max(1, valor_max_bonito(max(v for _, v in self._datos)))
        divisiones = 4
        for d in range(divisiones + 1):
            y = mt + ph * d / divisiones
            valor = maximo * (1 - d / divisiones)
            self.canvas.create_line(ml, y, ancho - mr, y, fill="#243447")
            self.canvas.create_text(ml - 8, y, text=self._fmt(valor),
                                    anchor="e", fill=C_SUB, font=("Segoe UI", 10))
        n = len(self._datos)
        self._puntos = []
        coords = []
        for i, (etiqueta, valor) in enumerate(self._datos):
            if n == 1:
                x = ml + pw / 2
            else:
                x = ml + pw * i / (n - 1)
            y = mt + ph * (1 - (valor / maximo) * self._factor)
            coords.append((x, y))
            self._puntos.append((x, y, i, f"{etiqueta}: {self._fmt(valor)}"))
        # Área sombreada bajo la línea (solo la parte animada)
        visibles = min(len(coords), max(2, int(n * self._factor) + 1))
        if visibles > 1:
            puntos_area = coords[:visibles]
            self.canvas.create_polygon(
                [puntos_area[0][0], mt + ph] +
                [c for par in puntos_area for c in par] +
                [puntos_area[-1][0], mt + ph],
                fill="#17324E", outline="")
        # Línea y puntos
        for i in range(visibles - 1):
            self.canvas.create_line(*coords[i], *coords[i + 1],
                                    fill="#60A5FA", width=2)
        for i, (x, y) in enumerate(coords[:visibles]):
            color = C_CLARO if self._hover == i else "#60A5FA"
            radio = 5 if self._hover == i else 4
            self.canvas.create_oval(x - radio, y - radio, x + radio, y + radio,
                                    fill=color, outline="")
            if self._factor > 0.9:
                self.canvas.create_text(x, y - 12, text=self._fmt(self._datos[i][1]),
                                        fill=C_TEXTO, font=("Segoe UI", 9, "bold"))
        # Etiquetas del eje X (todas si caben, sino alternas)
        paso = 1 if n <= 8 else 2
        for i in range(0, n, paso):
            self.canvas.create_text(coords[i][0], mt + ph + 14,
                                    text=self._datos[i][0],
                                    fill=C_SUB, font=("Segoe UI", 9))


# ------------------------------------------------------ VENTANAS MODALES
class GraficoDona(ctk.CTkFrame):
    """Gráfico de dona sobre tk.Canvas: distribución de montos por estado.
    Datos reales de SQLite; sin dependencias externas."""

    def __init__(self, master, titulo, **kw):
        super().__init__(master, fg_color=C_PANEL, corner_radius=12,
                         border_width=1, border_color=C_BORDE, **kw)
        self._datos = []          # [(etiqueta, valor, color), ...]
        self._deb = None
        ctk.CTkLabel(self, text=titulo, font=FONT_MED,
                     text_color=C_TEXTO).pack(anchor="w", padx=14, pady=(12, 0))
        self.lbl_info = ctk.CTkLabel(self, text="", font=FONT_SMALL,
                                     text_color=C_SUB)
        self.lbl_info.pack(anchor="w", padx=14)
        self.canvas = tk.Canvas(self, bg=C_PANEL, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=6, pady=(4, 12))
        self.canvas.bind("<Configure>", self._redibujar)

    def set_datos(self, datos):
        self._datos = list(datos)
        self._redibujar()

    def _redibujar(self, evento=None):
        if self._deb:
            self.after_cancel(self._deb)
        self._deb = self.after(140, self._dibujar)

    def _dibujar(self):
        self._deb = None
        self.canvas.delete("all")
        ancho = self.canvas.winfo_width()
        alto = self.canvas.winfo_height()
        if ancho < 60 or alto < 60:
            return
        segmentos = [(e, v, c) for e, v, c in self._datos if v > 0]
        total = sum(v for _, v, _ in segmentos)
        if total <= 0:
            self.canvas.create_text(ancho // 2, alto // 2,
                                    text="Sin datos para el período",
                                    fill=C_SUB, font=FONT_SMALL)
            return
        lado = min(alto - 20, int(ancho * 0.42))
        cx = lado // 2 + 8
        cy = alto // 2
        r = lado // 2
        grosor = max(12, r // 3)
        acumulado = 0.0
        for etiqueta, valor, color in segmentos:
            grados = 360.0 * valor / total
            self.canvas.create_arc(cx - r, cy - r, cx + r, cy + r,
                                   start=90 - acumulado, extent=-grados,
                                   outline=color, width=grosor, style="arc")
            acumulado += grados
        # Agujero interior y cifra central
        ri = r - grosor
        self.canvas.create_oval(cx - ri, cy - ri, cx + ri, cy + ri,
                                fill=C_PANEL, outline="")
        self.canvas.create_text(cx, cy - 10, text=fmt_corto(total),
                                fill=C_TEXTO, font=("Segoe UI", 17, "bold"))
        self.canvas.create_text(cx, cy + 18, text="total del período",
                                fill=C_SUB, font=FONT_SMALL)
        # Leyenda a la derecha
        x0 = lado + 22
        y = cy - len(segmentos) * 13
        for etiqueta, valor, color in segmentos:
            pct = 100 * valor / total
            self.canvas.create_rectangle(x0, y - 6, x0 + 12, y + 6,
                                         fill=color, outline="")
            self.canvas.create_text(x0 + 18, y, anchor="w",
                                    text=f"{etiqueta}: {fmt_corto(valor)}"
                                         f" ({pct:.0f}%)",
                                    fill=C_TEXTO, font=FONT_SMALL)
            y += 28


class VentanaModal(ctk.CTkToplevel):
    """Ventana base para los formularios de alta y edición."""

    def __init__(self, master, titulo):
        super().__init__(master)
        self.title(titulo)
        self.configure(fg_color=C_FONDO)
        self.resizable(False, False)
        self.transient(master)
        self.attributes("-topmost", True)
        # Centrar sobre la ventana principal
        self.geometry(f"470x520+{master.winfo_rootx() + 60}+{master.winfo_rooty() + 40}")
        # El grab puede fallar si otro programa lo tiene: no es crítico,
        # la ventana ya es topmost y funcional sin él.
        try:
            self.grab_set()
        except tk.TclError:
            pass

        self.protocol("WM_DELETE_WINDOW", self._cancelar)

        ctk.CTkLabel(self, text=titulo, font=FONT_TITULO,
                     text_color=C_TEXTO).pack(pady=(20, 2))
        # Cuerpo desplazable: si el formulario es más alto que la ventana,
        # aparece una barra de scroll y los botones SIEMPRE son visibles.
        self.cuerpo = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                             corner_radius=0)
        self.cuerpo.pack(fill="both", expand=True, padx=8)
        self.resultado = None
        self._guardar = None

    def _aviso(self, msg):
        messagebox.showwarning("Datos inválidos", msg, parent=self)

    def _cancelar(self):
        self.resultado = None
        self.destroy()

    def destroy(self):
        # Liberar el grab antes de cerrar (puede haber fallado al tomarlo)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        super().destroy()


class FormularioCliente(VentanaModal):
    """Alta/edición de cliente con validación visual de campos."""

    def __init__(self, master, titulo, datos=None, guardar=None):
        super().__init__(master, titulo)
        self._guardar = guardar  # callable(datos)->bool o None (solo mostrar)
        self.campos = {}
        descripciones = {
            "nombre": "Nombre completo del cliente",
            "telefono": "Teléfono de contacto (opcional)",
            "direccion": "Dirección o zona de trabajo",
        }
        for clave, etiqueta, placeholder in [
            ("nombre", "Nombre completo", "Ej. Juan Pérez"),
            ("telefono", "Teléfono", "Ej. 809-123-4567"),
            ("direccion", "Dirección", "Ej. Calle 123, Santo Domingo"),
        ]:
            caja = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
            caja.pack(fill="x", pady=(8, 0))
            ctk.CTkLabel(caja, text=etiqueta, anchor="w",
                         text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
            ctk.CTkLabel(caja, text=descripciones[clave], anchor="w",
                         text_color=C_SUB, font=FONT_SMALL).pack(fill="x")
            entry = ctk.CTkEntry(caja, placeholder_text=placeholder,
                                 font=FONT, height=40)
            _estilo_entrada(entry)
            if datos:
                entry.insert(0, datos.get(clave, ""))
            entry.pack(fill="x")
            self.campos[clave] = entry

        botones = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        botones.pack(fill="x", pady=18)
        ctk.CTkButton(botones, text="Cancelar", fg_color=C_PANEL2,
                      border_width=1, border_color=C_BORDE,
                      hover_color="#2C3E5C", text_color=C_TEXTO,
                      command=self._cancelar).pack(side="right", padx=(8, 0))
        ctk.CTkButton(botones, text="💾 Guardar cliente", fg_color=C_ACENTO,
                      hover_color=C_ACENTO_H, command=self._guardar_accion).pack(side="left")

    def _guardar_accion(self):
        datos = {k: e.get() for k, e in self.campos.items()}
        try:
            datos["nombre"] = logic.validar_nombre(datos["nombre"])
            datos["telefono"] = logic.validar_telefono(datos["telefono"])
            datos["direccion"] = logic.validar_direccion(datos["direccion"])
        except logic.ValidationError as e:
            self._aviso(str(e))
            return
        self.resultado = datos
        if self._guardar:
            if self._guardar(datos):  # solo se cierra si se guardó
                self.destroy()
        else:
            self.destroy()


class FormularioPago(VentanaModal):
    """Alta/edición de pago con selector de cliente y validación."""

    def __init__(self, master, titulo, clientes, datos=None, guardar=None):
        super().__init__(master, titulo)
        self._guardar = guardar
        ctk.CTkLabel(self.cuerpo, text="Cliente", text_color=C_TEXTO,
                     font=FONT_MED).pack(fill="x", pady=(8, 0))
        nombres = [n for _, n in clientes]
        self.combo = ctk.CTkComboBox(self.cuerpo, values=nombres, font=FONT,
                                     height=40)
        _estilo_combo(self.combo)
        if datos:
            mapa = {i: n for i, n in clientes}
            self.combo.set(mapa.get(datos.get("cliente_id"),
                                    nombres[0] if nombres else ""))
        self.combo.pack(fill="x")
        self.clientes_ids = {n: i for i, n in clientes}

        descripciones = {
            "monto": f"Cantidad a registrar en {logic.codigo_moneda()}",
            "fecha": "Fecha en el formato de la región seleccionada",
            "concepto": "Motivo del pago (servicio, quincena, etc.)",
        }
        for clave, etiqueta, placeholder in [
            ("monto", "Monto", f"Ej. {logic.formatear_numero(1500.5)}"),
            ("fecha", "Fecha", f"Ej. {logic.formatear_fecha('2026-12-20')}"),
            ("concepto", "Concepto", "Ej. Pago mensual de servicio"),
        ]:
            caja = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
            caja.pack(fill="x", pady=(8, 0))
            ctk.CTkLabel(caja, text=etiqueta, anchor="w",
                         text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
            ctk.CTkLabel(caja, text=descripciones[clave], anchor="w",
                         text_color=C_SUB, font=FONT_SMALL).pack(fill="x")
            entry = ctk.CTkEntry(caja, placeholder_text=placeholder,
                                 font=FONT, height=40)
            _estilo_entrada(entry)
            if datos:
                valor = datos.get(clave, "")
                if clave == "fecha" and valor:
                    valor = logic.formatear_fecha(valor)
                entry.insert(0, valor)
            elif clave == "fecha":
                entry.insert(0, logic.formatear_fecha(logic.fecha_hoy()))
            entry.pack(fill="x")
            setattr(self, f"entry_{clave}", entry)

        botones = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        botones.pack(fill="x", pady=18)
        ctk.CTkButton(botones, text="Cancelar", fg_color=C_PANEL2,
                      border_width=1, border_color=C_BORDE,
                      hover_color="#2C3E5C", text_color=C_TEXTO,
                      command=self._cancelar).pack(side="right", padx=(8, 0))
        ctk.CTkButton(botones, text="💾 Guardar pago", fg_color=C_ACENTO,
                      hover_color=C_ACENTO_H, command=self._guardar_accion).pack(side="left")

    def _guardar_accion(self):
        datos = {
            "cliente_id": self.clientes_ids.get(self.combo.get()),
            "monto": getattr(self, "entry_monto").get(),
            "fecha": getattr(self, "entry_fecha").get(),
            "concepto": getattr(self, "entry_concepto").get(),
        }
        if datos["cliente_id"] is None:
            self._aviso("Selecciona un cliente en la lista.")
            return
        try:
            datos["monto"] = logic.validar_monto(datos["monto"])
            datos["fecha"] = logic.validar_fecha(datos["fecha"])
            datos["concepto"] = logic.validar_concepto(datos["concepto"])
        except logic.ValidationError as e:
            self._aviso(str(e))
            return
        self.resultado = datos
        if self._guardar:
            if self._guardar(datos):  # solo se cierra si se guardó
                self.destroy()
        else:
            self.destroy()


# ------------------------------------------------------------ DASHBOARD
class PaginaInicio(ctk.CTkFrame):
    """Panel principal: KPIs, gráficos y actividad reciente, todo con
    datos reales de SQLite para el período seleccionado."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._datos = None  # caché de datos del último refresco

        # ------- Cabecera: título, descripción y controles
        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Dashboard", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Resumen operativo de clientes y pagos",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        self.lbl_periodo = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                        text_color=C_SUB)
        self.lbl_periodo.pack()
        fila_controles = ctk.CTkFrame(controles, fg_color="transparent")
        fila_controles.pack()

        self.combo_meses = ctk.CTkComboBox(fila_controles,
                                           values=["3 meses", "6 meses", "12 meses"],
                                           font=FONT, width=110, height=36)
        _estilo_combo(self.combo_meses)
        self.combo_meses.set("6 meses")
        self.combo_meses.configure(command=self._al_cambiar_periodo)
        self.combo_meses.pack(side="left", padx=(0, 8))

        self.btn_actualizar = BotonAccion(fila_controles, "Actualizar",
                                          icono="🔄", fg_color=C_PANEL2,
                                          altura=36, comando=self.actualizar)
        self.btn_actualizar.pack(side="left", padx=(0, 8))

        self.btn_reporte = BotonAccion(fila_controles, "Generar reporte",
                                       icono="📄", fg_color=C_ACENTO,
                                       hover_color=C_ACENTO_H,
                                       texto_color="#FFFFFF", altura=36,
                                       comando=self.app.generar_reporte_dashboard)
        self.btn_reporte.pack(side="left")

        # ------- Tarjetas KPI
        caja_kpis = ctk.CTkFrame(self, fg_color="transparent")
        caja_kpis.pack(fill="x", padx=16)
        self.kpis = {}
        for clave, titulo in [("total_clientes", "Total de clientes"),
                              ("clientes_activos", "Clientes activos"),
                              ("ingresos_mes", "Ingresos del mes"),
                              ("pagos_pendientes", "Pagos pendientes"),
                              ("por_cobrar", "Por cobrar"),
                              ("ventas_mes", "Ventas del mes"),
                              ("ingresos_ventas", "Ingresos de ventas")]:
            self.kpis[clave] = self._tarjeta_kpi(caja_kpis, clave, titulo)

        # ------- Gráficos
        fila_graficos = ctk.CTkFrame(self, fg_color="transparent")
        fila_graficos.pack(fill="both", expand=True, padx=16, pady=12)
        self.gra_ingresos = GraficoBarras(fila_graficos,
                                          "Ingresos por mes",
                                          fmt=fmt_dinero)
        self.gra_ingresos.pack(side="left", expand=True, fill="both", padx=(0, 8))
        self.gra_evolucion = GraficoLinea(fila_graficos,
                                          "Evolución de pagos",
                                          fmt=fmt_corto)
        self.gra_evolucion.pack(side="left", expand=True, fill="both", padx=(8, 0))

        fila_comparacion = ctk.CTkFrame(self, fg_color="transparent")
        fila_comparacion.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self.gra_comparacion = GraficoBarras(fila_comparacion,
                                             "Recibidos vs pendientes",
                                             fmt=fmt_dinero)
        self.gra_comparacion.pack(side="left", expand=True, fill="both",
                                  padx=(0, 8))
        self.gra_estado = GraficoDona(fila_comparacion, "Estado de los pagos",
                                      width=320)
        self.gra_estado.pack(side="left", expand=False, fill="both",
                             padx=(8, 0))

        # ------- Actividad reciente
        actividad = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                 border_width=1, border_color=C_BORDE)
        actividad.pack(fill="x", padx=16, pady=(0, 14))
        ctk.CTkLabel(actividad, text="Actividad reciente", font=FONT_SUB,
                     text_color=C_TEXTO).pack(anchor="w", padx=16, pady=(12, 0))
        self.lista_actividad = ctk.CTkLabel(actividad, text="", font=FONT_SMALL,
                                            text_color=C_SUB, justify="left",
                                            anchor="w", wraplength=980)
        self.lista_actividad.pack(fill="x", padx=16, pady=(0, 12))

    def _tarjeta_kpi(self, padre, clave, titulo):
        """Tarjeta estadística: icono, cifra destacada y descripción."""
        caja = ctk.CTkFrame(padre, fg_color=C_PANEL, corner_radius=12,
                            border_width=1, border_color=C_BORDE)
        caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
        superior = ctk.CTkFrame(caja, fg_color="transparent")
        superior.pack(fill="x", padx=14, pady=(12, 0))
        ctk.CTkLabel(superior, text=ICONOS_TARJETAS.get(clave, "📊"),
                     font=FONT_ICONO, text_color=C_SUB).pack(side="left")
        ctk.CTkLabel(superior, text=titulo, font=FONT_SMALL,
                     text_color=C_SUB).pack(side="left", padx=(8, 0))
        valor = ctk.CTkLabel(caja, text="—", font=FONT_CIFRA,
                             text_color=C_TEXTO, anchor="w")
        valor.pack(fill="x", padx=14, pady=(2, 0))
        descripcion = ctk.CTkLabel(caja, text="", font=FONT_SMALL,
                                   text_color=C_SUB, anchor="w")
        descripcion.pack(fill="x", padx=14, pady=(0, 12))
        return valor, descripcion

    def _al_cambiar_periodo(self, valor):
        self.actualizar()

    def actualizar(self):
        """Relee todos los datos de SQLite y redibuja el dashboard."""
        meses = int(self.combo_meses.get().split()[0])
        desde, hasta = logic.rango_defecto(meses)
        self.lbl_periodo.configure(
            text=f"Período: {desde} → {hasta}")

        resumen = logic.resumen_actual()
        totales = logic.totales_periodo(desde, hasta)
        self._datos = {
            "resumen": resumen,
            "totales": totales,
            "periodo": (desde, hasta),
        }

        v_cifra, v_desc = self.kpis["total_clientes"]
        v_cifra.configure(text=logic.formatear_numero(resumen["total_clientes"], 0))
        v_desc.configure(
            text="Registrados en el sistema" if resumen["total_clientes"]
            else "Registra tu primer cliente")

        v_cifra, v_desc = self.kpis["clientes_activos"]
        v_cifra.configure(text=logic.formatear_numero(resumen["clientes_activos"], 0))
        v_desc.configure(
            text="Con pagos registrados" if resumen["clientes_activos"]
            else "Sin pagos registrados aún")

        v_cifra, v_desc = self.kpis["ingresos_mes"]
        v_cifra.configure(text=fmt_dinero(resumen["ingresos_mes"]))
        v_desc.configure(text=f"{resumen['pagos_mes']} pago(s) este mes")

        v_cifra, v_desc = self.kpis["pagos_pendientes"]
        v_cifra.configure(text=logic.formatear_numero(resumen["pendientes"], 0))
        partes = []
        if resumen["pendientes"]:
            partes.append(f"{fmt_dinero(resumen['pendientes_monto'])} por cobrar")
        if resumen["vencidos"]:
            partes.append(f"{resumen['vencidos']} vencido(s)")
        v_desc.configure(text=" · ".join(partes) if partes
                         else "Todo al día, sin pendientes")

        # ------- Cuentas por cobrar (resumen de antigüedad de Cobranza)
        cxc = logic.antiguedad_cxc()
        v_cifra, v_desc = self.kpis["por_cobrar"]
        v_cifra.configure(text=fmt_dinero(cxc["total_por_cobrar"]))
        if cxc["pagos_pendientes"]:
            v_desc.configure(
                text=f"{cxc['pagos_pendientes']} pago(s) · "
                     f"{fmt_dinero(cxc['monto_vencido'])} vencido")
        else:
            v_desc.configure(text="Sin cuentas por cobrar")

        # ------- KPIs de ventas reales del POS
        hoy = logic.fecha_hoy()
        ventas_mes = database.resumen_ventas(f"{hoy[:7]}-01", hoy)
        v_cifra, v_desc = self.kpis["ventas_mes"]
        v_cifra.configure(text=logic.formatear_numero(ventas_mes["n_ventas"], 0))
        v_desc.configure(
            text="Facturas activas emitidas este mes"
            if ventas_mes["n_ventas"] else "Sin ventas este mes")

        v_cifra, v_desc = self.kpis["ingresos_ventas"]
        v_cifra.configure(text=fmt_dinero(ventas_mes["ingresos"]))
        v_desc.configure(text="Ingresos reales del POS este mes")

        # ------- Gráficos sobre datos reales del período
        filas_mes = logic.datos_periodo(desde, hasta)
        mapa = {f["mes"]: f for f in filas_mes}
        meses_lista = meses_entre(desde, hasta, 12)
        self.gra_ingresos.set_datos(
            [(etiqueta_mes(m), mapa.get(m, {}).get("ingresos", 0))
             for m in meses_lista])
        self.gra_ingresos.lbl_info.configure(
            text=f"Total del período: {fmt_dinero(totales['total_pagados'])}")

        self.gra_evolucion.set_datos(
            [(etiqueta_mes(m), mapa.get(m, {}).get("cantidad", 0))
             for m in meses_lista])
        self.gra_evolucion.lbl_info.configure(
            text=f"{totales['n_pagados']} pagado(s) · "
                 f"{totales['n_pendientes']} pendiente(s)")

        self.gra_comparacion.set_datos([
            ("Pagados", totales["total_pagados"]),
            ("Pendientes", totales["total_pendientes"]),
        ])
        self.gra_comparacion.lbl_info.configure(
            text=f"Recibido: {fmt_dinero(totales['total_pagados'])} · "
                 f"Pendiente: {fmt_dinero(totales['total_pendientes'])}")

        # Dona: distribución por estado real (pagado / pendiente / vencido)
        pagados = totales["total_pagados"]
        # El pendiente total incluye vencidos; se reparte con datos reales:
        n_vencidos_monto = sum(
            p["monto"] for p in database.listar_pagos(estado="vencido"))
        n_pendiente_monto = totales["total_pendientes"] - n_vencidos_monto
        self.gra_estado.set_datos([
            ("Pagado", pagados, C_VERDE),
            ("Pendiente", n_pendiente_monto, C_AMARILLO),
            ("Vencido", n_vencidos_monto, C_ROJO),
        ])
        self.gra_estado.lbl_info.configure(
            text=f"Recibido: {fmt_dinero(pagados)} · "
                 f"Pendiente: {fmt_dinero(totales['total_pendientes'])}")

        # ------- Actividad reciente (últimos pagos reales)
        pagos = database.listar_pagos()
        if not pagos:
            self.lista_actividad.configure(
                text="Aún no hay pagos registrados. Crea un cliente y registra su primer pago "
                     "desde las secciones 'Clientes' y 'Pagos'.")
        else:
            lineas = []
            for pag in pagos[-5:]:
                estado = logic.estado_real(pag)
                texto_estado = ESTADOS_TEXTO.get(estado, estado.capitalize())
                lineas.append(f"{logic.formatear_fecha(pag['fecha'])}  ·  "
                              f"{pag['nombre']}  ·  "
                              f"{fmt_dinero(pag['monto'])}  ·  {texto_estado}")
            self.lista_actividad.configure(
                text="\n".join(reversed(lineas)))


# --------------------------------------------------------------- CLIENTES
class PaginaClientes(ctk.CTkFrame):
    """Gestión de clientes: búsqueda, alta, edición y eliminación."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Clientes", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Registro y datos de contacto de tus clientes",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.busqueda = ctk.CTkEntry(fila, font=FONT, width=300, height=36,
                                     placeholder_text="🔍  Buscar por nombre o teléfono...")
        _estilo_entrada(self.busqueda)
        self.busqueda.pack(side="left", padx=(0, 8))
        self.busqueda.bind("<KeyRelease>", lambda e: self.refrescar())
        self.btn_nuevo = BotonAccion(fila, "Nuevo cliente", icono="＋",
                                     fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                     texto_color="#FFFFFF", altura=36,
                                     comando=self.nuevo)
        self.btn_nuevo.pack(side="left")
        self.btn_exportar = BotonAccion(fila, "Exportar", icono="⬇",
                                        fg_color=C_PANEL2, altura=36,
                                        comando=self.exportar)
        self.btn_exportar.pack(side="left", padx=(8, 0))
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        self.tabla = TablaProfesional(self,
                                      columnas=["Nombre", "Teléfono", "Dirección", "Registro"],
                                      anchos=[2.4, 1.4, 2.8, 1.2], acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 6))
        self.tabla.conectar_acciones(self.editar_id, self.eliminar_id)
        self.refrescar()

    def refrescar(self):
        filas = [(r["id"], [r["nombre"], r["telefono"] or "—",
                            r["direccion"] or "—",
                            logic.formatear_fecha(r["fecha_registro"])])
                 for r in logic.buscar_clientes(self.busqueda.get())]
        self.tabla.cargar(filas)
        self.lbl_contador.configure(text=f"{len(filas)} cliente(s)")
        self.app.actualizar_todo()

    def nuevo(self):
        def guardar(datos):
            try:
                logic.registrar_cliente(datos["nombre"], datos["telefono"],
                                        datos["direccion"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al registrar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito", f"Cliente '{datos['nombre']}' registrado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioCliente(self.winfo_toplevel(), "Nuevo cliente", guardar=guardar)

    def exportar(self):
        """Exporta la lista de clientes visible (con filtro) a CSV."""
        query = self.busqueda.get().strip()
        if not database.listar_clientes():
            messagebox.showinfo("Atención",
                                "No hay clientes registrados para exportar.",
                                parent=self.winfo_toplevel())
            return
        try:
            ruta = logic.exportar_clientes_csv(query)
        except OSError as e:
            messagebox.showerror("Error al exportar", str(e),
                                 parent=self.winfo_toplevel())
            return
        total = len(self.tabla._filas)
        messagebox.showinfo(
            "Exportación lista",
            f"Se exportaron {total} cliente(s).\n\nArchivo:\n{ruta}",
            parent=self.winfo_toplevel(),
        )

    def editar_id(self, id_cliente):
        cliente = database.obtener_cliente(id_cliente)
        if cliente is None:
            return

        def guardar(datos):
            try:
                logic.actualizar_cliente(id_cliente, datos["nombre"],
                                         datos["telefono"], datos["direccion"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al actualizar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito", "Cliente actualizado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioCliente(self.winfo_toplevel(), f"Editar · {cliente['nombre']}",
                          datos=dict(cliente), guardar=guardar)

    def eliminar_id(self, id_cliente):
        cliente = database.obtener_cliente(id_cliente)
        if cliente is None:
            return
        if not messagebox.askyesno(
                "Eliminar cliente",
                f"¿Eliminar a '{cliente['nombre']}'?\n\nSe eliminarán también todos sus pagos.",
                parent=self.winfo_toplevel()):
            return
        try:
            logic.eliminar_cliente(id_cliente)
        except database.DatabaseError as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo("Éxito", "Cliente eliminado.",
                            parent=self.winfo_toplevel())


# ------------------------------------------------------------------ PAGOS
class PaginaPagos(ctk.CTkFrame):
    """Registro de pagos con filtros, estados de color y acciones por fila."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Pagos", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Registra y supervisa los pagos de tus clientes",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()

        self.combo_cliente = ctk.CTkComboBox(fila, values=["Todos"], font=FONT,
                                             width=200, height=36)
        _estilo_combo(self.combo_cliente)
        self.combo_cliente.set("Todos")
        self.combo_cliente.configure(command=lambda v: self.refrescar())
        self.combo_cliente.pack(side="left", padx=(0, 8))

        self.combo_estado = ctk.CTkComboBox(fila, font=FONT, width=130, height=36,
                                            values=list(ESTADOS_FILTRO))
        _estilo_combo(self.combo_estado)
        self.combo_estado.set("Todos")
        self.combo_estado.configure(command=lambda v: self.refrescar())
        self.combo_estado.pack(side="left", padx=(0, 8))

        self.btn_nuevo = BotonAccion(fila, "Nuevo pago", icono="＋",
                                     fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                     texto_color="#FFFFFF", altura=36,
                                     comando=self.nuevo)
        self.btn_nuevo.pack(side="left")
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        self.tabla = TablaProfesional(self,
                                      columnas=["Cliente", "Fecha", "Monto",
                                                "Concepto", "Estado"],
                                      anchos=[2.2, 1.1, 1.2, 2.4, 1.0],
                                      badge_col=4, acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 6))
        self.tabla.conectar_acciones(self.editar_id, self.eliminar_id, self.marcar_pagado)
        self.refrescar()

    def _clientes(self):
        return [(r["id"], r["nombre"]) for r in database.listar_clientes()]

    def refrescar(self):
        # Actualiza la lista de clientes del filtro sin perder selección
        actual = self.combo_cliente.get()
        valores = ["Todos"] + [n for _, n in self._clientes()]
        if actual not in valores:
            actual = "Todos"
        self.combo_cliente.configure(values=valores)
        self.combo_cliente.set(actual)
        id_cliente = None
        for id_c, nombre in self._clientes():
            if nombre == actual:
                id_cliente = id_c
        estado = ESTADOS_FILTRO.get(self.combo_estado.get())
        filas = []
        for r in logic.historial_pagos(id_cliente, estado):
            estado_visible = ESTADOS_TEXTO.get(logic.estado_real(r),
                                               logic.estado_real(r).capitalize())
            filas.append((r["id"], [r["nombre"],
                                    logic.formatear_fecha(r["fecha"]),
                                    fmt_dinero(r["monto"]), r["concepto"],
                                    estado_visible]))
        self.tabla.cargar(filas)
        self.lbl_contador.configure(text=f"{len(filas)} pago(s)")
        self.app.actualizar_todo()

    def _clientes_para_formulario(self):
        clientes = self._clientes()
        if not clientes:
            messagebox.showinfo(
                "Atención",
                "Registra primero un cliente en la sección 'Clientes'.",
                parent=self.winfo_toplevel())
            return None
        return clientes

    def nuevo(self):
        clientes = self._clientes_para_formulario()
        if clientes is None:
            return

        def guardar(datos):
            try:
                logic.registrar_pago(datos["cliente_id"], datos["monto"],
                                     datos["fecha"], datos["concepto"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al registrar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito", "Pago registrado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioPago(self.winfo_toplevel(), "Nuevo pago", clientes,
                       guardar=guardar)

    def editar_id(self, id_pago):
        pago = database.obtener_pago(id_pago)
        if pago is None:
            return
        clientes = self._clientes_para_formulario()
        if clientes is None:
            return
        estado_actual = pago["estado"]  # se conserva al editar

        def guardar(datos):
            try:
                logic.actualizar_pago(id_pago, datos["monto"], datos["fecha"],
                                      datos["concepto"], estado=estado_actual)
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al actualizar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito", "Pago actualizado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioPago(self.winfo_toplevel(), f"Editar pago · {pago['nombre']}",
                       clientes, datos=dict(pago), guardar=guardar)

    def eliminar_id(self, id_pago):
        if not messagebox.askyesno("Eliminar pago",
                                   "¿Eliminar el pago seleccionado?",
                                   parent=self.winfo_toplevel()):
            return
        try:
            logic.eliminar_pago(id_pago)
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo("Éxito", "Pago eliminado.",
                            parent=self.winfo_toplevel())

    def marcar_pagado(self, id_pago):
        """Acción rápida: confirma un pago pendiente o vencido."""
        pago = database.obtener_pago(id_pago)
        if pago is None:
            return
        estado = logic.estado_real(pago)
        if estado == "pagado":
            messagebox.showinfo("Sin cambios",
                                "Este pago ya está marcado como realizado.",
                                parent=self.winfo_toplevel())
            return
        if not messagebox.askyesno(
                "Confirmar pago",
                f"¿Marcar como PAGADO el pago de {pago['nombre']} por {fmt_dinero(pago['monto'])}?",
                parent=self.winfo_toplevel()):
            return
        try:
            logic.actualizar_pago(id_pago, pago["monto"], pago["fecha"],
                                  pago["concepto"], estado="pagado")
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo("Éxito", "Pago confirmado como realizado.",
                            parent=self.winfo_toplevel())


# ------------------------------------------------------ HISTORIAL DE PAGOS
class PaginaHistorial(ctk.CTkFrame):
    """Historial completo de pagos con badges de estado y exportación."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Historial de pagos", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Todos los movimientos registrados en el sistema",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.combo_estado = ctk.CTkComboBox(fila, font=FONT, width=130, height=36,
                                            values=list(ESTADOS_FILTRO))
        _estilo_combo(self.combo_estado)
        self.combo_estado.set("Todos")
        self.combo_estado.configure(command=lambda v: self.refrescar())
        self.combo_estado.pack(side="left", padx=(0, 8))
        self.btn_csv = BotonAccion(fila, "Exportar CSV", icono="📁",
                                   fg_color=C_PANEL2, altura=36,
                                   comando=self.exportar_csv)
        self.btn_csv.pack(side="left")
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        # Resumen del período actual (datos reales)
        self.lbl_resumen = ctk.CTkLabel(self, text="", font=FONT_SMALL,
                                        text_color=C_SUB, anchor="w")
        self.lbl_resumen.pack(fill="x", padx=18)

        self.tabla = TablaProfesional(self,
                                      columnas=["Cliente", "Fecha", "Monto",
                                                "Concepto", "Estado"],
                                      anchos=[2.2, 1.1, 1.2, 2.4, 1.0],
                                      badge_col=4, acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 14))
        # Acciones por fila: se reutilizan los manejadores de la página
        # 'Pagos' (misma estructura de datos y mismos formularios modales).
        self.tabla.conectar_acciones(self._editar, self._eliminar, self._marcar)
        self.refrescar()

    def _editar(self, id_pago):
        self.app.paginas["pagos"].editar_id(id_pago)

    def _eliminar(self, id_pago):
        self.app.paginas["pagos"].eliminar_id(id_pago)

    def _marcar(self, id_pago):
        self.app.paginas["pagos"].marcar_pagado(id_pago)

    def refrescar(self):
        estado = ESTADOS_FILTRO.get(self.combo_estado.get())
        pagos = logic.historial_pagos(estado=estado)
        filas = []
        for r in pagos:
            estado_visible = ESTADOS_TEXTO.get(logic.estado_real(r),
                                               logic.estado_real(r).capitalize())
            filas.append((r["id"], [r["nombre"],
                                    logic.formatear_fecha(r["fecha"]),
                                    fmt_dinero(r["monto"]), r["concepto"],
                                    estado_visible]))
        self.tabla.cargar(filas)
        self.lbl_contador.configure(text=f"{len(filas)} registro(s)")
        # Totales reales de la lista filtrada
        total = sum(p["monto"] for p in pagos)
        recibidos = sum(p["monto"] for p in pagos if logic.estado_real(p) == "pagado")
        pendientes = total - recibidos
        self.lbl_resumen.configure(
            text=f"Total visible: {fmt_dinero(total)}  ·  "
                 f"Recibido: {fmt_dinero(recibidos)}  ·  "
                 f"Pendiente/vencido: {fmt_dinero(pendientes)}")
        self.app.actualizar_todo()

    def exportar_csv(self):
        try:
            ruta = logic.exportar_historial_csv()
        except OSError as e:
            messagebox.showerror("Error de exportación", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Éxito", f"Historial exportado a:\n{ruta}",
                            parent=self.winfo_toplevel())


# --------------------------------------------------------------- REPORTES
class PaginaReportes(ctk.CTkFrame):
    """Informes por período con totales reales y top de clientes."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._informe = None

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Reportes", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Análisis del período seleccionado, calculado desde SQLite",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.combo_periodo = ctk.CTkComboBox(fila, font=FONT, width=120, height=36,
                                             values=["3 meses", "6 meses", "12 meses"])
        _estilo_combo(self.combo_periodo)
        self.combo_periodo.set("6 meses")
        self.combo_periodo.configure(command=lambda v: self.refrescar())
        self.combo_periodo.pack(side="left", padx=(0, 8))
        self.btn_generar = BotonAccion(fila, "Generar informe", icono="📈",
                                       fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                       texto_color="#FFFFFF", altura=36,
                                       comando=self.generar)
        self.btn_generar.pack(side="left", padx=(0, 8))
        self.btn_csv = BotonAccion(fila, "CSV", icono="📁", fg_color=C_PANEL2,
                                   altura=36, comando=self.exportar_csv)
        self.btn_csv.pack(side="left", padx=(0, 8))
        self.btn_txt = BotonAccion(fila, "TXT", icono="📄", fg_color=C_PANEL2,
                                   altura=36, comando=self.exportar_txt)
        self.btn_txt.pack(side="left")

        # KPIs del período
        caja = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                            border_width=1, border_color=C_BORDE)
        caja.pack(fill="x", padx=16)
        interior_caja = ctk.CTkFrame(caja, fg_color="transparent")
        interior_caja.pack(fill="x", padx=10, pady=8)
        self.kpis = {}
        for clave, titulo in [("pagados", "Pagos realizados"),
                              ("total_pagados", "Total recibido"),
                              ("pendientes", "Pagos pendientes"),
                              ("vencidos", "Pagos vencidos"),
                              ("ventas", "Ventas (POS)"),
                              ("ingresos_ventas", "Ingresos de ventas")]:
            self.kpis[clave] = self._kpi(interior_caja, clave, titulo)

        self.lbl_top = ctk.CTkLabel(self, text="Clientes con mayores ingresos del período",
                                    font=FONT_SMALL, text_color=C_SUB)
        self.lbl_top.pack(anchor="w", padx=18, pady=(8, 0))
        self.tabla = TablaProfesional(self,
                                      columnas=["Cliente", "Pagos", "Total"],
                                      anchos=[2.4, 0.8, 1.2])
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 14))
        self.refrescar()

    def _kpi(self, padre, clave, titulo):
        caja = ctk.CTkFrame(padre, fg_color=C_PANEL2, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
        ctk.CTkLabel(caja, text=titulo, font=FONT_SMALL,
                     text_color=C_SUB).pack(padx=14, pady=(10, 0), anchor="w")
        valor = ctk.CTkLabel(caja, text="—", font=FONT_CIFRA,
                             text_color=C_TEXTO, anchor="w")
        valor.pack(padx=14, pady=(2, 10), anchor="w")
        return valor

    def _rango(self):
        return logic.rango_defecto(int(self.combo_periodo.get().split()[0]))

    def refrescar(self):
        desde, hasta = self._rango()
        totales = logic.totales_periodo(desde, hasta)
        self.kpis["pagados"].configure(
            text=logic.formatear_numero(totales["n_pagados"], 0))
        self.kpis["total_pagados"].configure(text=fmt_dinero(totales["total_pagados"]))
        self.kpis["pendientes"].configure(
            text=logic.formatear_numero(totales["n_pendientes"], 0))
        self.kpis["vencidos"].configure(
            text=logic.formatear_numero(totales["n_vencidos"], 0))
        ventas = database.resumen_ventas(desde, hasta)
        self.kpis["ventas"].configure(
            text=logic.formatear_numero(ventas["n_ventas"], 0))
        self.kpis["ingresos_ventas"].configure(text=fmt_dinero(ventas["ingresos"]))
        top = logic.top_clientes(desde, hasta)
        filas = [(r["id"], [r["nombre"], str(r["pagos"]),
                            fmt_dinero(r["total"])])
                 for r in top]
        self.tabla.cargar(filas)
        self.app.actualizar_todo()

    def generar(self):
        try:
            desde, hasta = self._rango()
            self._informe = logic.generar_informe(desde, hasta)
        except (OSError, database.DatabaseError, logic.ValidationError) as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        p = self._informe["periodo"]
        messagebox.showinfo(
            "Informe generado",
            f"Período: {self._informe['desde']} → {self._informe['hasta']}\n\n"
            f"Clientes registrados: {self._informe['resumen']['total_clientes']}\n"
            f"Pagos del período: {p['n_pagados'] + p['n_pendientes'] + p['n_vencidos']}\n"
            f"Total recibido: {fmt_dinero(p['total_pagados'])}\n"
            f"Pendiente por cobrar: {fmt_dinero(p['total_pendientes'])}",
            parent=self.winfo_toplevel())

    def exportar_csv(self):
        if self._informe is None:
            messagebox.showinfo("Atención",
                                "Genera primero el informe con el botón azul.",
                                parent=self.winfo_toplevel())
            return
        try:
            ruta = logic.exportar_informe_csv(self._informe)
        except OSError as e:
            messagebox.showerror("Error de exportación", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Éxito", f"Informe exportado a:\n{ruta}",
                            parent=self.winfo_toplevel())

    def exportar_txt(self):
        if self._informe is None:
            messagebox.showinfo("Atención",
                                "Genera primero el informe con el botón azul.",
                                parent=self.winfo_toplevel())
            return
        try:
            ruta = logic.exportar_informe_txt(self._informe)
        except OSError as e:
            messagebox.showerror("Error de exportación", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Éxito", f"Informe exportado a:\n{ruta}",
                            parent=self.winfo_toplevel())


# ----------------------------------------------------------- CONFIGURACIÓN
class PaginaConfiguracion(ctk.CTkFrame):
    """Identidad del sistema, copias de seguridad e información técnica."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        # ------- Identidad (empresa y usuario de la barra lateral)
        caja_id = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                               border_width=1, border_color=C_BORDE)
        caja_id.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(caja_id, fg_color="transparent")
        interior.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(interior, text="Identidad del sistema", font=FONT_SUB,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Datos que aparecen en la barra lateral",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")
        fila = ctk.CTkFrame(interior, fg_color="transparent")
        fila.pack(fill="x", pady=(10, 0))
        col1 = ctk.CTkFrame(fila, fg_color="transparent")
        col1.pack(side="left", expand=True, fill="x")
        ctk.CTkLabel(col1, text="Nombre de la empresa", text_color=C_TEXTO,
                     font=FONT_MED).pack(anchor="w")
        self.entry_empresa = ctk.CTkEntry(col1, font=FONT, height=40)
        _estilo_entrada(self.entry_empresa)
        self.entry_empresa.pack(fill="x")
        col2 = ctk.CTkFrame(fila, fg_color="transparent")
        col2.pack(side="left", expand=True, fill="x", padx=(12, 0))
        ctk.CTkLabel(col2, text="Usuario del sistema", text_color=C_TEXTO,
                     font=FONT_MED).pack(anchor="w")
        self.entry_usuario = ctk.CTkEntry(col2, font=FONT, height=40)
        _estilo_entrada(self.entry_usuario)
        self.entry_usuario.pack(fill="x")
        col3 = ctk.CTkFrame(fila, fg_color="transparent")
        col3.pack(side="left", expand=True, fill="x", padx=(12, 0))
        ctk.CTkLabel(col3, text="Porcentaje de impuesto (%)", text_color=C_TEXTO,
                     font=FONT_MED).pack(anchor="w")
        self.entry_impuesto = ctk.CTkEntry(col3, font=FONT, height=40)
        _estilo_entrada(self.entry_impuesto)
        self.entry_impuesto.pack(fill="x")
        fila_region = ctk.CTkFrame(interior, fg_color="transparent")
        fila_region.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(fila_region, text="País, moneda y formato",
                     text_color=C_TEXTO, font=FONT_MED).pack(anchor="w")
        fila_selector = ctk.CTkFrame(fila_region, fg_color="transparent")
        fila_selector.pack(fill="x")
        self.combo_region = ctk.CTkComboBox(
            fila_selector, values=logic.opciones_regionales(),
            font=FONT, height=40, width=360)
        _estilo_combo(self.combo_region)
        self.combo_region.pack(side="left", fill="x", expand=True,
                               padx=(0, 8))
        self.btn_aplicar_region = BotonAccion(
            fila_selector, "Aplicar", icono="✔", fg_color=C_ACENTO,
            hover_color=C_ACENTO_H, texto_color="#FFFFFF", altura=40,
            comando=self.aplicar_region)
        self.btn_aplicar_region.pack(side="right")
        ctk.CTkLabel(
            fila_region,
            text=("Cambiar de moneda no convierte importes guardados; "
                  "solo cambia cómo se muestran, incluso en el historial."),
            text_color=C_AMARILLO, font=FONT_SMALL).pack(anchor="w", pady=(4, 0))
        ctk.CTkLabel(interior, text="Se aplica sobre el neto de cada venta del Punto de Venta (0 = sin impuesto)",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w",
                     pady=(6, 0))
        guardar_boton = ctk.CTkFrame(interior, fg_color="transparent")
        guardar_boton.pack(anchor="e", pady=(10, 0))
        self.btn_guardar = BotonAccion(guardar_boton, "Guardar cambios",
                                       icono="💾", fg_color=C_ACENTO,
                                       hover_color=C_ACENTO_H,
                                       texto_color="#FFFFFF",
                                       comando=self.guardar_identidad)
        self._cargar_valores()

        # ------- Mantenimiento (respaldo y exportaciones)
        caja_mt = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                               border_width=1, border_color=C_BORDE)
        caja_mt.pack(fill="x", padx=16, pady=(0, 10))
        interior2 = ctk.CTkFrame(caja_mt, fg_color="transparent")
        interior2.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(interior2, text="Mantenimiento de datos", font=FONT_SUB,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior2, text="Copia de seguridad de la base y exportaciones",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")
        fila2 = ctk.CTkFrame(interior2, fg_color="transparent")
        fila2.pack(fill="x", pady=(10, 0))
        self.btn_respaldo = BotonAccion(fila2, "Respaldar base de datos",
                                        icono="🗄", fg_color=C_PANEL2,
                                        comando=self.respaldo)
        self.btn_respaldo.pack(side="left", padx=(0, 8))
        self.btn_hist_csv = BotonAccion(fila2, "Exportar historial",
                                        icono="📁", fg_color=C_PANEL2,
                                        comando=self.exportar_historial)
        self.btn_hist_csv.pack(side="left", padx=(0, 8))
        self.lbl_respaldo = ctk.CTkLabel(interior2, text="", font=FONT_SMALL,
                                         text_color=C_SUB, anchor="w",
                                         justify="left")
        self.lbl_respaldo.pack(fill="x")

        # ------- Información del sistema
        caja_info = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                 border_width=1, border_color=C_BORDE)
        caja_info.pack(fill="x", padx=16, pady=(0, 14))
        interior3 = ctk.CTkFrame(caja_info, fg_color="transparent")
        interior3.pack(fill="x", padx=18, pady=14)
        ctk.CTkLabel(interior3, text="Información del sistema", font=FONT_SUB,
                     text_color=C_TEXTO).pack(anchor="w")
        resumen = database.resumen_actual()
        textos = [
            f"Base de datos:  {database.DB_PATH}",
            f"Clientes registrados:  {resumen['total_clientes']}",
            f"Pagos registrados:  {resumen['total_pagos']}",
        ]
        ctk.CTkLabel(interior3, text="\n".join(textos), font=FONT_SMALL,
                     text_color=C_SUB, justify="left", anchor="w").pack(fill="x")

    def _cargar_valores(self):
        identidad = logic.obtener_identidad()
        self.entry_empresa.delete(0, "end")
        self.entry_usuario.delete(0, "end")
        self.entry_empresa.insert(0, identidad["empresa"])
        self.entry_usuario.insert(0, identidad["usuario"])
        self.entry_impuesto.delete(0, "end")
        self.entry_impuesto.insert(0, database.config_obtener("impuesto_pct", "0"))
        region = logic.obtener_region()
        self.combo_region.set(f"{region['pais']} ({region['moneda']})")

    def _confirmar_region(self, region_nueva):
        region_actual = logic.obtener_region()
        moneda_nueva = logic.REGIONES[region_nueva]["moneda"]
        return (region_actual["moneda"] == moneda_nueva
                or messagebox.askyesno(
                    "Cambiar moneda",
                    f"La moneda cambiará de {region_actual['moneda']} "
                    f"a {moneda_nueva}.\n\n"
                    "Los importes existentes no se convertirán; solo "
                    "cambiará su presentación. ¿Continuar?",
                    parent=self.winfo_toplevel()))

    def aplicar_region(self):
        try:
            region_nueva = logic.region_desde_opcion(self.combo_region.get())
        except logic.ValidationError as e:
            messagebox.showwarning("Datos inválidos", str(e),
                                   parent=self.winfo_toplevel())
            return
        if not self._confirmar_region(region_nueva):
            return
        try:
            logic.guardar_region(region_nueva)
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("No se pudo aplicar la región", str(e),
                                 parent=self.winfo_toplevel())
            return
        self.app.actualizar_todo()
        messagebox.showinfo(
            "Región aplicada",
            "El país, la moneda y los formatos regionales ya están aplicados.",
            parent=self.winfo_toplevel())

    def guardar_identidad(self):
        try:
            pct = logic.parsear_numero(self.entry_impuesto.get() or "0")
            region_nueva = logic.region_desde_opcion(self.combo_region.get())
        except logic.ValidationError as e:
            messagebox.showwarning("Datos inválidos",
                                   str(e), parent=self.winfo_toplevel())
            return
        if not (0 <= pct <= 100):
            messagebox.showwarning("Datos inválidos",
                                   "El impuesto debe estar entre 0% y 100%.",
                                   parent=self.winfo_toplevel())
            return
        if not self._confirmar_region(region_nueva):
            return
        try:
            logic.guardar_ajustes(self.entry_empresa.get(),
                                  self.entry_usuario.get(), pct, region_nueva)
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("No se pudieron guardar los ajustes", str(e),
                                 parent=self.winfo_toplevel())
            return
        self.app.refrescar_sidebar()
        self.app.actualizar_todo()
        messagebox.showinfo("Éxito", "Identidad y ajustes actualizados.",
                            parent=self.winfo_toplevel())

    def respaldo(self):
        try:
            ruta = logic.respaldar_base_de_datos()
        except (OSError, database.DatabaseError) as e:
            messagebox.showerror("Error de respaldo", str(e),
                                 parent=self.winfo_toplevel())
            return
        self.lbl_respaldo.configure(text=f"Último respaldo: {ruta}")
        messagebox.showinfo("Éxito", f"Copia de seguridad creada en:\n{ruta}",
                            parent=self.winfo_toplevel())

    def exportar_historial(self):
        try:
            ruta = logic.exportar_historial_csv()
        except OSError as e:
            messagebox.showerror("Error de exportación", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Éxito", f"Historial exportado a:\n{ruta}",
                            parent=self.winfo_toplevel())


# ---------------------------------------------------------- MENÚ LATERAL
# ------------------------------------------------------------ INVENTARIO
class FormularioProducto(VentanaModal):
    """Alta/edición de producto con validación de campos."""

    def __init__(self, master, titulo, categorias, datos=None, editar=False,
                 guardar=None):
        super().__init__(master, titulo)
        # Alto mayor: con 8 campos el pie de botones debe quedar dentro de la ventana
        self.geometry(f"470x800+{master.winfo_rootx() + 60}"
                      f"+{master.winfo_rooty() + 40}")
        self._guardar = guardar
        categorias = _categorias_menu(categorias)
        self.campos = {}

        # Categoría: combo con las existentes (texto libre admitido)
        caja = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        caja.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(caja, text="Categoría", anchor="w",
                     text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
        self.combo = ctk.CTkComboBox(caja, font=FONT, height=40,
                                     values=categorias or ["General"])
        _estilo_combo(self.combo)
        if datos:
            self.combo.set(datos.get("categoria", "General"))
        self.combo.pack(fill="x")

        moneda = logic.codigo_moneda()
        descripciones = {
            "nombre": "Nombre del producto",
            "codigo": "Código único (no se puede repetir)",
            "precio_compra": f"Precio de compra en {moneda}",
            "precio_venta": f"Precio de venta en {moneda} (≥ precio de compra)",
            "cantidad": "Unidades iniciales en el almacén",
            "stock_minimo": "Alerta cuando el stock llegue a este número",
            "descripcion": "Detalle opcional del producto",
        }
        for clave, etiqueta, placeholder in [
            ("nombre", "Nombre", "Ej. Tornillo M8"),
            ("codigo", "Código", "Ej. TOR-008"),
            ("precio_compra", "Precio de compra", f"Ej. {logic.formatear_numero(12.5)}"),
            ("precio_venta", "Precio de venta", f"Ej. {logic.formatear_numero(18)}"),
            ("cantidad", "Cantidad inicial", "Ej. 100"),
            ("stock_minimo", "Stock mínimo", "Ej. 20"),
            ("descripcion", "Descripción (opcional)",
             "Ej. Tornillo de acero de 8 mm"),
        ]:
            caja_campo = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
            caja_campo.pack(fill="x", pady=(8, 0))
            ctk.CTkLabel(caja_campo, text=etiqueta, anchor="w",
                         text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
            ctk.CTkLabel(caja_campo, text=descripciones[clave], anchor="w",
                         text_color=C_SUB, font=FONT_SMALL).pack(fill="x")
            entry = ctk.CTkEntry(caja_campo, placeholder_text=placeholder,
                                 font=FONT, height=40)
            _estilo_entrada(entry)
            if datos:
                entry.insert(0, datos.get(clave, ""))
            if editar and clave == "cantidad":
                # La cantidad solo se mueve con movimientos registrados
                entry.configure(state="disabled")
                ctk.CTkLabel(caja_campo,
                             text="La cantidad solo cambia con entradas y "
                                  "salidas registradas.",
                             anchor="w", text_color=C_SUB,
                             font=FONT_SMALL).pack(fill="x")
            entry.pack(fill="x")
            self.campos[clave] = entry

        botones = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        botones.pack(fill="x", pady=18)
        ctk.CTkButton(botones, text="Cancelar", fg_color=C_PANEL2,
                      border_width=1, border_color=C_BORDE,
                      hover_color="#2C3E5C", text_color=C_TEXTO,
                      command=self._cancelar).pack(side="right", padx=(8, 0))
        ctk.CTkButton(botones, text="💾 Guardar producto", fg_color=C_ACENTO,
                      hover_color=C_ACENTO_H,
                      command=self._guardar_accion).pack(side="left")

    def _guardar_accion(self):
        datos = {k: e.get() for k, e in self.campos.items()}
        datos["categoria"] = self.combo.get()
        try:
            datos = logic.validar_producto(
                datos["nombre"], datos["codigo"], datos["descripcion"],
                datos["categoria"], datos["precio_compra"],
                datos["precio_venta"], datos["cantidad"], datos["stock_minimo"])
        except logic.ValidationError as e:
            self._aviso(str(e))
            return
        self.resultado = datos
        if self._guardar:
            if self._guardar(datos):  # solo se cierra si se guardó
                self.destroy()
        else:
            self.destroy()


class FormularioMovimiento(VentanaModal):
    """Registro de una entrada o salida de mercancía de un producto."""

    def __init__(self, master, titulo, producto, guardar=None):
        super().__init__(master, titulo)
        self._guardar = guardar
        self.geometry(f"470x480+{master.winfo_rootx() + 60}"
                      f"+{master.winfo_rooty() + 40}")

        info = ctk.CTkFrame(self.cuerpo, fg_color=C_PANEL, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        info.pack(fill="x", pady=(8, 0))
        interior = ctk.CTkFrame(info, fg_color="transparent")
        interior.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(interior,
                     text=f"{producto['nombre']}  ·  {producto['codigo']}",
                     font=FONT_MED, text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior,
                     text=f"Stock disponible: {producto['cantidad']} uds.  ·  "
                          f"mínimo: {producto['stock_minimo']}",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        caja = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        caja.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(caja, text="Tipo de movimiento", anchor="w",
                     text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
        self.combo = ctk.CTkComboBox(caja, values=["Entrada", "Salida"],
                                     font=FONT, height=40)
        _estilo_combo(self.combo)
        self.combo.pack(fill="x")

        for clave, etiqueta, placeholder in [
            ("cantidad", "Cantidad (unidades)", "Ej. 25"),
            ("descripcion", "Motivo / referencia (opcional)",
             "Ej. reposición del proveedor"),
        ]:
            caja_campo = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
            caja_campo.pack(fill="x", pady=(8, 0))
            ctk.CTkLabel(caja_campo, text=etiqueta, anchor="w",
                         text_color=C_TEXTO, font=FONT_MED).pack(fill="x")
            entry = ctk.CTkEntry(caja_campo, placeholder_text=placeholder,
                                 font=FONT, height=40)
            _estilo_entrada(entry)
            entry.pack(fill="x")
            setattr(self, f"entry_{clave}", entry)

        botones = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        botones.pack(fill="x", pady=18)
        ctk.CTkButton(botones, text="Cancelar", fg_color=C_PANEL2,
                      border_width=1, border_color=C_BORDE,
                      hover_color="#2C3E5C", text_color=C_TEXTO,
                      command=self._cancelar).pack(side="right", padx=(8, 0))
        ctk.CTkButton(botones, text="💾 Registrar movimiento",
                      fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                      command=self._guardar_accion).pack(side="left")

    def _guardar_accion(self):
        datos = {
            "tipo": self.combo.get(),
            "cantidad": getattr(self, "entry_cantidad").get(),
            "descripcion": getattr(self, "entry_descripcion").get(),
        }
        try:
            datos["cantidad"] = logic.validar_movimiento(datos["cantidad"])
        except logic.ValidationError as e:
            self._aviso(str(e))
            return
        self.resultado = datos
        if self._guardar:
            if self._guardar(datos):  # solo se cierra si se guardó
                self.destroy()
        else:
            self.destroy()


class PaginaInventario(ctk.CTkFrame):
    """Gestión de inventario: productos, entradas/salidas y alertas de stock.
    Todas las operaciones se guardan en SQLite a través de logic.py."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Inventario", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Productos, entradas y salidas con control de stock",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.combo_categoria = ctk.CTkComboBox(fila, font=FONT, height=36,
                                               values=["Todas"])
        _estilo_combo(self.combo_categoria)
        self.combo_categoria.set("Todas")
        self.combo_categoria.pack(side="left", padx=(0, 8))
        self.combo_categoria.bind("<<ComboEvent>>", lambda e: self.refrescar())
        self.busqueda = ctk.CTkEntry(fila, font=FONT, width=230, height=36,
                                     placeholder_text="🔍  Buscar por nombre o código...")
        _estilo_entrada(self.busqueda)
        self.busqueda.pack(side="left", padx=(0, 8))
        self.busqueda.bind("<KeyRelease>", lambda e: self.refrescar())
        self.btn_entrada = BotonAccion(fila, "Entrada", icono="⬆",
                                       fg_color="#1E4D2B", hover_color="#26603A",
                                       texto_color="#3FB950", altura=36,
                                       comando=lambda: self._movimiento("entrada"))
        self.btn_entrada.pack(side="left", padx=(0, 6))
        self.btn_salida = BotonAccion(fila, "Salida", icono="⬇",
                                      fg_color="#4A2026", hover_color="#5C2B32",
                                      texto_color="#F16A63", altura=36,
                                      comando=lambda: self._movimiento("salida"))
        self.btn_salida.pack(side="left", padx=(0, 6))
        self.btn_nuevo = BotonAccion(fila, "Nuevo producto", icono="＋",
                                     fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                     texto_color="#FFFFFF", altura=36,
                                     comando=self.nuevo)
        self.btn_nuevo.pack(side="left")
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        # KPIs del inventario (datos reales de SQLite)
        kpis = ctk.CTkFrame(self, fg_color="transparent")
        kpis.pack(fill="x", padx=16, pady=(0, 8))
        self.kpis = {}
        for clave, titulo, icono in [
            ("productos", "Productos", "📦"),
            ("unidades", "Unidades disponibles", "🗃"),
            ("agotados", "Agotados", "⛔"),
            ("bajos", "Stock bajo", "⚠"),
        ]:
            caja = ctk.CTkFrame(kpis, fg_color=C_PANEL, corner_radius=10,
                                border_width=1, border_color=C_BORDE)
            caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
            interior_caja = ctk.CTkFrame(caja, fg_color="transparent")
            interior_caja.pack(fill="x", padx=12, pady=8)
            ctk.CTkLabel(interior_caja, text=f"{icono}  {titulo}",
                         font=FONT_MED, text_color=C_SUB).pack(anchor="w")
            valor = ctk.CTkLabel(interior_caja, text="0",
                                 font=("Segoe UI", 20, "bold"),
                                 text_color=C_TEXTO)
            valor.pack(anchor="w")
            self.kpis[clave] = valor

        # Banner de alertas de stock
        self.alerta = ctk.CTkLabel(self, text="", font=FONT_MED)
        self.alerta.pack(fill="x", padx=16, pady=(0, 6))

        # Tabla de productos
        self.tabla = TablaProfesional(self,
                                      columnas=["Nombre", "Código", "Categoría",
                                                "P. compra", "P. venta",
                                                "Stock", "Estado"],
                                      anchos=[2.2, 1.1, 1.2, 1.1, 1.1, 0.7, 1.0],
                                      badge_col=6, acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 6))
        self.tabla.conectar_acciones(self.editar_id, self.eliminar_id)

        # Historial de movimientos recientes
        movs_caja = ctk.CTkFrame(self, fg_color="transparent")
        movs_caja.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        ctk.CTkLabel(movs_caja, text="Movimientos recientes", font=FONT_MED,
                     text_color=C_TEXTO).pack(anchor="w", pady=(0, 4))
        self.tabla_movs = TablaProfesional(movs_caja,
                                           columnas=["Fecha", "Producto",
                                                     "Tipo", "Cantidad",
                                                     "Detalle"],
                                           anchos=[1.1, 2.2, 1.0, 0.7, 2.6],
                                           badge_col=2)
        self.tabla_movs.pack(fill="both", expand=True)
        self.refrescar()


    def refrescar(self):
        """Recarga productos (con filtro y búsqueda), KPIs, alertas e historial."""
        categoria = self.combo_categoria.get()
        if categoria in ("Todas", ""):
            categoria = None
        productos = database.listar_productos(categoria=categoria,
                                              query=self.busqueda.get())
        filas = [(r["id"], [r["nombre"], r["codigo"], r["categoria"],
                            fmt_dinero(r["precio_compra"]),
                            fmt_dinero(r["precio_venta"]),
                            str(r["cantidad"]), logic.estado_inventario(r)])
                 for r in productos]
        self.tabla.cargar(filas)
        self.lbl_contador.configure(text=f"{len(filas)} producto(s)")

        resumen = database.resumen_inventario()
        self.kpis["productos"].configure(text=str(resumen["n_productos"]))
        self.kpis["unidades"].configure(text=str(resumen["n_unidades"]))
        self.kpis["agotados"].configure(text=str(resumen["n_agotados"]))
        self.kpis["bajos"].configure(text=str(resumen["n_bajos"]))

        criticos = [r["nombre"] for r in database.listar_productos()
                    if r["cantidad"] == 0
                    or (r["cantidad"] > 0 and r["cantidad"] <= r["stock_minimo"])]
        if resumen["n_agotados"] or resumen["n_bajos"]:
            lista = ", ".join(criticos[:6])
            mas = f" y {len(criticos) - 6} más" if len(criticos) > 6 else ""
            self.alerta.configure(
                text=f"⚠  Stock crítico: {resumen['n_agotados']} agotado(s), "
                     f"{resumen['n_bajos']} bajo mínimo — {lista}{mas}",
                text_color=C_AMARILLO)
        else:
            self.alerta.configure(text="✔  Sin alertas de stock",
                                  text_color=C_VERDE)

        movs = [(m["id"], [logic.formatear_fecha(m["fecha"]), m["nombre"],
                           "Entrada" if m["tipo"] == "entrada" else "Salida",
                           str(m["cantidad"]), m["descripcion"] or "—"])
                for m in database.listar_movimientos(limite=10)]
        self.tabla_movs.cargar(movs)
        self.app.actualizar_todo()

    def nuevo(self):
        def guardar(datos):
            try:
                logic.registrar_producto(datos["nombre"], datos["codigo"],
                                         datos["descripcion"], datos["categoria"],
                                         datos["precio_compra"], datos["precio_venta"],
                                         datos["cantidad"], datos["stock_minimo"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al registrar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito",
                                f"Producto '{datos['nombre']}' registrado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioProducto(self.winfo_toplevel(), "Nuevo producto",
                           categorias=database.listar_categorias(),
                           guardar=guardar)

    def editar_id(self, id_producto):
        producto = database.obtener_producto(id_producto)
        if producto is None:
            return

        def guardar(datos):
            try:
                logic.actualizar_producto(id_producto, datos["nombre"],
                                          datos["codigo"], datos["descripcion"],
                                          datos["categoria"], datos["precio_compra"],
                                          datos["precio_venta"], datos["stock_minimo"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al actualizar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo("Éxito", "Producto actualizado correctamente.",
                                parent=self.winfo_toplevel())
            return True
        FormularioProducto(self.winfo_toplevel(), f"Editar · {producto['nombre']}",
                           categorias=database.listar_categorias(),
                           datos=dict(producto), editar=True, guardar=guardar)

    def eliminar_id(self, id_producto):
        producto = database.obtener_producto(id_producto)
        if producto is None:
            return
        if not messagebox.askyesno(
                "Eliminar producto",
                f"¿Eliminar '{producto['nombre']}' ({producto['codigo']})?\n\n"
                "Se eliminarán también todos sus movimientos de inventario.",
                parent=self.winfo_toplevel()):
            return
        try:
            logic.eliminar_producto(id_producto)
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo("Éxito", "Producto eliminado.",
                            parent=self.winfo_toplevel())

    def _movimiento(self, tipo):
        """Abre el formulario de entrada/salida para el producto seleccionado."""
        id_sel = self.tabla.seleccion()
        if id_sel is None:
            messagebox.showinfo("Selección requerida",
                                "Haz clic en la fila del producto antes de "
                                "registrar el movimiento.",
                                parent=self.winfo_toplevel())
            return
        producto = database.obtener_producto(id_sel)
        if producto is None:
            return

        def guardar(datos):
            try:
                if tipo == "entrada":
                    logic.registrar_entrada(id_sel, producto["nombre"],
                                            datos["cantidad"], datos["descripcion"])
                else:
                    logic.registrar_salida(id_sel, producto["nombre"],
                                           datos["cantidad"], datos["descripcion"])
            except (logic.ValidationError, database.DatabaseError) as e:
                messagebox.showerror("Error al registrar", str(e),
                                     parent=self.winfo_toplevel())
                return False
            self.refrescar()
            messagebox.showinfo(
                "Éxito",
                f"{tipo.capitalize()} de {datos['cantidad']} uds. registrada.\n\n"
                f"Stock actual de '{producto['nombre']}': "
                f"{database.obtener_producto(id_sel)['cantidad']} uds.",
                parent=self.winfo_toplevel())
            return True
        titulo = "Entrada de mercancía" if tipo == "entrada" else "Salida de mercancía"
        FormularioMovimiento(self.winfo_toplevel(),
                             f"{titulo} · {producto['nombre']}",
                             producto, guardar=guardar)


# ---------------------------------------------------------- PUNTO DE VENTA
class PaginaPOS(ctk.CTkFrame):
    """Caja registradora: catálogo de productos, carrito y cobro con factura."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._carrito = {}          # producto_id -> {"producto": fila, "cantidad": int}
        self._clientes = {}         # nombre -> id del cliente (None = ocasional)
        self._ultima_venta = None   # id de la última venta registrada

        # ------- Cabecera
        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Punto de Venta", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Selecciona productos, cobra y emite tu comprobante",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")
        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        # ------- Escáner de código de barras (lector tecladado: código + Enter)
        fila_esc = ctk.CTkFrame(controles, fg_color="transparent")
        fila_esc.pack(fill="x", pady=(0, 8))
        self.entrada_escanner = ctk.CTkEntry(fila_esc, font=FONT_SMALL,
                                             width=280, height=32,
                                             placeholder_text="📷  Escanear código de barras…")
        _estilo_entrada(self.entrada_escanner)
        self.entrada_escanner.pack()
        self.entrada_escanner.bind("<Return>", lambda e: self._escanear())
        self.lbl_scan = ctk.CTkLabel(fila_esc, text="", font=FONT_SMALL,
                                     text_color=C_VERDE, anchor="w")
        self.lbl_scan.pack(fill="x", pady=(2, 0))
        self.busqueda = ctk.CTkEntry(controles, font=FONT, width=280, height=36,
                                     placeholder_text="🔍  Nombre o código...")
        _estilo_entrada(self.busqueda)
        self.busqueda.pack(side="left")
        self.busqueda.bind("<KeyRelease>", lambda e: self.refrescar_productos())
        self.btn_act = BotonAccion(controles, "Actualizar", icono="🔄",
                                   fg_color=C_PANEL2, altura=36, comando=self.refrescar)
        self.btn_act.pack(side="left", padx=(8, 0))
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        # ------- Catálogo de productos y carrito
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=16, pady=(4, 12))

        caja_prod = ctk.CTkFrame(cuerpo, fg_color=C_PANEL, corner_radius=12,
                                 border_width=1, border_color=C_BORDE)
        caja_prod.pack(side="left", expand=True, fill="both", padx=(0, 10))
        ctk.CTkLabel(caja_prod, text="Productos — clic para añadir al carrito",
                     font=FONT_SUB, text_color=C_TEXTO).pack(anchor="w",
                     padx=14, pady=(10, 0))
        self.tabla_productos = TablaProfesional(
            caja_prod, columnas=["Producto", "Precio", "Stock"],
            anchos=[2.8, 1.3, 1.1], badge_col=2)
        self.tabla_productos.pack(fill="both", expand=True, padx=12, pady=(4, 10))
        self.tabla_productos.conectar_callback(self._agregar_por_id)

        caja_carrito = ctk.CTkFrame(cuerpo, fg_color=C_PANEL, corner_radius=12,
                                    border_width=1, border_color=C_BORDE)
        caja_carrito.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(caja_carrito, text="Carrito", font=FONT_SUB,
                     text_color=C_TEXTO).pack(anchor="w", padx=14, pady=(10, 0))
        self.caja_lineas = ctk.CTkScrollableFrame(caja_carrito,
                                                  fg_color="transparent",
                                                  height=230)
        self.caja_lineas.pack(fill="both", expand=True, padx=10, pady=(2, 0))

        # ------- Panel de totales
        panel = ctk.CTkFrame(caja_carrito, fg_color=C_PANEL2, corner_radius=10)
        panel.pack(fill="x", padx=10, pady=(6, 10))
        fila1 = ctk.CTkFrame(panel, fg_color="transparent")
        fila1.pack(fill="x", padx=12, pady=(10, 0))
        self.lbl_subtotal = ctk.CTkLabel(fila1, text="Subtotal: —", font=FONT_MED,
                                         text_color=C_TEXTO, anchor="w")
        self.lbl_subtotal.pack(side="left")
        self.lbl_descuento = ctk.CTkLabel(fila1, text="", font=FONT_SMALL,
                                          text_color=C_SUB, anchor="w")
        self.lbl_descuento.pack(side="right")
        self.lbl_impuesto = ctk.CTkLabel(fila1, text="", font=FONT_SMALL,
                                         text_color=C_SUB, anchor="w")
        self.lbl_impuesto.pack(side="right", padx=(0, 8))
        fila2 = ctk.CTkFrame(panel, fg_color="transparent")
        fila2.pack(fill="x", padx=12)
        self.lbl_total = ctk.CTkLabel(fila2, text="TOTAL: —", font=FONT_CIFRA,
                                      text_color=C_ACENTO, anchor="w")
        self.lbl_total.pack(side="left")
        self.lbl_cambio = ctk.CTkLabel(fila2, text="", font=FONT_MED,
                                       text_color=C_VERDE, anchor="w")
        self.lbl_cambio.pack(side="right")

        # ------- Cobro: cliente, método, descuento y efectivo
        pago = ctk.CTkFrame(caja_carrito, fg_color="transparent")
        pago.pack(fill="x", padx=12, pady=(2, 10))
        fila_cli = ctk.CTkFrame(pago, fg_color="transparent")
        fila_cli.pack(fill="x")
        self.combo_cliente = ctk.CTkComboBox(fila_cli,
                                             values=["Cliente ocasional"],
                                             font=FONT_SMALL, width=190, height=32)
        _estilo_combo(self.combo_cliente)
        self.combo_cliente.set("Cliente ocasional")
        self.combo_cliente.pack(side="left")
        self.combo_metodo = ctk.CTkComboBox(fila_cli,
                                            values=["Efectivo", "Transferencia",
                                                    "Tarjeta"],
                                            font=FONT_SMALL, width=125, height=32)
        _estilo_combo(self.combo_metodo)
        self.combo_metodo.set("Efectivo")
        self.combo_metodo.configure(command=self._actualizar_cambio)
        self.combo_metodo.pack(side="right")
        fila_desc = ctk.CTkFrame(pago, fg_color="transparent")
        fila_desc.pack(fill="x", pady=(6, 0))
        self.entrada_descuento = ctk.CTkEntry(fila_desc, font=FONT_SMALL,
                                              width=60, height=32,
                                              placeholder_text="%")
        _estilo_entrada(self.entrada_descuento)
        self.entrada_descuento.pack(side="left")
        self.entrada_descuento.bind("<KeyRelease>", lambda e: self._actualizar_cambio())
        ctk.CTkLabel(fila_desc, text="Descuento", font=FONT_SMALL,
                     text_color=C_SUB).pack(side="left", padx=(6, 0))
        self.entrada_recibido = ctk.CTkEntry(fila_desc, font=FONT_SMALL,
                                             width=100, height=32,
                                             placeholder_text="Recibido")
        _estilo_entrada(self.entrada_recibido)
        self.entrada_recibido.pack(side="right")
        self.entrada_recibido.bind("<KeyRelease>", lambda e: self._actualizar_cambio())
        fila_btn = ctk.CTkFrame(pago, fg_color="transparent")
        fila_btn.pack(fill="x", pady=(8, 0))
        self.btn_confirmar = BotonAccion(fila_btn, "Confirmar venta", icono="✔",
                                         fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                         texto_color="#FFFFFF", altura=36,
                                         comando=self.confirmar)
        self.btn_confirmar.pack(side="left", expand=True, fill="x")
        self.btn_imprimir = BotonAccion(fila_btn, "Imprimir", icono="🖨",
                                        fg_color=C_PANEL2, altura=36,
                                        comando=self.imprimir_ultima)
        self.btn_imprimir.pack(side="right", padx=(8, 0))
        self.btn_vaciar = BotonAccion(fila_btn, "Vaciar", icono="🗑",
                                      fg_color=C_PANEL2, altura=36,
                                      comando=self.vaciar)
        self.btn_vaciar.pack(side="right", padx=(0, 8))

        self.refrescar()

    # -------------------------------------------------- catálogo y carrito
    def refrescar(self):
        """Relee productos y clientes, y redibuja el carrito."""
        self.refrescar_productos()
        self._cargar_clientes()
        self._render_carrito()

    def refrescar_productos(self):
        query = self.busqueda.get().strip()
        productos = database.listar_productos(query=query or None)
        filas = [(r["id"], [r["nombre"], fmt_dinero(r["precio_venta"]),
                            f"{r['cantidad']} uds. · "
                            f"{logic.estado_inventario(r)}"])
                 for r in productos]
        self.tabla_productos.cargar(filas)
        self.lbl_contador.configure(text=f"{len(filas)} producto(s)")

    def _cargar_clientes(self):
        clientes = database.listar_clientes()
        self._clientes = {c["nombre"]: c["id"] for c in clientes}
        valores = ["Cliente ocasional"] + [c["nombre"] for c in clientes]
        self.combo_cliente.configure(values=valores)
        actual = self.combo_cliente.get()
        if actual not in valores:
            self.combo_cliente.set("Cliente ocasional")

    def _agregar_por_id(self, id_producto):
        producto = database.obtener_producto(id_producto)
        if producto is None:
            return
        if producto["cantidad"] == 0:
            messagebox.showinfo("Sin stock",
                                f"'{producto['nombre']}' está agotado.\n\n"
                                "Registra una entrada desde la sección "
                                "'Inventario'.",
                                parent=self.winfo_toplevel())
            return
        datos = self._carrito.get(id_producto)
        if datos and datos["cantidad"] + 1 > producto["cantidad"]:
            messagebox.showwarning("Stock limitado",
                                   f"Solo hay {producto['cantidad']} uds. "
                                   f"de '{producto['nombre']}'.",
                                   parent=self.winfo_toplevel())
            return
        if datos:
            datos["cantidad"] += 1
        else:
            self._carrito[id_producto] = {"producto": producto, "cantidad": 1}
        self._render_carrito()

    def _cambiar(self, id_producto, delta):
        datos = self._carrito.get(id_producto)
        if datos is None:
            return
        nueva = datos["cantidad"] + delta
        if nueva <= 0:
            self._quitar(id_producto)
            return
        if nueva > datos["producto"]["cantidad"]:
            messagebox.showwarning("Stock limitado",
                                   f"Solo hay {datos['producto']['cantidad']} "
                                   f"uds. de '{datos['producto']['nombre']}'.",
                                   parent=self.winfo_toplevel())
            return
        datos["cantidad"] = nueva
        self._render_carrito()

    def _quitar(self, id_producto):
        self._carrito.pop(id_producto, None)
        self._render_carrito()

    def vaciar(self):
        self._carrito.clear()
        self.entrada_recibido.delete(0, tk.END)
        self._render_carrito()

    def _render_carrito(self):
        """Redibuja las líneas del carrito y los totales en vivo."""
        for widget in self.caja_lineas.winfo_children():
            widget.destroy()
        if not self._carrito:
            caja = ctk.CTkFrame(self.caja_lineas, fg_color=C_PANEL2,
                                corner_radius=10)
            caja.pack(fill="x", pady=4)
            ctk.CTkLabel(caja, text="El carrito está vacío.\n"
                                    "Haz clic en un producto para añadirlo.",
                         text_color=C_SUB, font=FONT_SMALL).pack(pady=10)
        else:
            for i, (id_prod, datos) in enumerate(self._carrito.items()):
                base = C_PANEL if i % 2 else C_PANEL2
                fila = ctk.CTkFrame(self.caja_lineas, fg_color=base,
                                    corner_radius=8)
                fila.pack(fill="x", pady=3)
                ctk.CTkLabel(fila, text=datos["producto"]["nombre"],
                             font=FONT, text_color=C_TEXTO, width=150,
                             anchor="w").pack(side="left", padx=(10, 0), pady=4)
                ctk.CTkButton(fila, text="➖", width=30, height=26,
                              font=FONT_SMALL, fg_color=C_CARD2,
                              hover_color="#2C3E5C", text_color=C_TEXTO,
                              command=lambda k=id_prod: self._cambiar(k, -1)).pack(
                    side="left", padx=(0, 4))
                ctk.CTkLabel(fila, text=str(datos["cantidad"]),
                             font=FONT_MED, text_color=C_TEXTO, width=30).pack(
                    side="left")
                ctk.CTkButton(fila, text="➕", width=30, height=26,
                              font=FONT_SMALL, fg_color=C_CARD2,
                              hover_color="#2C3E5C", text_color=C_TEXTO,
                              command=lambda k=id_prod: self._cambiar(k, 1)).pack(
                    side="left", padx=(4, 8))
                sub = datos["producto"]["precio_venta"] * datos["cantidad"]
                ctk.CTkLabel(fila, text=fmt_dinero(sub), font=FONT_MED,
                             text_color=C_CLARO, width=110,
                             anchor="e").pack(side="right")
                ctk.CTkButton(fila, text="✕", width=30, height=26,
                              font=FONT_SIMBOLO, fg_color="transparent",
                              hover_color="#4A2026", text_color="#F16A63",
                              command=lambda k=id_prod: self._quitar(k)).pack(
                    side="right", padx=(4, 8))

        # ------- Totales en vivo (con impuesto configurado)
        subtotal = sum(d["producto"]["precio_venta"] * d["cantidad"]
                       for d in self._carrito.values())
        imp_pct = logic.obtener_impuesto_pct()
        try:
            pct = logic.parsear_numero(self.entrada_descuento.get() or "0")
        except logic.ValidationError:
            pct = 0.0
        if not (0 <= pct <= 100):
            pct = 0.0
        descuento = round(subtotal * pct / 100, 2)
        neto = round(subtotal - descuento, 2)
        impuesto = round(neto * imp_pct / 100, 2)
        total = round(neto + impuesto, 2)
        self.lbl_subtotal.configure(text=f"Subtotal: {fmt_dinero(subtotal)}")
        self.lbl_descuento.configure(
            text=f"Descuento: {fmt_dinero(descuento)}" if descuento > 0 else "")
        self.lbl_impuesto.configure(
            text=(f"Impuesto ({imp_pct:g}%): {fmt_dinero(impuesto)}"
                  if impuesto > 0 else ""))
        self.lbl_total.configure(
            text=f"TOTAL: {fmt_dinero(total)}" if total > 0 else "TOTAL: —")
        self._actualizar_cambio(total)

    def _actualizar_cambio(self, total=None):
        """Muestra el cambio en vivo para efectivo o el aviso de pago parcial."""
        if total is None:
            subtotal = sum(d["producto"]["precio_venta"] * d["cantidad"]
                           for d in self._carrito.values())
            imp_pct = logic.obtener_impuesto_pct()
            try:
                pct = logic.parsear_numero(self.entrada_descuento.get() or "0")
            except logic.ValidationError:
                pct = 0.0
            if not (0 <= pct <= 100):
                pct = 0.0
            neto = round(subtotal * (1 - pct / 100), 2)
            total = round(neto + round(neto * imp_pct / 100, 2), 2)
        if self.combo_metodo.get() != "Efectivo" or total <= 0:
            self.lbl_cambio.configure(text="")
            return
        try:
            recibido = logic.parsear_numero(self.entrada_recibido.get() or "0")
        except logic.ValidationError:
            recibido = 0.0
        if recibido <= 0:
            self.lbl_cambio.configure(text="")
        elif recibido < total:
            nombre = self.combo_cliente.get()
            if nombre != "Cliente ocasional":
                self.lbl_cambio.configure(
                    text=f"Pago parcial — cuenta por cobrar: "
                         f"{fmt_dinero(round(total - recibido, 2))}",
                    text_color="#D29922")
            else:
                self.lbl_cambio.configure(
                    text=f"Faltan {fmt_dinero(round(total - recibido, 2))}",
                    text_color=C_ROJO)
        else:
            self.lbl_cambio.configure(
                text=f"Cambio: {fmt_dinero(round(recibido - total, 2))}",
                text_color=C_VERDE)

    def _escanear(self):
        """Agrega al carrito el producto cuyo código de barras se escaneó."""
        codigo = self.entrada_escanner.get().strip()
        if not codigo:
            return
        producto = database.buscar_producto_por_codigo(codigo)
        if producto is None:
            self.lbl_scan.configure(
                text=f"✕ No se encontró el código '{codigo}'.",
                text_color=C_ROJO)
            return
        if producto["cantidad"] == 0:
            self.lbl_scan.configure(
                text=f"✕ '{producto['nombre']}' está agotado.",
                text_color=C_ROJO)
            return
        self._agregar_por_id(producto["id"])
        self.lbl_scan.configure(
            text=f"✔ Escaneado: {producto['nombre']}", text_color=C_VERDE)

    # -------------------------------------------------------------- cobro
    def confirmar(self):
        """Valida y registra la venta; pregunta si se imprime el comprobante."""
        items = [{"producto": d["producto"], "cantidad": d["cantidad"]}
                 for d in self._carrito.values()]
        nombre = self.combo_cliente.get()
        cliente_id = self._clientes.get(nombre) if nombre != "Cliente ocasional" else None
        mapa_metodos = {"Efectivo": "efectivo",
                        "Transferencia": "transferencia",
                        "Tarjeta": "tarjeta"}
        metodo = mapa_metodos.get(self.combo_metodo.get())
        if metodo is None:
            messagebox.showerror("Método no válido",
                                 f"'{self.combo_metodo.get()}' no es un método de "
                                 "pago válido. Usa Efectivo, Transferencia o Tarjeta.",
                                 parent=self.winfo_toplevel())
            return
        recibido = self.entrada_recibido.get()
        if metodo == "efectivo" and not recibido.strip():
            # Con cliente registrado, un campo vacío es venta a crédito al 100%
            recibido = "0" if cliente_id is not None else ""
        try:
            venta = logic.confirmar_venta(cliente_id, nombre, metodo,
                                          self.entrada_descuento.get(), items,
                                          recibido if metodo == "efectivo" else "")
        except (logic.ValidationError, database.DatabaseError) as e:
            messagebox.showerror("Venta no completada", str(e),
                                 parent=self.winfo_toplevel())
            return
        self._ultima_venta = venta["id"]
        self.vaciar()
        self.refrescar()
        self.app.actualizar_todo()
        mensaje = (f"Venta {venta['factura']} registrada.\n\n"
                   f"Cliente: {venta['cliente_nombre']}\n"
                   f"Total: {fmt_dinero(venta['total'])}")
        if venta["metodo_pago"] == "efectivo":
            mensaje += f"\nRecibido: {fmt_dinero(venta['monto_recibido'])}" \
                       f"\nCambio: {fmt_dinero(venta['cambio'])}"
        pendiente = round(venta["total"] - venta["monto_recibido"], 2)
        if pendiente > 0:
            mensaje += (f"\n\nPendiente por cobrar: {fmt_dinero(pendiente)}"
                        "\nQuedó registrado en cuentas por cobrar.")
        if messagebox.askyesno("Venta exitosa",
                               mensaje + "\n\n¿Imprimir el comprobante?",
                               parent=self.winfo_toplevel()):
            self._imprimir(venta["id"])

    def imprimir_ultima(self):
        if self._ultima_venta is None:
            messagebox.showinfo("Atención",
                                "Aún no hay una venta reciente para imprimir.\n\n"
                                "Confirma una venta primero.",
                                parent=self.winfo_toplevel())
            return
        self._imprimir(self._ultima_venta)

    def _imprimir(self, id_venta):
        try:
            ruta = logic.imprimir_comprobante(id_venta)
        except (logic.ValidationError, database.DatabaseError, OSError) as e:
            messagebox.showerror("Error al imprimir", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Comprobante",
                            "Comprobante PDF abierto.\n"
                            "Para imprimirlo, usa Ctrl+P.\n\n"
                            f"Archivo:\n{ruta}",
                            parent=self.winfo_toplevel())


# ------------------------------------------------------------------ VENTAS
class VentanaDetalleVenta(ctk.CTkToplevel):
    """Ventana modal con el detalle de una venta: líneas, totales y estados."""

    def __init__(self, parent, id_venta):
        super().__init__(parent)
        self.id_venta = id_venta
        venta = database.obtener_venta(id_venta)
        if venta is None:
            self.destroy()
            return
        detalles = database.detalle_venta(id_venta)
        self.title(f"Venta {venta['factura']}")
        self.configure(fg_color=C_FONDO)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.attributes("-topmost", True)
        self.geometry("560x560")
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        cab = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                           border_width=1, border_color=C_BORDE)
        cab.pack(fill="x", padx=14, pady=(12, 6))
        interior = ctk.CTkFrame(cab, fg_color="transparent")
        interior.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(interior, text=f"Factura {venta['factura']}",
                     font=FONT_MED, text_color=C_TEXTO).pack(side="left")
        estado = "Anulada" if venta["anulada"] else "Activa"
        color, etiqueta = _color_de_estado(estado)
        badge = ctk.CTkLabel(interior, text=etiqueta, fg_color=color,
                             text_color="#FFFFFF", corner_radius=8,
                             font=("Segoe UI", 11, "bold"), width=70)
        badge.pack(side="right")
        ctk.CTkLabel(
            interior,
            text=f"{logic.formatear_fecha(venta['fecha'])}  {venta['hora']}",
                     font=FONT_SMALL, text_color=C_SUB).pack(side="right",
                     padx=(0, 10))

        info = ctk.CTkFrame(self, fg_color=C_PANEL2, corner_radius=10)
        info.pack(fill="x", padx=14, pady=(0, 6))
        filas_info = [
            ("Cliente", venta["cliente_nombre"]),
            ("Método de pago", logic.METODOS_PAGO_ES.get(
                venta["metodo_pago"], venta["metodo_pago"])),
        ]
        if venta["anulada"]:
            filas_info.append(("Motivo de anulación",
                               venta["motivo_anulacion"] or "—"))
        for clave, valor in filas_info:
            fila = ctk.CTkFrame(info, fg_color="transparent")
            fila.pack(fill="x")
            ctk.CTkLabel(fila, text=clave, font=FONT_SMALL,
                         text_color=C_SUB, width=130,
                         anchor="w").pack(side="left", padx=(12, 0), pady=4)
            ctk.CTkLabel(fila, text=valor, font=FONT,
                         text_color=C_TEXTO, anchor="w").pack(side="left")

        caja = ctk.CTkScrollableFrame(self, fg_color="transparent")
        caja.pack(fill="both", expand=True, padx=14, pady=(4, 6))
        for i, det in enumerate(detalles):
            base = C_PANEL if i % 2 else C_PANEL2
            fila = ctk.CTkFrame(caja, fg_color=base, corner_radius=8)
            fila.pack(fill="x", pady=2)
            ctk.CTkLabel(fila, text=det["nombre"], font=FONT,
                         text_color=C_TEXTO, width=220, anchor="w").pack(
                side="left", padx=(10, 0), pady=5)
            ctk.CTkLabel(fila, text=f"{det['cantidad']} x "
                                    f"{fmt_dinero(det['precio_unitario'])}",
                         font=FONT_SMALL, text_color=C_SUB, width=150,
                         anchor="w").pack(side="left")
            ctk.CTkLabel(fila, text=fmt_dinero(det["subtotal"]),
                         font=FONT_MED, text_color=C_CLARO,
                         anchor="e").pack(side="right", padx=(0, 10))

        tot = ctk.CTkFrame(self, fg_color=C_PANEL2, corner_radius=10)
        tot.pack(fill="x", padx=14, pady=(0, 8))
        textos = [f"Subtotal: {fmt_dinero(venta['subtotal'])}"]
        if venta["descuento"]:
            textos.append(f"Descuento: {fmt_dinero(venta['descuento'])}")
        if venta["impuesto"]:
            textos.append(f"Impuesto: {fmt_dinero(venta['impuesto'])}")
        textos.append(f"TOTAL: {fmt_dinero(venta['total'])}")
        for texto in textos:
            ctk.CTkLabel(tot, text=texto, font=FONT_MED,
                         text_color=C_TEXTO, anchor="w").pack(
                anchor="w", padx=14,
                pady=(6 if texto.startswith("TOTAL") else 2, 2))
        if venta["metodo_pago"] == "efectivo":
            ctk.CTkLabel(tot, text=f"Recibido: {fmt_dinero(venta['monto_recibido'])}"
                                   f"   ·   Cambio: {fmt_dinero(venta['cambio'])}",
                         font=FONT_SMALL, text_color=C_SUB, anchor="w").pack(
                anchor="w", padx=14, pady=(2, 6))
        pendiente = round(venta["total"] - venta["monto_recibido"], 2)
        if pendiente > 0 and venta["cliente_id"] is not None:
            ctk.CTkLabel(tot, text=f"Pendiente por cobrar (crédito): "
                                   f"{fmt_dinero(pendiente)}",
                         font=FONT_MED, text_color="#D29922",
                         anchor="w").pack(anchor="w", padx=14, pady=(0, 6))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=14, pady=(0, 12))
        self.btn_imprimir = BotonAccion(btns, "Imprimir comprobante", icono="🖨",
                                        fg_color=C_ACENTO, hover_color=C_ACENTO_H,
                                        texto_color="#FFFFFF", altura=36,
                                        comando=self.imprimir)
        self.btn_imprimir.pack(side="left", expand=True, fill="x")
        self.btn_cerrar = BotonAccion(btns, "Cerrar", altura=36,
                                      comando=self.destroy)
        self.btn_cerrar.pack(side="right", padx=(8, 0))

    def imprimir(self):
        try:
            ruta = logic.imprimir_comprobante(self.id_venta)
        except (logic.ValidationError, database.DatabaseError, OSError) as e:
            messagebox.showerror("Error al imprimir", str(e), parent=self)
            return
        messagebox.showinfo("Comprobante",
                            "Comprobante PDF abierto.\n"
                            "Para imprimirlo, usa Ctrl+P.\n\n"
                            f"Archivo:\n{ruta}",
                            parent=self)

    def destroy(self):
        # Liberar el grab antes de cerrar para no bloquear la ventana principal
        try:
            self.grab_release()
        except tk.TclError:
            pass
        super().destroy()


class PaginaVentas(ctk.CTkFrame):
    """Historial de ventas del POS: búsqueda, KPIs, detalle y anulación."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Ventas", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Facturas emitidas en el Punto de Venta",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")
        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.busqueda = ctk.CTkEntry(fila, font=FONT, width=280, height=36,
                                     placeholder_text="🔍  Factura, cliente o producto...")
        _estilo_entrada(self.busqueda)
        self.busqueda.pack(side="left", padx=(0, 8))
        self.busqueda.bind("<KeyRelease>", lambda e: self.refrescar())
        self.combo_filtro = ctk.CTkComboBox(fila, values=["Todas", "Solo activas"],
                                            font=FONT, width=110, height=36)
        _estilo_combo(self.combo_filtro)
        self.combo_filtro.set("Todas")
        self.combo_filtro.configure(command=lambda v: self.refrescar())
        self.combo_filtro.pack(side="left", padx=(0, 8))
        # ------- Filtro por método de pago
        self.combo_metodo = ctk.CTkComboBox(fila,
                                            values=["Todos", "Efectivo",
                                                    "Transferencia", "Tarjeta"],
                                            font=FONT, width=120, height=36)
        _estilo_combo(self.combo_metodo)
        self.combo_metodo.set("Todos")
        self.combo_metodo.configure(command=lambda v: self.refrescar())
        self.combo_metodo.pack(side="left", padx=(0, 8))
        # ------- Filtro por período
        self.combo_periodo = ctk.CTkComboBox(fila,
                                             values=["Todo el historial",
                                                     "Este mes", "3 meses",
                                                     "6 meses", "12 meses"],
                                             font=FONT, width=130, height=36)
        _estilo_combo(self.combo_periodo)
        self.combo_periodo.set("Todo el historial")
        self.combo_periodo.configure(command=lambda v: self.refrescar())
        self.combo_periodo.pack(side="left", padx=(0, 8))
        self.btn_act = BotonAccion(fila, "Actualizar", icono="🔄",
                                   fg_color=C_PANEL2, altura=36,
                                   comando=self.refrescar)
        self.btn_act.pack(side="left")

        # ------- KPIs del mes actual
        caja_kpis = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                 border_width=1, border_color=C_BORDE)
        caja_kpis.pack(fill="x", padx=16)
        interior_k = ctk.CTkFrame(caja_kpis, fg_color="transparent")
        interior_k.pack(fill="x", padx=10, pady=8)
        self.kpis = {}
        for clave, titulo in [("ventas_mes", "Ventas del mes"),
                              ("ingresos_mes", "Ingresos del mes")]:
            self.kpis[clave] = self._kpi(interior_k, clave, titulo)

        self.tabla = TablaProfesional(self,
                                      columnas=["Factura", "Cliente", "Método",
                                                "Fecha", "Total", "Estado"],
                                      anchos=[1.2, 2.0, 1.2, 1.0, 1.2, 1.0],
                                      badge_col=5, acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 14))
        self.tabla.conectar_acciones(self.ver_detalle, self.anular_id)
        self.refrescar()

    def _kpi(self, padre, clave, titulo):
        caja = ctk.CTkFrame(padre, fg_color=C_PANEL2, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
        ctk.CTkLabel(caja, text=titulo, font=FONT_SMALL,
                     text_color=C_SUB).pack(padx=14, pady=(10, 0), anchor="w")
        valor = ctk.CTkLabel(caja, text="—", font=FONT_CIFRA,
                             text_color=C_TEXTO, anchor="w")
        valor.pack(padx=14, pady=(2, 10), anchor="w")
        return valor

    def _rango_periodo(self):
        """Convierte el combo de período en (desde, hasta) en AAAA-MM-DD."""
        import datetime
        sel = self.combo_periodo.get()
        hoy = datetime.date.today()
        if sel == "Todo el historial":
            return None, None
        if sel == "Este mes":
            return hoy.replace(day=1).isoformat(), hoy.isoformat()
        n = int(sel.split()[0])
        y, m = hoy.year, hoy.month
        m -= (n - 1)
        while m <= 0:
            m += 12
            y -= 1
        return datetime.date(y, m, 1).isoformat(), hoy.isoformat()

    def refrescar(self):
        """Recarga KPIs del mes y el historial con los filtros activos."""
        hoy = logic.fecha_hoy()
        ventas_mes = database.resumen_ventas(f"{hoy[:7]}-01", hoy)
        self.kpis["ventas_mes"].configure(
            text=logic.formatear_numero(ventas_mes["n_ventas"], 0))
        self.kpis["ingresos_mes"].configure(text=fmt_dinero(ventas_mes["ingresos"]))
        query = self.busqueda.get().strip()
        solo_activas = self.combo_filtro.get() == "Solo activas"
        mapa_metodos = {"Efectivo": "efectivo",
                        "Transferencia": "transferencia",
                        "Tarjeta": "tarjeta"}
        metodo = mapa_metodos.get(self.combo_metodo.get())
        desde, hasta = self._rango_periodo()
        ventas = database.listar_ventas(query=query or None,
                                        solo_activas=solo_activas,
                                        desde=desde, hasta=hasta,
                                        metodo=metodo)
        filas = [(v["id"], [v["factura"], v["cliente_nombre"],
                            logic.METODOS_PAGO_ES.get(v["metodo_pago"],
                                                      v["metodo_pago"]),
                            logic.formatear_fecha(v["fecha"]),
                            fmt_dinero(v["total"]),
                            "Anulada" if v["anulada"] else "Activa"])
                 for v in ventas]
        self.tabla.cargar(filas)
        self.app.actualizar_todo()

    def ver_detalle(self, id_venta):
        """Abre la ventana modal con el detalle de la venta."""
        VentanaDetalleVenta(self.winfo_toplevel(), id_venta)

    def anular_id(self, id_venta):
        """Anula la venta con confirmación; el stock se devuelve al inventario."""
        venta = database.obtener_venta(id_venta)
        if venta is None:
            return
        if venta["anulada"]:
            messagebox.showinfo("Ya anulada",
                                f"La venta {venta['factura']} ya fue anulada.",
                                parent=self.winfo_toplevel())
            return
        if not messagebox.askyesno(
                "Anular venta",
                f"¿Anular la venta {venta['factura']} ({fmt_dinero(venta['total'])})?\n\n"
                "Las unidades se devolverán al inventario y la venta "
                "quedará marcada como 'Anulada' en el historial.",
                parent=self.winfo_toplevel()):
            return
        try:
            logic.anular_venta(id_venta, motivo="Anulada desde el historial de ventas")
        except logic.ValidationError as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo("Éxito",
                            f"Venta {venta['factura']} anulada.\n\n"
                            "El stock se devolvió al inventario.",
                            parent=self.winfo_toplevel())


class PaginaCaja(ctk.CTkFrame):
    """Caja del sistema: cada cobro de ventas y pagos de clientes, por método."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Caja", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior, text="Cobros de ventas y pagos de clientes",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")
        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.combo_metodo = ctk.CTkComboBox(fila,
                                            values=["Todos", "Efectivo",
                                                    "Transferencia", "Tarjeta"],
                                            font=FONT, width=120, height=36)
        _estilo_combo(self.combo_metodo)
        self.combo_metodo.set("Todos")
        self.combo_metodo.configure(command=lambda v: self.refrescar())
        self.combo_metodo.pack(side="left", padx=(0, 8))
        self.combo_periodo = ctk.CTkComboBox(fila,
                                             values=["Este mes", "Todo el historial"],
                                             font=FONT, width=140, height=36)
        _estilo_combo(self.combo_periodo)
        self.combo_periodo.set("Este mes")
        self.combo_periodo.configure(command=lambda v: self.refrescar())
        self.combo_periodo.pack(side="left", padx=(0, 8))
        self.btn_act = BotonAccion(fila, "Actualizar", icono="🔄",
                                   fg_color=C_PANEL2, altura=36,
                                   comando=self.refrescar)
        self.btn_act.pack(side="left")
        self.btn_cierre = BotonAccion(
            fila, "Cerrar día", icono="🔒", fg_color=C_ACENTO,
            hover_color=C_ACENTO_H, texto_color="#FFFFFF", altura=36,
            comando=self.cerrar_dia)
        self.btn_cierre.pack(side="left", padx=(8, 0))

        self.lbl_cierre = ctk.CTkLabel(
            self, text="", font=FONT_SMALL, text_color=C_SUB, anchor="w")
        self.lbl_cierre.pack(fill="x", padx=20, pady=(0, 8))

        # ------- KPIs del período
        caja_kpis = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                 border_width=1, border_color=C_BORDE)
        caja_kpis.pack(fill="x", padx=16)
        interior_k = ctk.CTkFrame(caja_kpis, fg_color="transparent")
        interior_k.pack(fill="x", padx=10, pady=8)
        self.kpis = {}
        for clave, titulo in [("ingresos", "Ingresos del período"),
                              ("movimientos", "Movimientos"),
                              ("efectivo", "En efectivo"),
                              ("tarjeta", "En tarjeta")]:
            self.kpis[clave] = self._kpi(interior_k, clave, titulo)

        self.tabla = TablaProfesional(self,
                                      columnas=["Fecha", "Hora", "Método",
                                                "Monto", "Origen", "Detalle"],
                                      anchos=[1.0, 0.8, 1.2, 1.2, 0.8, 2.6])
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 14))
        self.refrescar()

    def _kpi(self, padre, clave, titulo):
        caja = ctk.CTkFrame(padre, fg_color=C_PANEL2, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
        ctk.CTkLabel(caja, text=titulo, font=FONT_SMALL,
                     text_color=C_SUB).pack(padx=14, pady=(10, 0), anchor="w")
        valor = ctk.CTkLabel(caja, text="—", font=FONT_CIFRA,
                             text_color=C_TEXTO, anchor="w")
        valor.pack(padx=14, pady=(2, 10), anchor="w")
        return valor

    def _rango(self):
        if self.combo_periodo.get() == "Todo el historial":
            return None, None
        import datetime
        hoy = datetime.date.today()
        return hoy.replace(day=1).isoformat(), hoy.isoformat()

    def cerrar_dia(self):
        """Cuenta el efectivo y guarda el cierre del día actual."""
        hoy = logic.fecha_hoy()
        cierre_existente = logic.obtener_cierre_caja(hoy)
        if cierre_existente:
            messagebox.showinfo(
                "Caja cerrada",
                f"La caja del {logic.formatear_fecha(hoy)} ya fue cerrada por "
                f"{cierre_existente['usuario']}.\n"
                f"Diferencia: {fmt_diferencia(cierre_existente['diferencia'])}",
                parent=self.winfo_toplevel())
            return

        resumen = database.resumen_caja(hoy, hoy)
        esperado = resumen["por_metodo"].get("efectivo", 0)
        contado = simpledialog.askstring(
            "Cierre de caja",
            f"Efectivo esperado: {fmt_dinero(esperado)}\n"
            "Introduce el efectivo contado (solo el monto):",
            initialvalue=logic.formatear_numero(esperado),
            parent=self.winfo_toplevel())
        if contado is None:
            return
        if not messagebox.askyesno(
                "Confirmar cierre",
                f"El efectivo esperado es {fmt_dinero(esperado)}.\n"
                f"¿Guardar el monto {contado} como efectivo contado?",
                parent=self.winfo_toplevel()):
            return
        try:
            cierre = logic.cerrar_caja(contado, hoy)
        except (logic.ValidationError, database.DatabaseError, OSError) as e:
            messagebox.showerror("No se pudo cerrar la caja", str(e),
                                 parent=self.winfo_toplevel())
            return
        self.refrescar()
        messagebox.showinfo(
            "Cierre de caja guardado",
            f"Fecha: {logic.formatear_fecha(cierre['fecha'])}\n"
            f"Ingresos totales: {fmt_dinero(cierre['ingresos_totales'])}\n"
            f"Efectivo esperado: {fmt_dinero(cierre['efectivo_esperado'])}\n"
            f"Efectivo contado: {fmt_dinero(cierre['efectivo_contado'])}\n"
            f"Diferencia: {fmt_diferencia(cierre['diferencia'])}\n"
            f"Transferencias: {fmt_dinero(cierre['transferencia'])}\n"
            f"Tarjeta: {fmt_dinero(cierre['tarjeta'])}",
            parent=self.winfo_toplevel())

    def refrescar(self):
        """Recarga el resumen de caja y la lista de movimientos filtrada."""
        desde, hasta = self._rango()
        mapa = {"Efectivo": "efectivo", "Transferencia": "transferencia",
                "Tarjeta": "tarjeta"}
        metodo = mapa.get(self.combo_metodo.get())
        resumen = database.resumen_caja(desde, hasta)
        self.kpis["ingresos"].configure(text=fmt_dinero(resumen["total"]))
        self.kpis["movimientos"].configure(
            text=logic.formatear_numero(resumen["movimientos"], 0))
        self.kpis["efectivo"].configure(
            text=fmt_dinero(resumen["por_metodo"].get("efectivo", 0)))
        self.kpis["tarjeta"].configure(
            text=fmt_dinero(resumen["por_metodo"].get("tarjeta", 0)))
        movimientos = database.listar_caja(desde=desde, hasta=hasta,
                                           metodo=metodo)
        filas = [(m["id"], [logic.formatear_fecha(m["fecha"]), m["hora"],
                            logic.METODOS_PAGO_ES.get(m["metodo_pago"],
                                                      m["metodo_pago"]),
                            fmt_dinero(m["monto"]),
                            "Pago" if m["origen"] == "pago" else "Venta",
                            m["detalle"] or "—"])
                 for m in movimientos]
        self.tabla.cargar(filas)
        hoy = logic.fecha_hoy()
        cierre = logic.obtener_cierre_caja(hoy)
        resumen_hoy = database.resumen_caja(hoy, hoy)
        efectivo_esperado = resumen_hoy["por_metodo"].get("efectivo", 0)
        if cierre:
            self.lbl_cierre.configure(
                text=(f"Cierre de hoy guardado por {cierre['usuario']} · "
                      f"efectivo esperado {fmt_dinero(cierre['efectivo_esperado'])} · "
                      f"contado {fmt_dinero(cierre['efectivo_contado'])} · "
                      f"diferencia {fmt_diferencia(cierre['diferencia'])}"),
                text_color=C_VERDE if cierre["diferencia"] == 0 else C_AMARILLO)
        else:
            self.lbl_cierre.configure(
                text=(f"Cierre de hoy pendiente · "
                      f"efectivo esperado {fmt_dinero(efectivo_esperado)}"),
                text_color=C_AMARILLO)


# -------------------------------------------------------------- COBRANZA
class PaginaCobranza(ctk.CTkFrame):
    """Cuentas por cobrar: antigüedad por tramos y lista de pagos
    pendientes/vencidos con acciones para confirmarlos."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        cabecera = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                border_width=1, border_color=C_BORDE)
        cabecera.pack(fill="x", padx=16, pady=(14, 10))
        interior = ctk.CTkFrame(cabecera, fg_color="transparent")
        interior.pack(side="left", padx=18, pady=12)
        ctk.CTkLabel(interior, text="Cobranza", font=FONT_TITULO,
                     text_color=C_TEXTO).pack(anchor="w")
        ctk.CTkLabel(interior,
                     text="Antigüedad de cuentas por cobrar y pagos pendientes",
                     text_color=C_SUB, font=FONT_SMALL).pack(anchor="w")

        controles = ctk.CTkFrame(cabecera, fg_color="transparent")
        controles.pack(side="right", padx=14, pady=12)
        fila = ctk.CTkFrame(controles, fg_color="transparent")
        fila.pack()
        self.combo_filtro = ctk.CTkComboBox(fila, font=FONT, width=150,
                                            height=36,
                                            values=["Todo", "Solo vencidos"])
        _estilo_combo(self.combo_filtro)
        self.combo_filtro.set("Todo")
        self.combo_filtro.configure(command=lambda v: self.refrescar())
        self.combo_filtro.pack(side="left", padx=(0, 8))
        self.btn_csv = BotonAccion(fila, "Exportar CSV", icono="📁",
                                   fg_color=C_PANEL2, altura=36,
                                   comando=self.exportar_csv)
        self.btn_csv.pack(side="left")
        self.lbl_contador = ctk.CTkLabel(controles, text="", font=FONT_SMALL,
                                         text_color=C_SUB)
        self.lbl_contador.pack()

        # KPIs de cuentas por cobrar
        caja = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                            border_width=1, border_color=C_BORDE)
        caja.pack(fill="x", padx=16)
        interior_k = ctk.CTkFrame(caja, fg_color="transparent")
        interior_k.pack(fill="x", padx=10, pady=8)
        self.kpis = {}
        for clave, titulo in [("por_cobrar", "Total por cobrar"),
                              ("vencido", "Monto vencido"),
                              ("pendientes", "Pagos pendientes"),
                              ("clientes", "Clientes con deuda")]:
            self.kpis[clave] = self._kpi(interior_k, clave, titulo)

        # Antigüedad por tramos (0-30, 31-60, 61-90 y más de 90 días)
        self.tabla_tramos = TablaProfesional(self,
                                             columnas=["Tramo", "Pagos", "Monto",
                                                       "% del total"],
                                             anchos=[2.0, 0.8, 1.4, 1.2],
                                             scrolleable=False)
        self.tabla_tramos.pack(fill="x", padx=16, pady=(10, 4))

        # Lista de cuentas por cobrar, del más antiguo al más reciente
        self.tabla = TablaProfesional(self,
                                      columnas=["Cliente", "Teléfono", "Fecha",
                                                "Días", "Monto", "Concepto",
                                                "Estado"],
                                      anchos=[1.8, 1.0, 1.0, 0.5, 1.2, 1.6, 0.9],
                                      badge_col=6, acciones=True)
        self.tabla.pack(fill="both", expand=True, padx=16, pady=(4, 14))
        # Acciones por fila: se reutilizan los manejadores de la página
        # 'Pagos' (misma estructura de datos y mismos formularios modales).
        self.tabla.conectar_acciones(self._editar, self._eliminar, self._marcar)
        self.refrescar()

    def _kpi(self, padre, clave, titulo):
        caja = ctk.CTkFrame(padre, fg_color=C_PANEL2, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        caja.pack(side="left", expand=True, fill="x", padx=(0, 8))
        ctk.CTkLabel(caja, text=titulo, font=FONT_SMALL,
                     text_color=C_SUB).pack(padx=14, pady=(10, 0), anchor="w")
        valor = ctk.CTkLabel(caja, text="—", font=FONT_CIFRA,
                             text_color=C_TEXTO, anchor="w")
        valor.pack(padx=14, pady=(2, 10), anchor="w")
        return valor

    def _editar(self, id_pago):
        self.app.paginas["pagos"].editar_id(id_pago)

    def _eliminar(self, id_pago):
        self.app.paginas["pagos"].eliminar_id(id_pago)

    def _marcar(self, id_pago):
        self.app.paginas["pagos"].marcar_pagado(id_pago)
        self.refrescar()  # los KPIs y tramos de cobranza también cambian

    def refrescar(self):
        """Recarga KPIs, tramos de antigüedad y lista de cuentas por cobrar."""
        solo_vencidos = self.combo_filtro.get() == "Solo vencidos"
        datos = logic.antiguedad_cxc()
        self.kpis["por_cobrar"].configure(text=fmt_dinero(datos["total_por_cobrar"]))
        self.kpis["vencido"].configure(text=fmt_dinero(datos["monto_vencido"]))
        self.kpis["pendientes"].configure(
            text=logic.formatear_numero(datos["pagos_pendientes"], 0))
        self.kpis["clientes"].configure(
            text=logic.formatear_numero(datos["clientes_con_deuda"], 0))

        filas_tramos = [(t["etiqueta"], [t["etiqueta"],
                                         logic.formatear_numero(t["pagos"], 0),
                                         fmt_dinero(t["monto"]),
                                         f"{t['porcentaje']:.1f}%"])
                        for t in datos["tramos"]]
        self.tabla_tramos.cargar(filas_tramos)

        filas = []
        for r in logic.listar_cobranza(solo_vencidos=solo_vencidos):
            estado_visible = ESTADOS_TEXTO.get(logic.estado_real(r),
                                               logic.estado_real(r).capitalize())
            filas.append((r["id"], [r["nombre"], r["telefono"] or "—",
                                    logic.formatear_fecha(r["fecha"]),
                                    str(r["dias"]), fmt_dinero(r["monto"]),
                                    r["concepto"], estado_visible]))
        self.tabla.cargar(filas)
        if datos["pagos_vencidos"]:
            self.lbl_contador.configure(
                text=f"{len(filas)} cuenta(s) por cobrar · "
                     f"{datos['pagos_vencidos']} vencida(s)")
        else:
            self.lbl_contador.configure(text=f"{len(filas)} cuenta(s) por cobrar")
        self.app.actualizar_todo()

    def exportar_csv(self):
        try:
            ruta = logic.exportar_cobranza_csv()
        except OSError as e:
            messagebox.showerror("Error de exportación", str(e),
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Éxito", f"Cobranza exportada a:\n{ruta}",
                            parent=self.winfo_toplevel())


# ------------------------------------------------------------------ SIDEBAR
class Sidebar(ctk.CTkFrame):
    """Barra lateral fija: logotipo, perfil del usuario, estado y navegación."""

    def __init__(self, master, app):
        super().__init__(master, width=228, corner_radius=0, fg_color=C_SIDEBAR)
        self.app = app
        self._botones = {}
        self._seleccion = None
        self.pack_propagate(False)

        # ------- Logotipo y nombre de la aplicación
        bloque_logo = ctk.CTkFrame(self, fg_color="transparent")
        bloque_logo.pack(fill="x", padx=16, pady=(20, 0))
        logo = ctk.CTkFrame(bloque_logo, fg_color=C_ACENTO, corner_radius=12,
                            width=46, height=46)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="CP", font=("Segoe UI", 15, "bold"),
                     text_color="#FFFFFF").pack(expand=True)
        texto_logo = ctk.CTkFrame(bloque_logo, fg_color="transparent")
        texto_logo.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(texto_logo, text="Control de", font=("Segoe UI", 13, "bold"),
                     text_color=C_TEXTO, anchor="w").pack()
        ctk.CTkLabel(texto_logo, text="Clientes y Pagos",
                     font=("Segoe UI", 13, "bold"),
                     text_color=C_TEXTO, anchor="w").pack()
        self._empresa_lbl = ctk.CTkLabel(self, text="", font=FONT_SMALL,
                                         text_color=C_SUB, anchor="w")
        self._empresa_lbl.pack(fill="x", padx=16, pady=(2, 0))

        # ------- Perfil del usuario
        perfil = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                              border_width=1, border_color=C_BORDE)
        perfil.pack(fill="x", padx=14, pady=(14, 0))
        interior = ctk.CTkFrame(perfil, fg_color="transparent")
        interior.pack(fill="x", padx=12, pady=12)
        avatar = ctk.CTkFrame(interior, fg_color=C_CARD2, corner_radius=24,
                              width=44, height=44)
        avatar.pack(side="left")
        avatar.pack_propagate(False)
        self._avatar_lbl = ctk.CTkLabel(avatar, text="•", font=("Segoe UI", 13, "bold"),
                                        text_color="#FFFFFF")
        self._avatar_lbl.pack(expand=True)
        datos = ctk.CTkFrame(interior, fg_color="transparent")
        datos.pack(side="left", padx=(10, 0))
        self._usuario_lbl = ctk.CTkLabel(datos, text="", font=FONT_MED,
                                         text_color=C_TEXTO, anchor="w")
        self._usuario_lbl.pack(anchor="w")
        self._cuenta_lbl = ctk.CTkLabel(datos, text="", font=FONT_SMALL,
                                        text_color=C_SUB, anchor="w")
        self._cuenta_lbl.pack(anchor="w")

        # ------- Indicador de estado
        estado = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                              border_width=1, border_color=C_BORDE)
        estado.pack(fill="x", padx=14, pady=(10, 0))
        interior_est = ctk.CTkFrame(estado, fg_color="transparent")
        interior_est.pack(fill="x", padx=12, pady=10)
        punto = ctk.CTkFrame(interior_est, fg_color=C_VERDE, corner_radius=8,
                             width=10, height=10)
        punto.pack(side="left")
        punto.pack_propagate(False)
        ctk.CTkLabel(interior_est, text="Sistema activo", font=FONT_SMALL,
                     text_color=C_TEXTO).pack(side="left", padx=(8, 0))
        self.lbl_estadisticas = ctk.CTkLabel(interior_est, text="", font=FONT_SMALL,
                                             text_color=C_SUB)
        self.lbl_estadisticas.pack(side="right")

        # ------- Búsqueda global (clientes y pagos)
        caja_busqueda = ctk.CTkFrame(self, fg_color=C_PANEL, corner_radius=12,
                                     border_width=1, border_color=C_BORDE)
        caja_busqueda.pack(fill="x", padx=14, pady=(10, 0))
        interior_b = ctk.CTkFrame(caja_busqueda, fg_color="transparent")
        interior_b.pack(fill="x", padx=10, pady=10)
        self.entrada_busqueda = ctk.CTkEntry(
            interior_b, placeholder_text="Buscar clientes o pagos…",
            height=34, font=FONT_SMALL)
        self.entrada_busqueda.pack(fill="x")
        self.entrada_busqueda.bind("<Return>", lambda e: self.app.buscar_global())
        self.btn_buscar = BotonAccion(interior_b, "Buscar", icono="🔍",
                                      fg_color=C_PANEL2, altura=34,
                                      comando=self.app.buscar_global)
        self.btn_buscar.pack(fill="x", pady=(8, 0))

        # ------- Navegación
        self._nav = ctk.CTkFrame(self, fg_color="transparent")
        self._nav.pack(fill="both", expand=True, padx=14, pady=(12, 0))
        secciones = [
            ("dashboard", "Dashboard"),
            ("clientes", "Clientes"),
            ("pagos", "Pagos"),
            ("historial", "Historial de pagos"),
            ("cobranza", "Cobranza"),
            ("inventario", "Inventario"),
            ("pos", "Punto de Venta"),
            ("ventas", "Ventas"),
            ("caja", "Caja"),
            ("reportes", "Reportes"),
            ("configuracion", "Configuración"),
        ]
        for clave, texto in secciones:
            btn = self._boton_nav(clave, texto)
            btn.pack(fill="x", pady=3)
            self._botones[clave] = btn

        # ------- Pie
        self._version_lbl = ctk.CTkLabel(self, text="v2.0 · Interfaz profesional",
                                         font=FONT_SMALL, text_color=C_SUB)
        self._version_lbl.pack(padx=14, pady=(0, 16), anchor="w")

        self.actualizar_identidad()

    def _boton_nav(self, clave, texto):
        btn = ctk.CTkFrame(self._nav, fg_color="transparent", corner_radius=10,
                           height=42)
        btn._base = "transparent"
        interior = ctk.CTkFrame(btn, fg_color="transparent")
        interior.pack(fill="both", expand=True)
        ctk.CTkLabel(interior, text=ICONOS_NAV.get(clave, "•"),
                     font=FONT_ICONO, text_color=C_SUB).pack(side="left", padx=(14, 0))
        ctk.CTkLabel(interior, text=texto, font=FONT, text_color=C_TEXTO,
                     anchor="w").pack(side="left", padx=(10, 0), fill="x")
        for widget in (btn, interior, *interior.winfo_children()):
            widget.bind("<Button-1>", lambda e, k=clave: self.app.mostrar(k))
        btn.bind("<Enter>", lambda e, b=btn: self._hover(b))
        btn.bind("<Leave>", lambda e, b=btn: self._fin_hover(b))
        return btn

    def _hover(self, btn):
        if self._seleccion is not btn:
            animar_fondo(btn, btn._base, "#20304E", 3, 18)

    def _fin_hover(self, btn):
        if self._seleccion is not btn:
            animar_fondo(btn, "#20304E", btn._base, 3, 18)

    def seleccionar(self, clave):
        """Resalta la sección activa y restaura el resto."""
        for k, btn in self._botones.items():
            if k == clave:
                self._seleccion = btn
                btn.configure(fg_color=C_SELECCION)
                btn._base = C_SELECCION
            else:
                btn.configure(fg_color="transparent")
                btn._base = "transparent"

    def actualizar_identidad(self):
        """Recarga empresa y usuario desde la base de datos."""
        identidad = logic.obtener_identidad()
        self._empresa_lbl.configure(text=identidad["empresa"])
        self._usuario_lbl.configure(text=identidad["usuario"])
        self._cuenta_lbl.configure(text="Cuenta · Administrador")
        self._avatar_lbl.configure(text=iniciales(identidad["usuario"]))
        resumen = database.resumen_actual()
        self.lbl_estadisticas.configure(text=f"{resumen['total_clientes']} clientes")

    def refrescar_estadisticas(self):
        """Actualiza el contador de clientes del indicador de estado."""
        resumen = database.resumen_actual()
        self.lbl_estadisticas.configure(text=f"{resumen['total_clientes']} clientes")


class VentanaResultados(ctk.CTkToplevel):
    """Resultados de una búsqueda global: clientes y pagos coincidentes.
    Al hacer clic en un resultado se navega a la sección correspondiente."""

    def __init__(self, app, query, clientes, pagos):
        super().__init__(app)
        self.app = app
        self.title(f"Búsqueda: '{query}'")
        self.configure(fg_color=C_FONDO)
        self.resizable(False, False)
        self.transient(app)
        self.attributes("-topmost", True)
        self.geometry(f"540x480+{app.winfo_rootx() + 80}+{app.winfo_rooty() + 40}")
        try:
            self.grab_set()
        except tk.TclError:
            pass
        ctk.CTkLabel(self, text=f"{len(clientes) + len(pagos)} resultado(s)",
                     font=FONT_MED, text_color=C_TEXTO).pack(pady=(16, 2))
        caja = ctk.CTkScrollableFrame(self, fg_color="transparent")
        caja.pack(fill="both", expand=True, padx=18, pady=(6, 16))
        if not clientes and not pagos:
            ctk.CTkLabel(caja, text="Sin resultados para tu búsqueda.",
                         text_color=C_SUB, font=FONT).pack(pady=12)
            return
        for cli in clientes:
            detalle = (f"{cli['telefono'] or 'sin teléfono'}  ·  "
                       f"registrado el "
                       f"{logic.formatear_fecha(cli['fecha_registro'])}")
            self._fila(caja, "👥", cli["nombre"], detalle,
                       lambda c=cli: self._ir_cliente(c))
        for pag in pagos:
            estado = logic.estado_real(pag)
            detalle = (f"{logic.formatear_fecha(pag['fecha'])}  ·  "
                       f"{fmt_dinero(pag['monto'])}  ·  "
                       f"{ESTADOS_TEXTO.get(estado, estado.capitalize())}")
            self._fila(caja, "💳", pag["nombre"], detalle,
                       lambda p=pag: self._ir_pago(p))

    def _fila(self, caja, icono, titulo, detalle, comando):
        fila = ctk.CTkFrame(caja, fg_color=C_PANEL, corner_radius=10,
                            border_width=1, border_color=C_BORDE)
        fila.pack(fill="x", pady=4)
        ctk.CTkLabel(fila, text=icono, font=FONT_ICONO).pack(
            side="left", padx=(12, 0), pady=10)
        interior = ctk.CTkFrame(fila, fg_color="transparent")
        interior.pack(side="left", padx=8)
        ctk.CTkLabel(interior, text=titulo, text_color=C_TEXTO,
                     font=FONT_MED, anchor="w").pack(fill="x")
        ctk.CTkLabel(interior, text=detalle, text_color=C_SUB,
                     font=FONT_SMALL, anchor="w").pack(fill="x")
        fila.bind("<Button-1>", lambda e: comando())
        fila.bind("<Enter>", lambda e: fila.configure(fg_color=C_CARD2))
        fila.bind("<Leave>", lambda e: fila.configure(fg_color=C_PANEL))

    def _ir_cliente(self, cliente):
        self.destroy()
        pagina = self.app.paginas["clientes"]
        pagina.busqueda.delete(0, tk.END)
        pagina.busqueda.insert(0, cliente["nombre"])
        self.app.mostrar("clientes")

    def _ir_pago(self, pago):
        estado = logic.estado_real(pago)
        self.destroy()
        self.app.mostrar("historial")
        messagebox.showinfo(
            "Pago encontrado",
            f"{pago['nombre']}\nFecha: {logic.formatear_fecha(pago['fecha'])}\n"
            f"Monto: {fmt_dinero(pago['monto'])}\n"
            f"Concepto: {pago['concepto']}\n"
            f"Estado: {ESTADOS_TEXTO.get(estado, estado.capitalize())}\n\n"
            "Aquí puedes editarlo, confirmarlo o borrarlo con los "
            "botones de la fila.",
            parent=self.app)

    def destroy(self):
        # Liberar el grab antes de cerrar para no bloquear la ventana principal
        try:
            self.grab_release()
        except tk.TclError:
            pass
        super().destroy()


# ------------------------------------------------------- APLICACIÓN PRINCIPAL
class App(ctk.CTk):
    """Ventana principal: barra lateral + panel de contenido con las 6 secciones."""

    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")  # tema oscuro profesional fijo
        self.title("Control de Clientes y Pagos")
        self.geometry("1240x760")
        self.minsize(1020, 660)
        self.configure(fg_color=C_FONDO)

        self.sidebar = Sidebar(self, self)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.configure(width=228)  # ancho fijo del menú lateral
        self.contenido = ctk.CTkFrame(self, fg_color="transparent")
        self.contenido.pack(side="left", fill="both", expand=True)

        self.paginas = {}
        self.paginas["dashboard"] = PaginaInicio(self.contenido, self)
        self.paginas["clientes"] = PaginaClientes(self.contenido, self)
        self.paginas["pagos"] = PaginaPagos(self.contenido, self)
        self.paginas["historial"] = PaginaHistorial(self.contenido, self)
        self.paginas["cobranza"] = PaginaCobranza(self.contenido, self)
        self.paginas["inventario"] = PaginaInventario(self.contenido, self)
        self.paginas["pos"] = PaginaPOS(self.contenido, self)
        self.paginas["ventas"] = PaginaVentas(self.contenido, self)
        self.paginas["caja"] = PaginaCaja(self.contenido, self)
        self.paginas["reportes"] = PaginaReportes(self.contenido, self)
        self.paginas["configuracion"] = PaginaConfiguracion(self.contenido, self)

        self.mostrar("dashboard")

    def mostrar(self, destino):
        for clave, pagina in self.paginas.items():
            pagina.pack_forget()
        self.paginas[destino].pack(fill="both", expand=True)
        self.sidebar.seleccionar(destino)
        if destino == "dashboard":
            self.paginas["dashboard"].actualizar()
        elif destino == "clientes":
            self.paginas["clientes"].refrescar()
        elif destino == "pagos":
            self.paginas["pagos"].refrescar()
        elif destino == "historial":
            self.paginas["historial"].refrescar()
        elif destino == "cobranza":
            self.paginas["cobranza"].refrescar()
        elif destino == "inventario":
            self.paginas["inventario"].refrescar()
        elif destino == "pos":
            self.paginas["pos"].refrescar()
        elif destino == "ventas":
            self.paginas["ventas"].refrescar()
        elif destino == "caja":
            self.paginas["caja"].refrescar()
        elif destino == "reportes":
            self.paginas["reportes"].refrescar()
        # Configuración se recarga al entrar (identidad puede haber cambiado)
        elif destino == "configuracion":
            self.paginas["configuracion"]._cargar_valores()

    def actualizar_todo(self):
        """Refresco global: sidebar y dashboard (si están visibles)."""
        self.sidebar.refrescar_estadisticas()
        try:
            if self.paginas["dashboard"].winfo_exists() and \
                    self.paginas["dashboard"].winfo_ismapped():
                self.paginas["dashboard"].actualizar()
        except tk.TclError:
            pass

    def refrescar_sidebar(self):
        self.sidebar.actualizar_identidad()

    def generar_reporte_dashboard(self):
        """El botón 'Generar reporte' del dashboard crea un informe real."""
        pagina = self.paginas["dashboard"]
        meses = int(pagina.combo_meses.get().split()[0])
        try:
            informe = logic.generar_informe(*logic.rango_defecto(meses))
        except (OSError, database.DatabaseError, logic.ValidationError) as e:
            messagebox.showerror("Error", str(e), parent=self)
            return
        p = informe["periodo"]
        messagebox.showinfo(
            "Reporte del período",
            f"Período: {informe['desde']} → {informe['hasta']}\n\n"
            f"Clientes registrados: {informe['resumen']['total_clientes']}\n"
            f"Pagos del período: {p['n_pagados'] + p['n_pendientes'] + p['n_vencidos']}\n"
            f"Total recibido: {fmt_dinero(p['total_pagados'])}\n"
            f"Pendiente por cobrar: {fmt_dinero(p['total_pendientes'])}\n"
            f"Ventas del período: {informe['ventas']['n_ventas']} · "
            f"{fmt_dinero(informe['ventas']['ingresos'])}\n\n"
            "Puedes exportarlo en CSV o TXT desde la sección 'Reportes'.",
            parent=self)

    def buscar_global(self):
        """Busca en toda la base de datos: clientes y pagos, y navega al resultado."""
        query = self.sidebar.entrada_busqueda.get().strip()
        if not query:
            messagebox.showinfo("Búsqueda global",
                                "Escribe un nombre, teléfono o concepto para buscar.",
                                parent=self)
            return
        clientes = database.buscar_clientes(query)
        q = query.lower()
        pagos = [p for p in database.listar_pagos()
                 if q in p["nombre"].lower() or q in p["concepto"].lower()]
        VentanaResultados(self, query, clientes, pagos)