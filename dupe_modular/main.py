import tkinter as tk
import os
import json
from tkinter import messagebox
from auth.local_auth import is_authenticated, get_auth_data, clear_auth
from auth.license import validate_license_on_start
from Pil import ImageHash
from gui.main_app import MainApp

def run():
    if is_authenticated():
        auth = get_auth_data()
        user_id = auth.get("user_id")

        if validate_license_on_start(user_id):
            ImageHash.MainApp()
        else:
            clear_auth()
            messagebox.showerror(
                "Licencia expirada",
                "Tu licencia ha expirado o no es válida.\n"
                "Debes iniciar sesión nuevamente."
            )
            tmp = tk.Tk()
            tmp.withdraw()
            tmp.destroy()
            ImageHash.LoginWindow()
    else:
        ImageHash.LoginWindow()

if __name__ == "__main__":
    run()
