"""
Punto de entrada de la aplicación:
Control de Clientes y Pagos (Windows 11, CustomTkinter + SQLite).
"""
import customtkinter as ctk

import database
import ui


def main():
    # Crear la base de datos si no existe
    try:
        database.inicializar_bd()
    except database.DatabaseError as e:
        from tkinter import messagebox
        import sys
        messagebox.showerror("Error de base de datos", str(e))
        sys.exit(1)

    ctk.set_appearance_mode("system")   # adapta el tema al de Windows 11
    ctk.set_default_color_theme("blue")

    app = ui.App()
    try:
        app.mainloop()
    except Exception as e:  # error inesperado: se informa al usuario
        from tkinter import messagebox
        messagebox.showerror("Error inesperado", f"Ocurrió un error:\n{e}")
        raise


if __name__ == "__main__":
    main()