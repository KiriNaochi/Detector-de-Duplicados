import os
import sys
import threading
import queue
import hashlib
import math
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk, ExifTags
from dotenv import load_dotenv
from database.connection import get_db
import numpy as np
import subprocess
import webbrowser
import platform
import datetime
import json
import mimetypes
import tempfile
import bcrypt

# ----------------------------- Utilidades (globales) ----------------------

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

# ----------------------------- Código existente (login / licencias) ----------------------

def center_window(window, width, height):
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()

    x = int((screen_width - width) / 2)
    y = int((screen_height - height) / 2)

    window.geometry(f"{width}x{height}+{x}+{y}")

# ---------------------- Gestión de autenticación local ----------------------

AUTH_FILE = "auth.json"

def save_auth(user_id, username):
    data = {
        "authenticated": True,
        "user_id": user_id,
        "username": username
    }
    with open(AUTH_FILE, "w") as f:
        json.dump(data, f)

def is_authenticated():
    if os.path.exists(AUTH_FILE):
        with open(AUTH_FILE, "r") as f:
            data = json.load(f)
            return data.get("authenticated", False)
    return False

# ---------------------- Conexión a MySQL ----------------------

connect_db = get_db

def validate_license_on_start(user_id):
    """Valida si la licencia del usuario sigue activa al abrir la app."""
    try:
        db = connect_db()
        cursor = db.cursor()

        cursor.execute("""
            SELECT l.is_active, l.expiry_date
            FROM licencias l
            JOIN usuarios u ON u.id = l.usuario_id
            WHERE u.id = %s
        """, (user_id,))

        row = cursor.fetchone()
        if not row:
            return False   # No tiene licencia o no existe

        is_active, expiry_date = row

        # Si la licencia está marcada como inactiva → inválida
        if not is_active:
            return False

        # Validar expiración
        today = datetime.date.today()

        if expiry_date is not None:
            if isinstance(expiry_date, str):
                expiry_date = datetime.datetime.strptime(expiry_date, "%Y-%m-%d").date()

            if expiry_date < today:
                # Desactivar automáticamente si ya expiró
                cursor.execute("""
                    UPDATE licencias l
                    JOIN usuarios u ON u.id = l.usuario_id
                    SET l.is_active = 0
                    WHERE u.id = %s
                """, (user_id,))
                db.commit()
                return False

        return True

    except Exception as e:
        print("Error en validate_license_on_start:", e)
        return False

# ---------------------- Login ----------------------
root = tk.Tk()
root.withdraw()
root.destroy()

class LoginWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Login")
        center_window(self.root, 900, 600)
        self.root.configure(bg="#EAF0F7")  # Fondo suave

        # --------- FRAME CENTRADO -----------
        container = tk.Frame(self.root, bg="white", bd=0, highlightthickness=0)
        container.place(relx=0.5, rely=0.5, anchor="center")

        # --------- TÍTULO ----------- 
        tk.Label(container, text="Iniciar Sesión", 
                 font=("Arial", 24, "bold"), 
                 bg="white").pack(pady=20)

        # --------- CAMPO USUARIO ----------- 
        tk.Label(container, text="Usuario:", font=("Arial", 12), bg="white").pack()
        self.entry_user = tk.Entry(container, font=("Arial", 12), width=30)
        self.entry_user.pack(pady=5)

        # --------- CAMPO CONTRASEÑA ----------- 
        tk.Label(container, text="Contraseña:", font=("Arial", 12), bg="white").pack()
        self.entry_pass = tk.Entry(container, show="*", font=("Arial", 12), width=30)
        self.entry_pass.pack(pady=5)

        # --------- BOTÓN INICIAR SESIÓN ----------- 
        login_button = tk.Button(container, 
                                 text="Iniciar sesión",
                                 command=self.login,
                                 font=("Arial", 12, "bold"),
                                 bg="#6CB4EE",
                                 fg="white",
                                 width=20,
                                 height=1,
                                 activebackground="#5AA8E0",
                                 cursor="hand2")
        login_button.pack(pady=20)

        # --------- TEXTO “REGISTRARTE” ----------- 
        register_label = tk.Label(
            container,
            text="¿No tienes cuenta? Registrarte",
            font=("Arial", 11, "underline"),
            fg="#1D5D9B",
            bg="white",
            cursor="hand2"
        )
        register_label.pack(pady=10)

        register_label.bind("<Button-1>", lambda e: webbrowser.open("https://horizontech.cl/login.php"))

        self.root.mainloop()

    # ----------- LÓGICA DE LOGIN -----------
    def login(self):
        user = self.entry_user.get()
        password = self.entry_pass.get()

        if not user or not password:
            messagebox.showwarning("Error", "Complete todos los campos")
            return

        try:
            db = connect_db()
            cursor = db.cursor()

            # 1) Obtener usuario y su licencia registrada en la tabla usuarios
            cursor.execute("""
                SELECT u.id, u.password, l.license_key, u.nombre_equipo
                FROM usuarios u
                JOIN licencias l ON u.id = l.usuario_id
                WHERE usuario = %s
            """, (user,))
            result = cursor.fetchone()

            if not result:
                messagebox.showerror("Error", "Usuario, contraseña o licencia no encontradas")
                return

            user_id, stored_pass, user_licencia, nombre_equipo = result

            # Normalizar hash si viene de PHP ($2y$)
            if stored_pass.startswith("$2y$"):
                stored_pass = "$2b$" + stored_pass[4:]

            # Verificar contraseña
            password_valid = bcrypt.checkpw(
                password.encode("utf-8"),
                stored_pass.encode("utf-8")
            )

            # 2) Validar contraseña
            if not password_valid:
                messagebox.showerror("Error", "Usuario o contraseña incorrectos")
                return

            # 3) Validar que el usuario tenga una licencia asignada
            if not user_licencia:
                messagebox.showerror("Licencia requerida", "No se encontró una licencia asociada a este usuario. Contacte a soporte.")
                return

            # 4) Buscar la licencia en la tabla licencias
            cursor.execute("""
                SELECT license_key, is_active, expiry_date, tipo
                FROM licencias
                WHERE license_key = %s
            """, (user_licencia,))
            lic_row = cursor.fetchone()

            if not lic_row:
                messagebox.showerror("Licencia inválida", "La licencia asociada no existe. Contacte a soporte.")
                return

            license_key, is_active, expiry_date, tipo = lic_row

            # 5) Validar estado activo
            if is_active is None or int(is_active) == 0:
                messagebox.showerror("Licencia inactiva", "La licencia asociada a este usuario está desactivada. Contacte a soporte.")
                return

            # 6) Validar expiración (expiry_date puede ser None -> licencia de por vida)
            today = datetime.date.today()
            if expiry_date is not None:
                # expiry_date viene como datetime.date (si el conector lo parsea) o como string -> manejar ambas
                if isinstance(expiry_date, str):
                    try:
                        expiry_dt = datetime.datetime.strptime(expiry_date, "%Y-%m-%d").date()
                    except Exception:
                        # intento alternativo: si el driver devuelve datetime
                        expiry_dt = expiry_date
                else:
                    expiry_dt = expiry_date

                if expiry_dt < today:
                    messagebox.showerror("Licencia expirada", f"La licencia ({license_key}) expiró el {expiry_dt}. Contacte a soporte.")
                    return

            # 7) Validación por equipo (nombre_equipo en usuarios)
            equipo_actual = platform.node()

            if nombre_equipo is None or nombre_equipo == "":
                # Primera vez: registrar equipo asociado al usuario
                cursor.execute("""
                    UPDATE usuarios
                    SET nombre_equipo = %s
                    WHERE id = %s
                """, (equipo_actual, user_id))
                db.commit()
            else:
                if nombre_equipo != equipo_actual:
                    messagebox.showerror(
                        "Licencia en uso",
                        f"Esta licencia ya está registrada en otro equipo:\n\n"
                        f"{nombre_equipo}\n\n"
                        "Contacte a soporte si cambió de equipo."
                    )
                    return

            # Todo validado -> guardar sesión local y abrir app
            save_auth(user_id, user)
            messagebox.showinfo("Éxito", f"Inicio de sesión exitoso. Licencia: {license_key} ({tipo if tipo else 'sin tipo'})")
            self.root.destroy()
            MainApp()

        except Exception as e:
            messagebox.showerror("Error de conexión", str(e))

# ---------------------- Interfaz principal ----------------------

class MainApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Panel Principal")
        center_window(self.root, 900, 600)

        # read user_id from auth.json
        self.user_id = None
        try:
            if os.path.exists(AUTH_FILE):
                with open(AUTH_FILE, "r") as f:
                    data = json.load(f)
                    self.user_id = data.get("user_id")
        except Exception:
            self.user_id = None

        # Marco lateral
        self.side_menu = tk.Frame(self.root, width=200, bg="#6791A8")
        self.side_menu.pack(side="left", fill="y")

        # Panel central
        self.main_content = tk.Frame(self.root, bg="#f1f1f1")
        self.main_content.pack(side="right", fill="both", expand=True)

        # Botones del menú
        tk.Button(self.side_menu, bg="#6791A8" , text="Analizar Duplicados", command=self.show_inicio, width=20).pack(pady=5)
        tk.Button(self.side_menu, bg="#6791A8" , text="Guardar en la Nube", command=self.show_nube, width=20).pack(pady=5)        
        tk.Button(self.side_menu, bg="#6791A8" , text="Ayuda", command=self.show_help, width=20).pack(pady=5)

        self.show_inicio()

        self.root.mainloop()

    def clear_main(self):
        for widget in self.main_content.winfo_children():
            widget.destroy()

    def show_inicio(self):
        """
        Integración del detector dentro de show_inicio().
        (Se mantiene exactamente como antes)
        """
        self.clear_main()

        title = tk.Label(self.main_content, text="Deteccion de Duplicados", font=("Arial", 20))
        title.pack(pady=10)

        # ----------------------- Preparar carpeta salida y log persistente -----------------------
        carpeta_salida = os.path.join(os.path.expanduser("~"), "Desktop", "txts")
        os.makedirs(carpeta_salida, exist_ok=True)
        historial_path = os.path.join(carpeta_salida, "historial_acciones.txt")

        def prepend_to_history(text):
            """Prepend text (with timestamp header) to historial file so newest entries are arriba."""
            header = f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]\n"
            full = header + text + "\n" + ("-"*60) + "\n"
            try:
                if os.path.exists(historial_path):
                    with open(historial_path, "r", encoding="utf-8") as f:
                        old = f.read()
                else:
                    old = ""
                with open(historial_path, "w", encoding="utf-8") as f:
                    f.write(full + old)
            except Exception as e:
                # si falla escritura, mostrar en GUI por si acaso
                messagebox.showwarning("Warning", f"Error escribiendo historial: {e}")

        # ----------------------- Clases y utilidades locales (mejoradas) -----------------------
        class HasherLocal:
            def __init__(self, algo='sha256'):
                # usar un algoritmo seguro y explícito
                self.algo = algo

            def file_hash(self, path, block_size=65536):
                try:
                    h = hashlib.new(self.algo)
                except Exception:
                    h = hashlib.sha256()
                try:
                    with open(path, 'rb') as f:
                        for block in iter(lambda: f.read(block_size), b''):
                            h.update(block)
                    return h.hexdigest()
                except Exception:
                    return None

        class VisualHasherLocal:
            def __init__(self, hash_size=8):
                self.hash_size = hash_size
            def average_hash(self, path):
                try:
                    img = Image.open(path).convert('L')
                    img = img.resize((self.hash_size, self.hash_size), Image.Resampling.LANCZOS)
                    arr = np.array(img)
                    avg = arr.mean()
                    bits = arr > avg
                    h = 0
                    for v in bits.flatten():
                        h = (h << 1) | int(v)
                    return h
                except Exception:
                    return None
            @staticmethod
            def hamming(a, b):
                if a is None or b is None:
                    return 999
                x = a ^ b
                return bin(x).count('1')

        class FileScannerLocal(threading.Thread):
            def __init__(self, root_path, out_queue, stop_event, hasher=None, vhasher=None):
                super().__init__()
                self.root_path = root_path
                self.out = out_queue
                self.stop_event = stop_event
                self.hasher = hasher or HasherLocal()
                self.vhasher = vhasher or VisualHasherLocal()

            def run(self):
                files = []
                for dirpath, dirs, filenames in os.walk(self.root_path):
                    for fn in filenames:
                        full = os.path.join(dirpath, fn)
                        files.append(full)
                total = len(files)
                self.out.put({'type':'start','total':total})
                for i, path in enumerate(files, start=1):
                    if self.stop_event.is_set():
                        self.out.put({'type':'stopped'})
                        return
                    ext = os.path.splitext(path)[1].lower()
                    size = 0
                    try:
                        size = os.stat(path).st_size
                    except Exception:
                        size = 0
                    chash = self.hasher.file_hash(path)  # ahora más robusto
                    vhash = None
                    if ext in ['.jpg','.jpeg','.png','.tiff','.bmp','.gif']:
                        vhash = self.vhasher.average_hash(path)
                    self.out.put({'type':'file','index':i,'path':path,'name':os.path.basename(path),'ext':ext,'size':size,'chash':chash,'vhash':vhash})
                self.out.put({'type':'done'})

        class DuplicateFinderLocal:
            def __init__(self, records, vthreshold=5):
                self.records = records
                self.vthreshold = vthreshold

            def find_by_content(self):
                # Agrupar primordialmente por chash (si existe). Esto evita no detectar archivos con distinto nombre.
                groups = {}
                for r in self.records:
                    ch = r.get('chash')
                    if ch:
                        key = ('chash', ch)
                    else:
                        # fallback a size+name si no hay hash
                        key = ('meta', r.get('size'), r.get('name'))
                    groups.setdefault(key, []).append(r)
                return [g for g in groups.values() if len(g) > 1]

            def find_by_name_size(self):
                groups = {}
                for r in self.records:
                    key = ('name_size', r.get('name'), r.get('size'))
                    groups.setdefault(key, []).append(r)
                return [g for g in groups.values() if len(g) > 1]

            def find_by_visual(self):
                imgs = [r for r in self.records if r.get('vhash') is not None]
                used = set()
                groups = []
                for i, a in enumerate(imgs):
                    if i in used:
                        continue
                    group = [a]
                    for j, b in enumerate(imgs[i+1:], start=i+1):
                        if j in used:
                            continue
                        dist = VisualHasherLocal.hamming(a.get('vhash'), b.get('vhash'))
                        if dist <= self.vthreshold:
                            group.append(b)
                            used.add(j)
                    if len(group) > 1:
                        groups.append(group)
                return groups

        # ----------------------- Widgets del detector (dentro de main_content) -----------------------
        ctrl_frame = tk.Frame(self.main_content, bg=self.main_content['bg'])
        ctrl_frame.pack(fill='x', padx=10, pady=5)

        tk.Label(ctrl_frame, text='Carpeta:', bg=self.main_content['bg']).pack(side='left')
        path_var = tk.StringVar()
        path_entry = tk.Entry(ctrl_frame, textvariable=path_var)
        path_entry.pack(side='left', fill='x', expand=True, padx=5)
        def choose_folder_local():
            p = filedialog.askdirectory()
            if p:
                path_var.set(p)
                prepend_to_history(f"Carpeta seleccionada: {p}")
        tk.Button(ctrl_frame, text='Seleccionar', command=choose_folder_local).pack(side='left', padx=5)

        scan_btn = tk.Button(ctrl_frame, text='Iniciar Análisis')
        scan_btn.pack(side='left', padx=5)
        stop_btn = tk.Button(ctrl_frame, text='Cancelar')
        stop_btn.pack(side='left')

        # progress + status
        progress = ttk.Progressbar(self.main_content, orient='horizontal', mode='determinate')
        progress.pack(fill='x', padx=10, pady=5)
        status_var = tk.StringVar(value='Listo')
        tk.Label(self.main_content, textvariable=status_var, bg=self.main_content['bg']).pack(anchor='w', padx=10)

        # table visible (ahora actúa como LOG en formato 1: Archivo | Tamaño | Hash)
        table = ttk.Treeview(self.main_content, columns=('path','size','hash'), show='headings', height=8)
        table.heading('path', text='Archivo')
        table.heading('size', text='Tamaño')
        table.heading('hash', text='Hash')
        table.pack(fill='x', padx=10, pady=5)

        # Results area (duplicates groups) - will be under the table
        results_frame = tk.Frame(self.main_content)
        results_frame.pack(fill='both', expand=True, padx=10, pady=5)

        results_canvas = tk.Canvas(results_frame)
        results_scroll = ttk.Scrollbar(results_frame, orient='vertical', command=results_canvas.yview)
        results_container = tk.Frame(results_canvas)
        results_container.bind("<Configure>", lambda e: results_canvas.configure(scrollregion=results_canvas.bbox("all")))
        results_canvas.create_window((0,0), window=results_container, anchor='nw')
        results_canvas.configure(yscrollcommand=results_scroll.set)
        results_canvas.pack(side='left', fill='both', expand=True)
        results_scroll.pack(side='right', fill='y')

        # state variables for scanner
        q = queue.Queue()
        stop_event = threading.Event()
        records = []
        current_root = [None]

        # ----------------------- Funciones de interacción -----------------------
        def start_scan_local():
            root = path_var.get()
            if not root or not os.path.isdir(root):
                messagebox.showwarning('Carpeta inválida', 'Selecciona una carpeta válida')
                return
            # limpiar UI
            for i in table.get_children():
                table.delete(i)
            for c in results_container.winfo_children():
                c.destroy()
            records.clear()
            current_root[0] = root
            stop_event.clear()
            progress['value'] = 0
            status_var.set('Iniciando...')
            prepend_to_history(f"Inicio de análisis en: {root}")
            scanner = FileScannerLocal(root, q, stop_event)
            scanner.start()

        def stop_scan_local():
            stop_event.set()
            status_var.set('Deteniendo...')
            prepend_to_history("Análisis cancelado por el usuario.")

        def process_queue_local():
            try:
                while True:
                    item = q.get_nowait()
                    if item['type'] == 'start':
                        progress['maximum'] = item['total']
                        status_var.set(f"Analizando {item['total']} archivos...")
                    elif item['type'] == 'file':
                        idx = item['index']
                        path = item['path']
                        size_s = human_size(item.get('size',0))
                        chash = item.get('chash') or ''
                        # insertar arriba (índice 0) para orden inverso
                        # usar relpath si tenemos root
                        display_path = os.path.relpath(path, current_root[0]) if current_root[0] else path
                        table.insert('', 0, values=(display_path, size_s, (chash[:12] if chash else '')))
                        records.append(item)
                        progress['value'] = idx
                    elif item['type'] == 'done':
                        status_var.set('Análisis terminado')
                        prepend_to_history("✅ Análisis terminado.")
                        on_scan_done_local()
                    elif item['type'] == 'stopped':
                        status_var.set('Análisis detenido')
                        prepend_to_history("⏸️ Análisis detenido por el usuario.")
            except queue.Empty:
                pass
            self.root.after(200, process_queue_local)

        scan_btn.config(command=start_scan_local)
        stop_btn.config(command=stop_scan_local)
        process_queue_local()

        # ----------------------- Funciones de resultados y acciones -----------------------
        def make_thumbnail_local(path, size=(80,80)):
            try:
                ext = os.path.splitext(path)[1].lower()
                if ext in ['.jpg','.jpeg','.png','.bmp','.gif','.tiff']:
                    img = Image.open(path)
                    img.thumbnail(size)
                    return ImageTk.PhotoImage(img)
            except Exception:
                return None

        def refresh_groups_ui(groups):
            for c in results_container.winfo_children():
                c.destroy()
            for g_idx, g in enumerate(groups, start=1):
                card = tk.Frame(results_container, bd=1, relief='solid', padx=5, pady=5)
                card.pack(fill='x', pady=5)
                left = tk.Frame(card)
                left.pack(side='left')
                first = g[0]
                thumb_img = make_thumbnail_local(first['path'])
                if thumb_img:
                    lab = tk.Label(left, image=thumb_img)
                    lab.image = thumb_img
                    lab.pack()
                else:
                    tk.Label(left, text=os.path.splitext(first['name'])[1].upper() or 'FILE').pack()
                right = tk.Frame(card)
                right.pack(side='left', fill='x', expand=True, padx=10)
                tk.Label(right, text=f"Grupo {g_idx}: {len(g)} duplicados").pack(anchor='w')
                keep_var = tk.StringVar(value=g[0]['path'])
                for r in g:
                    row = tk.Frame(right)
                    row.pack(fill='x', pady=2)
                    rb = tk.Radiobutton(row, variable=keep_var, value=r['path'])
                    rb.pack(side='left')
                    path_lbl = tk.Label(row, text=r['path'], anchor='w')
                    path_lbl.pack(side='left', fill='x', expand=True)
                    b_open = tk.Button(row, text='Abrir', command=lambda p=r['path']: open_file(p))
                    b_open.pack(side='right', padx=2)
                    b_del = tk.Button(row, text='Eliminar', command=lambda p=r['path']: delete_single_local(p))
                    b_del.pack(side='right', padx=2)
                btn_apply = tk.Button(card, text='Aplicar: Conservar seleccionado y eliminar los demás', command=lambda kv=keep_var, g=g: keep_one_local(g, kv))
                btn_apply.pack(pady=5)

        def delete_single_local(path):
            if not messagebox.askyesno('Confirmar', f'¿Eliminar {path}?'):
                return
            try:
                os.remove(path)
                prepend_to_history(f"Eliminado: {path}")
                # remove from records
                remaining = [r for r in records if r['path'] != path]
                records.clear(); records.extend(remaining)
                on_scan_done_local(refresh_ui=True)
            except Exception as e:
                messagebox.showerror('Error', f'No se pudo eliminar:\n{e}')

        def keep_one_local(group, keep_var):
            keep_path = keep_var.get()
            to_delete = [r['path'] for r in group if r['path'] != keep_path]
            if not to_delete:
                messagebox.showinfo('Info', 'No hay otros archivos para eliminar en este grupo.')
                return
            if not messagebox.askyesno('Confirmar', f'Conservar:\n{keep_path}\n\nEliminar {len(to_delete)} archivos?'):
                return
            failed = []
            deleted = []
            for p in to_delete:
                try:
                    os.remove(p)
                    deleted.append(p)
                except Exception as e:
                    failed.append((p,str(e)))
            # update records
            remaining = [r for r in records if r['path'] not in to_delete]
            records.clear(); records.extend(remaining)
            # log actions (persistente)
            entry = f"Conservado: {keep_path}\nEliminados:\n"
            for d in deleted:
                entry += f"   {d}\n"
            prepend_to_history(entry)
            # also insert summary into visible table: show kept then deleted lines (as separate rows at top)
            # Mostrar la acción de conservación en la tabla (arriba)
            table.insert('', 0, values=(f"CONSERVADO -> {os.path.relpath(keep_path, current_root[0]) if current_root[0] else keep_path}", human_size(os.path.getsize(keep_path)) if os.path.exists(keep_path) else '', ''))
            for d in deleted:
                table.insert('', 0, values=(f"ELIMINADO -> {os.path.relpath(d, current_root[0]) if current_root[0] else d}", '', ''))
            if failed:
                messagebox.showwarning('Algunos fallaron', '\n'.join([f[0]+': '+f[1] for f in failed]))
            else:
                messagebox.showinfo('OK', f'Duplicados eliminados, conservada 1 copia: {keep_path}')
            on_scan_done_local(refresh_ui=True)

        def on_scan_done_local(refresh_ui=False):
            df = DuplicateFinderLocal(records)
            content_groups = df.find_by_content()
            name_groups = df.find_by_name_size()
            visual_groups = df.find_by_visual()
            final_groups = []
            seen = set()
            def add_group(g):
                key = tuple(sorted([r['path'] for r in g]))
                if key in seen:
                    return
                seen.add(key)
                final_groups.append(g)
            for g in content_groups:
                add_group(g)
            for g in name_groups:
                add_group(g)
            for g in visual_groups:
                add_group(g)
            if not final_groups:
                # si no hay duplicados, dejar un registro en historal
                prepend_to_history("No se encontraron duplicados.")
                return
            # write a summary to persistent history about duplicates found
            summary = "Duplicados encontrados:\n"
            for gi, g in enumerate(final_groups, start=1):
                summary += f"Grupo {gi} ({len(g)}):\n"
                for r in g:
                    summary += f"   {r['path']}\n"
            prepend_to_history(summary)
            # update UI
            refresh_groups_ui(final_groups)

        # end show_inicio

    def show_nube(self):
        """Implementación completa para 'Guardar en la Nube' con validación de suscripción y guardar BLOB en BD."""
        self.clear_main()
        tk.Label(self.main_content, text="Guardar Archivos en la Nube", font=("Arial", 20)).pack(pady=10)

        info_frame = tk.Frame(self.main_content, bg=self.main_content['bg'])
        info_frame.pack(fill='x', padx=10, pady=5)

        status_lbl_var = tk.StringVar(value="Comprobando suscripción...")
        tk.Label(info_frame, textvariable=status_lbl_var, bg=self.main_content['bg']).pack(anchor='w')

        # area de control
        ctrl = tk.Frame(self.main_content, bg=self.main_content['bg'])
        ctrl.pack(fill='x', padx=10, pady=5)

        btn_select = tk.Button(ctrl, text="Seleccionar archivos", state='disabled')
        btn_upload = tk.Button(ctrl, text="Subir seleccionados", state='disabled')
        btn_refresh = tk.Button(ctrl, text="Refrescar lista", state='normal')

        btn_select.pack(side='left', padx=5)
        btn_upload.pack(side='left', padx=5)
        btn_refresh.pack(side='left', padx=5)

        # lista de archivos seleccionados (rutas)
        sel_frame = tk.Frame(self.main_content)
        sel_frame.pack(fill='both', expand=False, padx=10, pady=5)
        tk.Label(sel_frame, text="Archivos a subir:", bg=self.main_content['bg']).pack(anchor='w')
        sel_listbox = tk.Listbox(sel_frame, height=6)
        sel_listbox.pack(fill='x', padx=5, pady=3)

        # lista de archivos ya en la nube (BD)
        uploaded_frame = tk.Frame(self.main_content)
        uploaded_frame.pack(fill='both', expand=True, padx=10, pady=5)
        tk.Label(uploaded_frame, text="Archivos en la Nube:", bg=self.main_content['bg']).pack(anchor='w')
        up_tree = ttk.Treeview(uploaded_frame, columns=('id','name','mime','size','date'), show='headings')
        up_tree.heading('id', text='ID')
        up_tree.heading('name', text='Nombre')
        up_tree.heading('mime', text='Tipo')
        up_tree.heading('size', text='Tamaño')
        up_tree.heading('date', text='Fecha')
        up_tree.pack(fill='both', expand=True, padx=5, pady=3)

        up_btns = tk.Frame(uploaded_frame)
        up_btns.pack(fill='x', padx=5, pady=3)
        btn_view = tk.Button(up_btns, text='Ver', state='disabled')
        btn_delete = tk.Button(up_btns, text='Eliminar', state='disabled')
        btn_view.pack(side='left', padx=3)
        btn_delete.pack(side='left', padx=3)

        # storage for selected paths and thumbnails
        selected_paths = []

        # -------------------- DB helper functions --------------------
        def ensure_nube_table():
            try:
                db = connect_db()
                cursor = db.cursor()
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS nube_files (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        filename VARCHAR(255),
                        mime VARCHAR(100),
                        size BIGINT,
                        data LONGBLOB,
                        usuario_id INT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)
                db.commit()
            except Exception as e:
                messagebox.showerror("Error BD", f"No se pudo asegurar tabla nube_files:\n{e}")

        def check_subscription_active():
            """Retorna True si hay una fila en serv_nube con usuario_id = self.user_id y is_active = 1."""
            try:
                if not self.user_id:
                    return False, "No hay usuario autenticado."
                db = connect_db()
                cursor = db.cursor()
                cursor.execute("""
                    SELECT id, suscripcion, is_active, expiry_date
                    FROM serv_nube
                    WHERE usuario_id = %s
                    ORDER BY created_at DESC
                    LIMIT 1
                """, (self.user_id,))
                row = cursor.fetchone()
                if not row:
                    return False, "No se encontró suscripción para el usuario."
                sid, suscripcion, is_active, expiry_date = row
                # validar is_active
                if is_active is None or int(is_active) == 0:
                    return False, "Suscripción inactiva."
                # validar expiry_date si existe
                if expiry_date:
                    if isinstance(expiry_date, str):
                        try:
                            exp_dt = datetime.datetime.strptime(expiry_date, "%Y-%m-%d").date()
                        except Exception:
                            exp_dt = expiry_date
                    else:
                        exp_dt = expiry_date
                    if exp_dt < datetime.date.today():
                        # opcional: marcar inactiva en BD
                        try:
                            cursor.execute("UPDATE serv_nube SET is_active = 0 WHERE id = %s", (sid,))
                            db.commit()
                        except Exception:
                            pass
                        return False, f"Suscripción expirada el {exp_dt}."
                return True, f"Suscripción activa: {suscripcion}"
            except Exception as e:
                return False, f"Error comprobando suscripción: {e}"

        def load_uploaded_list():
            # limpia tabla y carga desde nube_files
            for i in up_tree.get_children():
                up_tree.delete(i)
            try:
                db = connect_db()
                cursor = db.cursor()
                cursor.execute("""
                    SELECT id, filename, mime, size, created_at
                    FROM nube_files
                    WHERE usuario_id = %s
                    ORDER BY created_at DESC
                """, (self.user_id,))
                rows = cursor.fetchall()
                for r in rows:
                    fid, fname, fmime, fsize, fdate = r
                    up_tree.insert('', 'end', values=(fid, fname, fmime, human_size(fsize), str(fdate)))
            except Exception as e:
                messagebox.showerror("Error BD", f"No se pudo obtener lista de archivos:\n{e}")

        # -------------------- UI actions --------------------
        def select_files_action():
            paths = filedialog.askopenfilenames(title="Seleccionar fotos/videos", filetypes=[
                ("Media files", ("*.jpg","*.jpeg","*.png","*.gif","*.bmp","*.mp4","*.mov","*.avi","*.mkv","*.webm")),
                ("All files","*.*")
            ])
            if not paths:
                return
            for p in paths:
                if p not in selected_paths:
                    selected_paths.append(p)
                    sel_listbox.insert('end', p)
            btn_upload.config(state='normal')

        def upload_selected_action():
            if not selected_paths:
                messagebox.showinfo("Nada para subir", "No hay archivos seleccionados.")
                return
            # subir uno por uno
            try:
                db = connect_db()
                cursor = db.cursor()
                for p in list(selected_paths):
                    try:
                        with open(p, 'rb') as f:
                            data = f.read()
                        fname = os.path.basename(p)
                        fmime = mimetypes.guess_type(p)[0] or 'application/octet-stream'
                        fsize = len(data)
                        cursor.execute("""
                            INSERT INTO nube_files (filename, mime, size, data, usuario_id)
                            VALUES (%s,%s,%s,%s,%s)
                        """, (fname, fmime, fsize, data, self.user_id))
                        db.commit()
                        # quitar de lista seleccionada y UI
                        idx = selected_paths.index(p)
                        selected_paths.remove(p)
                        sel_listbox.delete(idx)
                    except Exception as e:
                        messagebox.showwarning("Subida fallida", f"No se pudo subir {p}:\n{e}")
                messagebox.showinfo("Subida completada", "Archivos subidos a la Nube correctamente.")
                load_uploaded_list()
                btn_upload.config(state='disabled')
            except Exception as e:
                messagebox.showerror("Error BD", f"No se pudo conectar a BD para subir:\n{e}")

        def refresh_action():
            # comprobar suscripción y actualizar estado de botones
            ok, msg = check_subscription_active()
            status_lbl_var.set(msg)
            if ok:
                ensure_nube_table()
                btn_select.config(state='normal')
                # enable refresh upload list
                load_uploaded_list()
            else:
                btn_select.config(state='disabled')
                btn_upload.config(state='disabled')
                # limpiar listas
                sel_listbox.delete(0,'end')
                selected_paths.clear()
                for i in up_tree.get_children():
                    up_tree.delete(i)

        def on_uploaded_select(event):
            sel = up_tree.selection()
            if sel:
                btn_view.config(state='normal')
                btn_delete.config(state='normal')
            else:
                btn_view.config(state='disabled')
                btn_delete.config(state='disabled')

        def view_uploaded():
            sel = up_tree.selection()
            if not sel:
                return
            item = up_tree.item(sel[0])
            fid = item['values'][0]
            try:
                db = connect_db()
                cursor = db.cursor()
                cursor.execute("SELECT filename, mime, data FROM nube_files WHERE id = %s AND usuario_id = %s", (fid, self.user_id))
                row = cursor.fetchone()
                if not row:
                    messagebox.showerror("No encontrado", "Archivo no encontrado o no tienes permiso.")
                    return
                fname, fmime, data = row
                # escribir a archivo temporal y abrir
                suffix = os.path.splitext(fname)[1] or ''
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                tmp.write(data)
                tmp.close()
                open_file(tmp.name)
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo recuperar archivo:\n{e}")

        def delete_uploaded():
            sel = up_tree.selection()
            if not sel:
                return
            item = up_tree.item(sel[0])
            fid = item['values'][0]
            fname = item['values'][1]
            if not messagebox.askyesno("Confirmar", f"Eliminar {fname} de la Nube?"):
                return
            try:
                db = connect_db()
                cursor = db.cursor()
                cursor.execute("DELETE FROM nube_files WHERE id = %s AND usuario_id = %s", (fid, self.user_id))
                db.commit()
                load_uploaded_list()
                messagebox.showinfo("Eliminado", "Archivo eliminado de la Nube.")
            except Exception as e:
                messagebox.showerror("Error BD", f"No se pudo eliminar:\n{e}")

        # bindings
        btn_select.config(command=select_files_action)
        btn_upload.config(command=upload_selected_action)
        btn_refresh.config(command=refresh_action)
        up_tree.bind("<<TreeviewSelect>>", on_uploaded_select)
        btn_view.config(command=view_uploaded)
        btn_delete.config(command=delete_uploaded)

        # initially refresh to set correct state
        refresh_action()

    def show_help(self):
        self.clear_main()

        # Título
        tk.Label(
            self.main_content,
            text="Manual de Usuario",
            font=("Arial", 20, "bold")
        ).pack(pady=10)

        # Frame contenedor
        frame = tk.Frame(self.main_content)
        frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Scrollbar
        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        # Cuadro de texto
        text_area = tk.Text(
            frame,
            wrap="word",
            yscrollcommand=scrollbar.set,
            font=("Arial", 11)
        )
        text_area.pack(side="left", fill="both", expand=True)

        scrollbar.config(command=text_area.yview)

        # Texto del manual
        manual_text = """
    MANUAL DE USUARIO
    Sistema de Detección de Archivos Duplicados

    1. Introducción

    El presente manual de usuario tiene como objetivo guiar al usuario final en el uso correcto del Sistema de Detección de Archivos Duplicados, una aplicación de escritorio desarrollada en Python, cuyo propósito principal es identificar archivos duplicados o altamente similares dentro de una carpeta y sus subcarpetas, permitiendo una gestión eficiente del almacenamiento.

    El sistema integra diferentes técnicas de análisis, tales como:

    - Comparación por hashing
    - Revisión de metadatos (nombre y tamaño)
    - Análisis visual de imágenes (funcionalidad distintiva del sistema)

    Además, la aplicación cuenta con un módulo adicional de almacenamiento en la nube, accesible mediante una suscripción activa, y un sistema de autenticación de usuarios conectado a una base de datos central.

    2. Descripción General del Sistema

    El sistema fue desarrollado bajo la metodología cascada, priorizando la funcionalidad y precisión del análisis sobre el aspecto visual de la interfaz.

    3. Requisitos del Sistema

    - Sistema operativo: Windows
    - Python instalado (para versiones de desarrollo)
    - Espacio suficiente en disco
    - Conexión a internet para login y nube

    4. Inicio de Sesión

    El usuario debe autenticarse mediante usuario y contraseña. El sistema valida la existencia del usuario y su licencia activa.

    5. Panel Principal

    Opciones disponibles:
    - Analizar Duplicados
    - Guardar en la Nube
    - Ayuda

    6. Módulo: Análisis de Duplicados

    Permite seleccionar una carpeta, iniciar el análisis, visualizar resultados y gestionar duplicados con confirmación manual.

    7. Módulo: Guardar Archivos en la Nube

    Disponible solo para usuarios con licencia activa. Permite subir, visualizar y eliminar archivos almacenados.

    8. Módulo de Ayuda

    Muestra esta guía para facilitar el aprendizaje y reducir errores de uso.

    9. Consideraciones Finales

    El sistema prioriza la seguridad, precisión del análisis y control del usuario.
    """

        # Insertar texto y bloquear edición
        text_area.insert("1.0", manual_text)
        text_area.config(state="disabled")



# ----------------------------- Lógica de inicio -----------------------------

if __name__ == "__main__":
    if is_authenticated():
        with open("auth.json", "r") as f:
            data = json.load(f)
            user_id = data.get("user_id")

        if validate_license_on_start(user_id):
            MainApp()
        else:
            # licencia inválida → borrar auth.json y pedir login
            os.remove("auth.json")
            messagebox.showerror("Licencia expirada", 
                "Tu licencia ha expirado o no es válida.\nDebes iniciar sesión nuevamente.")
            temp = tk.Tk()
            temp.withdraw()
            temp.destroy()

            LoginWindow()
    else:
        LoginWindow()