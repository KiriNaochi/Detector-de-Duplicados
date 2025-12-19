import tkinter as tk
from tkinter import messagebox
import webbrowser
import bcrypt
import datetime
import platform
import json
import os

from database.connection import get_db
from utils import center_window
from auth.local_auth import save_auth

AUTH_FILE = "auth.json"

class LoginWindow:
    def __init__(self, on_success):
        self.on_success = on_success

        self.root = tk.Tk()
        self.root.title("Login")
        center_window(self.root, 900, 600)
        self.root.configure(bg="#EAF0F7")

        container = tk.Frame(self.root, bg="white")
        container.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(container, text="Iniciar Sesión",
                 font=("Arial", 24, "bold"),
                 bg="white").pack(pady=20)

        tk.Label(container, text="Usuario", bg="white").pack()
        self.entry_user = tk.Entry(container, width=30)
        self.entry_user.pack(pady=5)

        tk.Label(container, text="Contraseña", bg="white").pack()
        self.entry_pass = tk.Entry(container, show="*", width=30)
        self.entry_pass.pack(pady=5)

        tk.Button(
            container,
            text="Iniciar sesión",
            command=self.login,
            bg="#6CB4EE",
            fg="white",
            width=20
        ).pack(pady=20)

        lbl = tk.Label(
            container,
            text="¿No tienes cuenta? Registrarte",
            fg="#1D5D9B",
            bg="white",
            cursor="hand2"
        )
        lbl.pack()
        lbl.bind("<Button-1>", lambda e: webbrowser.open("https://horizontech.cl/register.php"))

        self.root.mainloop()

    def login(self):
        user = self.entry_user.get()
        password = self.entry_pass.get()

        if not user or not password:
            messagebox.showwarning("Error", "Complete todos los campos")
            return

        try:
            db = get_db()
            cursor = db.cursor()

            cursor.execute("""
                SELECT u.id, u.password
                FROM usuarios u
                WHERE usuario = %s
            """, (user,))

            result = cursor.fetchone()
            if not result:
                messagebox.showerror("Error", "Usuario o contraseña incorrectos")
                return

            user_id, stored_pass = result

            if stored_pass.startswith("$2y$"):
                stored_pass = "$2b$" + stored_pass[4:]

            if not bcrypt.checkpw(password.encode(), stored_pass.encode()):
                messagebox.showerror("Error", "Usuario o contraseña incorrectos")
                return

            save_auth(user_id, user)
            self.root.destroy()
            self.on_success()

        except Exception as e:
            messagebox.showerror("Error", str(e))
