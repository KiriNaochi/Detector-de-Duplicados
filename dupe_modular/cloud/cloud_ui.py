import tkinter as tk
from tkinter import ttk, messagebox
from auth.local_auth import get_auth_data
from database.connection import get_db
from utils.ui import center_window


def show_nube(parent):
    win = tk.Toplevel(parent)
    win.title("Guardado en la nube")
    win.resizable(False, False)
    center_window(win, 500, 400)

    auth = get_auth_data()
    if not auth:
        messagebox.showerror(
            "Error",
            "No hay una sesión activa."
        )
        win.destroy()
        return

    user_id = auth.get("user_id")

    frame = ttk.Frame(win, padding=20)
    frame.pack(expand=True, fill="both")

    ttk.Label(
        frame,
        text="Guardado en la nube",
        font=("Segoe UI", 14, "bold")
    ).pack(pady=10)

    status_label = ttk.Label(frame, text="Verificando suscripción...")
    status_label.pack(pady=10)

    def check_subscription():
        try:
            db = get_db()
            cursor = db.cursor()

            cursor.execute("""
                SELECT is_active
                FROM licencias
                WHERE usuario_id = %s
            """, (user_id,))

            row = cursor.fetchone()
            if not row or not row[0]:
                status_label.config(
                    text="No tienes una suscripción activa."
                )
                return

            status_label.config(
                text="Suscripción activa. Puedes usar la nube."
            )

        except Exception as e:
            status_label.config(
                text=f"Error al verificar suscripción:\n{e}"
            )

    ttk.Button(
        frame,
        text="Verificar suscripción",
        command=check_subscription
    ).pack(pady=10)

    ttk.Separator(frame).pack(fill="x", pady=15)

    ttk.Label(
        frame,
        text=(
            "Esta funcionalidad permite guardar archivos\n"
            "de forma segura en la nube.\n\n"
            "Disponible solo para usuarios con licencia activa."
        ),
        justify="center"
    ).pack(pady=10)

    ttk.Button(
        frame,
        text="Cerrar",
        command=win.destroy
    ).pack(pady=20)
