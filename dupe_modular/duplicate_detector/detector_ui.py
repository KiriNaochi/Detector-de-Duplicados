import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

from duplicate_detector.scanner import FileScanner
from duplicate_detector.finder import DuplicateFinder
from utils.files import human_size, open_file


def show_inicio(parent):
    win = tk.Toplevel(parent)
    win.title("Detector de archivos duplicados")
    win.geometry("800x600")

    file_queue = queue.Queue()
    finder = DuplicateFinder()
    scanner = None

    # UI
    top_frame = ttk.Frame(win, padding=10)
    top_frame.pack(fill="x")

    folder_var = tk.StringVar()

    ttk.Label(top_frame, text="Carpeta a analizar:").pack(anchor="w")
    folder_entry = ttk.Entry(top_frame, textvariable=folder_var)
    folder_entry.pack(fill="x", pady=5)

    def browse():
        folder = filedialog.askdirectory()
        if folder:
            folder_var.set(folder)

    ttk.Button(top_frame, text="Seleccionar carpeta", command=browse).pack(pady=5)

    progress = ttk.Progressbar(win, mode="indeterminate")
    progress.pack(fill="x", padx=10, pady=10)

    output = scrolledtext.ScrolledText(win)
    output.pack(expand=True, fill="both", padx=10, pady=10)

    def start_scan():
        nonlocal scanner
        folder = folder_var.get()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Advertencia", "Selecciona una carpeta válida.")
            return

        output.delete("1.0", tk.END)
        progress.start()

        scanner = FileScanner(folder, file_queue)
        scanner.start()

        threading.Thread(target=process_files, daemon=True).start()

    def process_files():
        while scanner.is_alive() or not file_queue.empty():
            try:
                path = file_queue.get(timeout=0.2)
                finder.add_file(path)
            except queue.Empty:
                continue

        progress.stop()
        show_results()

    def show_results():
        output.insert(tk.END, "=== RESULTADOS ===\n\n")
        duplicates = finder.get_duplicates()

        for key, groups in duplicates.items():
            output.insert(tk.END, f"\n--- Duplicados por {key.upper()} ---\n")
            for group in groups:
                output.insert(tk.END, "\n")
                for f in group:
                    size = os.path.getsize(f)
                    output.insert(
                        tk.END,
                        f"{f} ({human_size(size)})\n"
                    )

    ttk.Button(win, text="Iniciar análisis", command=start_scan).pack(pady=10)
