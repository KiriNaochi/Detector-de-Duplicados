import os
import sys
import math
import subprocess
from tkinter import messagebox

def human_size(bytesize):
    if bytesize == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = int(math.floor(math.log(bytesize, 1024))) if bytesize > 0 else 0
    p = math.pow(1024, i)
    s = round(bytesize / p, 2)
    return f"{s} {units[i]}"

def open_file(path):
    try:
        if sys.platform.startswith('darwin'):
            subprocess.call(('open', path))
        elif os.name == 'nt':
            os.startfile(path)
        elif os.name == 'posix':
            subprocess.call(('xdg-open', path))
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo abrir el archivo:\n{e}")
