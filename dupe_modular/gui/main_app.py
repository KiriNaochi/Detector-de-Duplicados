import tkinter as tk
from tkinter import ttk, messagebox

from auth.local_auth import clear_auth
from duplicate_detector.detector_ui import show_inicio
from cloud.cloud_ui import show_nube
from utils.ui import center_window


class MainApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Detector de Duplicados")
        self.root.resizable(True, True)
        center_window(self.root, 900, 600)

        self.build_menu()
        self.build_ui()

        self.root.mainloop()

    def build_menu(self):
        menubar = tk.Menu(self.root)

        archivo_menu = tk.Menu(menubar, tearoff=0)
        archivo_menu.add_command(
            label="Cerrar sesión",
            command=self.logout
        )
        archivo_menu.add_separator()
        archivo_menu.add_command(
            label="Salir",
            command=self.root.quit
        )

        menubar.add_cascade(label="Archivo", menu=archivo_menu)
        self.root.config(menu=menubar)

    def build_ui(self):
        frame = ttk.Frame(self.root, padding=20)
        frame.pack(expand=True, fill="both")

        ttk.Label(
            frame,
            text="Seleccione una opción",
            font=("Segoe UI", 14, "bold")
        ).pack(pady=20)

        ttk.Button(
            frame,
            text="Detectar archivos duplicados",
            command=lambda: show_inicio(self.root)
        ).pack(fill="x", pady=10)

        ttk.Button(
            frame,
            text="☁️ Guardado en la nube",
            command=lambda: show_nube(self.root)
        ).pack(fill="x", pady=10)

    def logout(self):
        if messagebox.askyesno(
            "Cerrar sesión",
            "¿Deseas cerrar sesión?"
        ):
            clear_auth()
            self.root.destroy()
            from gui.login import LoginWindow
            LoginWindow()
