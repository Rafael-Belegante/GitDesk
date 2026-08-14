#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import queue
import subprocess
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

COLORS = {
    "bg":       "#0d1117",
    "panel":    "#161b22",
    "border":   "#30363d",
    "text":     "#c9d1d9",
    "muted":    "#8b949e",
    "green":    "#238636",
    "green_hi": "#2ea043",
    "blue":     "#1f6feb",
    "blue_hi":  "#388bfd",
    "red":      "#da3633",
    "red_hi":   "#f85149",
    "gray":     "#21262d",
    "gray_hi":  "#30363d",
    "field":    "#010409",
    "ok":       "#3fb950",
    "warn":     "#d29922",
}

FONT_UI    = ("Segoe UI", 10)
FONT_BOLD  = ("Segoe UI", 10, "bold")
FONT_MONO  = ("Consolas", 10)
FONT_TITLE = ("Segoe UI", 12, "bold")

STATUS_LABELS = {
    "??": ("Novo",       COLORS["ok"]),
    " M": ("Modificado", COLORS["warn"]),
    "M ": ("Preparado",  COLORS["blue_hi"]),
    "MM": ("Modificado", COLORS["warn"]),
    "A ": ("Adicionado", COLORS["ok"]),
    " D": ("Removido",   COLORS["red_hi"]),
    "D ": ("Removido",   COLORS["red_hi"]),
    "R ": ("Renomeado",  COLORS["blue_hi"]),
    "C ": ("Copiado",    COLORS["blue_hi"]),
    "UU": ("Conflito",   COLORS["red_hi"]),
}


def describe_status(code):
    return STATUS_LABELS.get(code, ("Alterado", COLORS["muted"]))


GITIGNORE_PRESETS = {
    "Python": """# ==============================
# Python
# ==============================
__pycache__/
*.py[cod]
*$py.class
*.so

# Ambientes virtuais
.venv/
venv/
env/
ENV/

# Empacotamento
build/
dist/
*.egg
*.egg-info/
.eggs/
pip-wheel-metadata/

# Ferramentas / testes
.pytest_cache/
.mypy_cache/
.ruff_cache/
.tox/
.nox/
.coverage
.coverage.*
htmlcov/

# Jupyter
.ipynb_checkpoints/
""",

    "Java": """# ==============================
# Java
# ==============================
*.class
*.log
*.ctxt

# Pacotes
*.jar
*.war
*.nar
*.ear

# Maven
target/
pom.xml.tag
pom.xml.releaseBackup
pom.xml.versionsBackup
release.properties
dependency-reduced-pom.xml

# Gradle
.gradle/
build/

# Crash logs da JVM
hs_err_pid*
replay_pid*
""",

    "Android": """# ==============================
# Android
# ==============================
*.apk
*.aab
*.aar
*.ap_
*.dex
*.class

# Diretórios gerados
bin/
gen/
out/
release/
build/
.gradle/
.cxx/
.externalNativeBuild/
captures/

# Configuração local (caminho do SDK)
local.properties

# Android Studio / IntelliJ
.idea/
*.iml

# Keystores e segredos (nunca versionar)
*.jks
*.keystore
google-services.json
""",

    "Node": """# ==============================
# Node.js / JavaScript / TypeScript
# ==============================
node_modules/
.npm/
.yarn/
.pnpm-store/

# Saída de build / cache
dist/
build/
.next/
.nuxt/
.svelte-kit/
.vite/
.turbo/
.parcel-cache/
.cache/
*.tsbuildinfo

# Logs
npm-debug.log*
yarn-debug.log*
yarn-error.log*
pnpm-debug.log*

# Ambiente
.env
.env.*
!.env.example
""",

    "C/C++": """# ==============================
# C / C++
# ==============================
*.o
*.obj
*.lo
*.slo

# Bibliotecas
*.a
*.lib
*.so
*.dylib
*.dll

# Executáveis
*.exe
*.out
*.app

# CMake / build
build/
cmake-build-*/
CMakeCache.txt
CMakeFiles/
""",

    "Sistema / Editores": """# ==============================
# Sistema operacional
# ==============================
# macOS
.DS_Store
.DS_Store?
._*
.Spotlight-V100
.Trashes

# Windows
Thumbs.db
ehthumbs.db
Desktop.ini
$RECYCLE.BIN/

# Linux
*~
.directory
.Trash-*

# ==============================
# Editores / IDEs
# ==============================
.vscode/
.idea/
*.iml
*.suo
*.user

# Temporários / backup
*.tmp
*.bak
*.swp
*.swo
*.orig
""",
}

class Git:
    def __init__(self):
        self.cwd = None

    def run(self, args):
        try:
            proc = subprocess.run(
                ["git"] + args,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except FileNotFoundError:
            return 127, "", "Git não encontrado no sistema."
        except Exception as exc:
            return 1, "", str(exc)

    def run_raw(self, args):
        # Sem .strip(), para não afetar saídas terminadas em NUL.
        try:
            proc = subprocess.run(
                ["git"] + args,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            return proc.returncode, proc.stdout, proc.stderr
        except FileNotFoundError:
            return 127, "", "Git não encontrado no sistema."
        except Exception as exc:
            return 1, "", str(exc)

    @staticmethod
    def installed():
        try:
            subprocess.run(["git", "--version"], capture_output=True)
            return True
        except FileNotFoundError:
            return False

    def is_repo(self):
        if not self.cwd:
            return False
        code, out, _ = self.run(["rev-parse", "--is-inside-work-tree"])
        return code == 0 and out == "true"

    def changes(self):
        # Cada registro do formato -z é "XY caminho" terminado por NUL.
        code, out, _ = self.run_raw(["status", "--porcelain", "-z"])
        if code != 0:
            return []
        result = []
        tokens = out.split("\0")
        i = 0
        while i < len(tokens):
            entry = tokens[i]
            if not entry:
                i += 1
                continue
            xy = entry[:2]
            path = entry[3:]
            if xy[:1] in ("R", "C"):
                # Renomeado/copiado tem o caminho de origem no token seguinte.
                i += 1
            result.append((xy, path))
            i += 1
        return result

    def has_staged(self):
        # Código 1 = há algo preparado; 0 = nada preparado.
        code, _, _ = self.run(["diff", "--cached", "--quiet"])
        return code == 1

    def current_branch(self):
        code, out, _ = self.run(["branch", "--show-current"])
        return out if code == 0 and out else "(nenhuma)"

    def branches(self):
        code, out, _ = self.run(["branch", "--format=%(refname:short)"])
        if code != 0:
            return []
        return [b.strip() for b in out.splitlines() if b.strip()]

    def remote_url(self):
        code, out, _ = self.run(["remote", "get-url", "origin"])
        return out if code == 0 else ""

    # ---- configuração global ----
    def get_global(self, key):
        code, out, _ = self.run(["config", "--global", key])
        return out if code == 0 else ""

    def set_global(self, key, value):
        return self.run(["config", "--global", key, value])[0] == 0

    def identity(self):
        _, name, _ = self.run(["config", "user.name"])
        _, email, _ = self.run(["config", "user.email"])
        return name, email

    # ---- autenticação ----
    def has_credential_helper(self):
        code, out, _ = self.run(["config", "--get-all", "credential.helper"])
        return code == 0 and bool(out.strip())

    def store_credential(self, username, token, host="github.com"):
        if not self.has_credential_helper():
            self.set_global("credential.helper", "store")
        data = f"protocol=https\nhost={host}\nusername={username}\npassword={token}\n\n"
        try:
            proc = subprocess.run(["git", "credential", "approve"], input=data,
                                  text=True, capture_output=True)
            if proc.returncode == 0:
                return True, f"Credencial de {host} salva."
            return False, (proc.stderr.strip() or "Não foi possível salvar a credencial.")
        except Exception as exc:
            return False, str(exc)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.git = Git()
        self.checked = {}
        self.change_list = []
        self.check_labels = {}
        self.msg_queue = queue.Queue()

        self.title("GitDesk")
        self.geometry("1080x720")
        self.minsize(900, 580)
        self.configure(bg=COLORS["bg"])

        self._init_style()
        self._build_layout()
        self._check_git()
        self.after(80, self._drain_queue)

    def _init_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Panel.TFrame", background=COLORS["panel"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONT_UI)
        style.configure("Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"], font=FONT_UI)
        style.configure("Muted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"], font=FONT_UI)
        style.configure("Group.TLabel", background=COLORS["panel"], foreground=COLORS["muted"], font=FONT_BOLD)
        style.configure("Title.TLabel", background=COLORS["panel"], foreground=COLORS["text"], font=FONT_TITLE)

        style.configure("TEntry", fieldbackground=COLORS["field"], foreground=COLORS["text"],
                        bordercolor=COLORS["border"], insertcolor=COLORS["text"], padding=6)
        style.map("TEntry", bordercolor=[("focus", COLORS["blue"])])

        style.configure("TCombobox", fieldbackground=COLORS["field"], background=COLORS["gray"],
                        foreground=COLORS["text"], arrowcolor=COLORS["text"], padding=5)

        def button_variant(name, base, hover):
            style.configure(name, background=base, foreground="white", font=FONT_BOLD,
                            borderwidth=0, padding=(10, 7), focuscolor=base)
            style.map(name, background=[("active", hover), ("disabled", COLORS["gray"])],
                      foreground=[("disabled", COLORS["muted"])])

        button_variant("Green.TButton", COLORS["green"], COLORS["green_hi"])
        button_variant("Blue.TButton", COLORS["blue"], COLORS["blue_hi"])
        button_variant("Gray.TButton", COLORS["gray"], COLORS["gray_hi"])
        button_variant("Red.TButton", COLORS["red"], COLORS["red_hi"])

        style.configure("TSeparator", background=COLORS["border"])

    def _build_layout(self):
        # Só a lista de arquivos cresce; as demais linhas têm altura fixa.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        self._build_repo(row=0)
        self._build_branch(row=1)
        self._build_files(row=2)
        self._build_actions(row=4)
        self._build_console(row=5)

    # Pasta, init, remoto e clone
    def _build_repo(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(12, 8))
        inner = ttk.Frame(card, style="Panel.TFrame")
        inner.pack(fill="x", padx=14, pady=12)
        inner.columnconfigure(1, weight=1)

        ttk.Label(inner, text="Pasta", style="Muted.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.path_var = tk.StringVar(value="Nenhuma pasta selecionada")
        ttk.Entry(inner, textvariable=self.path_var, state="readonly").grid(row=0, column=1, sticky="ew")
        ttk.Button(inner, text="Escolher", style="Blue.TButton",
                   command=self.pick_folder).grid(row=0, column=2, padx=(8, 0))
        ttk.Button(inner, text="Inicializar (init)", style="Green.TButton",
                   command=self.git_init).grid(row=0, column=3, padx=(6, 0))

        ttk.Label(inner, text="Remoto", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(10, 0), padx=(0, 10))
        self.remote_var = tk.StringVar()
        self.remote_entry = ttk.Entry(inner, textvariable=self.remote_var)
        self.remote_entry.grid(row=1, column=1, sticky="ew", pady=(10, 0))
        ttk.Button(inner, text="Salvar remoto", style="Gray.TButton",
                   command=self.save_remote).grid(row=1, column=2, padx=(8, 0), pady=(10, 0))
        ttk.Button(inner, text="Clonar", style="Gray.TButton",
                   command=self.clone_repo).grid(row=1, column=3, padx=(6, 0), pady=(10, 0))

    # Branch, estado e configurações
    def _build_branch(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 8))
        inner = ttk.Frame(card, style="Panel.TFrame")
        inner.pack(fill="x", padx=14, pady=10)

        self.repo_state = ttk.Label(inner, text="Sem repositório", style="Muted.TLabel")
        self.repo_state.pack(side="left")

        ttk.Button(inner, text="Atualizar", style="Gray.TButton", command=self.refresh).pack(side="right")
        ttk.Button(inner, text="Configurações", style="Gray.TButton", command=self.open_settings).pack(side="right", padx=(0, 6))
        ttk.Button(inner, text="Nova branch", style="Gray.TButton", command=self.new_branch).pack(side="right", padx=(0, 6))
        self.branch_var = tk.StringVar()
        self.branch_box = ttk.Combobox(inner, textvariable=self.branch_var, width=18, state="readonly")
        self.branch_box.pack(side="right", padx=(6, 6))
        self.branch_box.bind("<<ComboboxSelected>>", lambda e: self.switch_branch())
        ttk.Label(inner, text="Branch", style="Muted.TLabel").pack(side="right")

    # Lista de alterações
    def _build_files(self, row):
        header = ttk.Frame(self, style="Panel.TFrame")
        header.grid(row=row, column=0, sticky="ew", padx=12)
        bar = ttk.Frame(header, style="Panel.TFrame")
        bar.pack(fill="x", padx=14, pady=(12, 8))
        ttk.Label(bar, text="Alterações", style="Title.TLabel").pack(side="left")
        ttk.Button(bar, text="Marcar todos", style="Gray.TButton",
                   command=lambda: self.set_all_checks(True)).pack(side="right")
        ttk.Button(bar, text="Desmarcar", style="Gray.TButton",
                   command=lambda: self.set_all_checks(False)).pack(side="right", padx=(0, 6))
        ttk.Button(bar, text="Gerar .gitignore", style="Gray.TButton",
                   command=self.open_gitignore).pack(side="right", padx=(0, 6))

        body = ttk.Frame(self, style="Panel.TFrame")
        body.grid(row=row + 1, column=0, sticky="nsew", padx=12, pady=(0, 8))
        body.rowconfigure(1, weight=1)
        body.columnconfigure(0, weight=1)

        # Cabeçalho das colunas
        head = tk.Frame(body, bg=COLORS["gray"])
        head.grid(row=0, column=0, columnspan=2, sticky="ew", padx=(14, 14))
        tk.Label(head, text="Situação", bg=COLORS["gray"], fg=COLORS["muted"],
                 font=FONT_BOLD, anchor="w", width=16, padx=44).pack(side="left")
        tk.Label(head, text="Arquivo", bg=COLORS["gray"], fg=COLORS["muted"],
                 font=FONT_BOLD, anchor="w").pack(side="left")

        # Lista rolável de arquivos
        self.list_canvas = tk.Canvas(body, bg=COLORS["field"], highlightthickness=0, bd=0)
        self.list_canvas.grid(row=1, column=0, sticky="nsew", padx=(14, 0), pady=(0, 14))
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.list_canvas.yview)
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 14), pady=(0, 14))
        self.list_canvas.configure(yscrollcommand=scroll.set)

        self.list_inner = tk.Frame(self.list_canvas, bg=COLORS["field"])
        self.list_window = self.list_canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>",
                             lambda e: self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all")))
        self.list_canvas.bind("<Configure>",
                              lambda e: self.list_canvas.itemconfigure(self.list_window, width=e.width))
        self.list_canvas.bind("<Enter>", lambda e: self._bind_wheel())
        self.list_canvas.bind("<Leave>", lambda e: self._unbind_wheel())

    # Ações: adicionar, commit e sincronizar
    def _build_actions(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 8))
        inner = ttk.Frame(card, style="Panel.TFrame")
        inner.pack(fill="x", padx=14, pady=12)
        inner.columnconfigure(1, weight=1)

        add = self._group(inner, "Adicionar", col=0)
        ttk.Button(add, text="Adicionar marcados", style="Blue.TButton",
                   command=self.add_checked).pack(fill="x")

        commit = self._group(inner, "Commit", col=1, expand=True)
        self.msg_var = tk.StringVar()
        self.msg_entry = ttk.Entry(commit, textvariable=self.msg_var)
        self.msg_entry.pack(fill="x")
        crow = ttk.Frame(commit, style="Panel.TFrame")
        crow.pack(fill="x", pady=(6, 0))
        ttk.Button(crow, text="\u2713 Commit", style="Green.TButton",
                   command=self.commit).pack(side="left", fill="x", expand=True)
        ttk.Button(crow, text="\u2713 Commit + Push \u2191", style="Green.TButton",
                   command=self.commit_push).pack(side="left", fill="x", expand=True, padx=(6, 0))

        sync = self._group(inner, "Enviar / Receber", col=2)
        srow = ttk.Frame(sync, style="Panel.TFrame")
        srow.pack(fill="x")
        ttk.Button(srow, text="Push \u2191", style="Gray.TButton",
                   command=self.push).pack(side="left", fill="x", expand=True)
        ttk.Button(srow, text="Pull \u2193", style="Gray.TButton",
                   command=self.pull).pack(side="left", fill="x", expand=True, padx=(6, 0))
        ttk.Button(sync, text="Histórico", style="Gray.TButton",
                   command=self.show_log).pack(fill="x", pady=(6, 0))

    def _group(self, parent, title, col, expand=False):
        frame = ttk.Frame(parent, style="Panel.TFrame")
        frame.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 16, 0))
        if expand:
            parent.columnconfigure(col, weight=1)
        ttk.Label(frame, text=title, style="Group.TLabel").pack(anchor="w", pady=(0, 5))
        return frame

    # Console
    def _build_console(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 12))
        bar = ttk.Frame(card, style="Panel.TFrame")
        bar.pack(fill="x", padx=14, pady=(10, 0))
        ttk.Label(bar, text="Saída", style="Muted.TLabel").pack(side="left")
        ttk.Button(bar, text="Limpar", style="Gray.TButton", command=self.clear_console).pack(side="right")

        self.console = tk.Text(card, height=6, bg=COLORS["field"], fg=COLORS["text"],
                               insertbackground=COLORS["text"], font=FONT_MONO,
                               relief="flat", padx=12, pady=8, wrap="word")
        self.console.pack(fill="x", padx=14, pady=(4, 12))
        self.console.tag_config("cmd", foreground=COLORS["blue_hi"])
        self.console.tag_config("ok", foreground=COLORS["ok"])
        self.console.tag_config("err", foreground=COLORS["red_hi"])
        self.console.tag_config("info", foreground=COLORS["muted"])
        self.console.configure(state="disabled")
        self.log("Escolha uma pasta para começar.", "info")

    def log(self, text, tag="info"):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n", tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    def clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    # Execução de comandos
    def run_git(self, args, on_success=None, after=None):
        self.log("$ git " + " ".join(args), "cmd")
        code, out, err = self.git.run(args)
        if out:
            self.log(out)
        if code == 0:
            if on_success:
                self.log(on_success, "ok")
        else:
            self.log(err or "Falhou.", "err")
        if after:
            after(code)
        return code

    def run_git_async(self, args, on_success=None, perm_hint=False):
        self.log("$ git " + " ".join(args), "cmd")

        def worker():
            code, out, err = self.git.run(args)
            self.msg_queue.put(("out", out))
            if code == 0:
                self.msg_queue.put(("ok", on_success or "Concluído."))
            else:
                self.msg_queue.put(("err", err or "Falhou."))
                low = (err or "").lower()
                if perm_hint and ("403" in low or "denied" in low or "permission" in low):
                    self.msg_queue.put(("info",
                        "Sem permissão de escrita. Verifique o token em Configurações: "
                        "clássico precisa do escopo 'repo'; fine-grained precisa de "
                        "Contents = Read and write no repositório."))
            self.msg_queue.put(("refresh", None))

        threading.Thread(target=worker, daemon=True).start()

    def _drain_queue(self):
        try:
            while True:
                kind, data = self.msg_queue.get_nowait()
                if kind == "out" and data:
                    self.log(data)
                elif kind == "ok":
                    self.log(data, "ok")
                elif kind == "err":
                    self.log(data, "err")
                elif kind == "refresh":
                    self.refresh()
        except queue.Empty:
            pass
        self.after(80, self._drain_queue)

    def _check_git(self):
        if not Git.installed():
            messagebox.showerror("Git ausente",
                                 "O Git não está instalado ou não está no PATH.\n"
                                 "Instale em git-scm.com e reabra o programa.")
            self.log("Git não encontrado no sistema.", "err")

    # Pré-checagens
    def ensure_identity(self):
        name, email = self.git.identity()
        if name and email:
            return True
        data = ask_identity(self, name, email)
        if not data:
            self.log("Commit cancelado: identidade não configurada.", "info")
            return False
        new_name, new_email = data
        self.git.set_global("user.name", new_name)
        self.git.set_global("user.email", new_email)
        self.log(f"Identidade configurada: {new_name} <{new_email}>", "ok")
        return True

    def ensure_remote(self):
        if self.git.remote_url():
            return True
        url = self.remote_var.get().strip()
        if url:
            code, _, err = self.git.run(["remote", "add", "origin", url])
            if code == 0:
                self.log("Remoto 'origin' configurado.", "ok")
                self.refresh()
                return True
            self.log(err or "Não foi possível configurar o remoto.", "err")
            return False
        messagebox.showinfo("Remoto",
                            "Nenhum remoto configurado.\n"
                            "Cole o link do repositório no campo Remoto e tente de novo.")
        self.remote_entry.focus_set()
        return False

    # Repositório
    def pick_folder(self):
        folder = filedialog.askdirectory(title="Escolha a pasta do projeto")
        if not folder:
            return
        self.git.cwd = folder
        self.path_var.set(folder)
        self.log("Pasta: " + folder, "info")
        self.refresh()

    def clone_repo(self):
        url = self.remote_var.get().strip()
        if not url:
            messagebox.showinfo("Clonar", "Preencha o campo Remoto com o link do repositório.")
            self.remote_entry.focus_set()
            return
        dest = filedialog.askdirectory(title="Onde salvar o repositório?")
        if not dest:
            return
        self.git.cwd = dest
        self.path_var.set(dest)
        self.run_git_async(["clone", url, "."], on_success="Repositório clonado.")

    def save_remote(self):
        if not self._need_folder():
            return
        url = self.remote_var.get().strip()
        if not url:
            messagebox.showinfo("Remoto", "Cole o link do repositório.")
            self.remote_entry.focus_set()
            return
        code, _, _ = self.git.run(["remote", "set-url", "origin", url])
        if code != 0:
            self.run_git(["remote", "add", "origin", url], on_success="Remoto configurado.")
        else:
            self.log("Remoto atualizado.", "ok")
        self.refresh()

    def git_init(self):
        if not self._need_folder():
            return
        if self.git.is_repo():
            messagebox.showinfo("Init", "Essa pasta já é um repositório.")
            return
        self.run_git(["init"], on_success="Repositório iniciado.", after=lambda c: self.refresh())

    # Branch
    def switch_branch(self):
        target = self.branch_var.get()
        if target and target != self.git.current_branch():
            self.run_git(["checkout", target], on_success="Branch: " + target,
                         after=lambda c: self.refresh())

    def new_branch(self):
        if not self._need_repo():
            return
        name = ask_text(self, "Nova branch", "Nome da branch:")
        if not name:
            return
        self.run_git(["checkout", "-b", name.strip()],
                     on_success="Branch criada: " + name.strip(),
                     after=lambda c: self.refresh())

    # Adicionar
    def add_checked(self):
        if not self._need_repo():
            return
        files = [path for path, on in self.checked.items() if on]
        if not files:
            messagebox.showinfo("Adicionar", "Nenhum arquivo marcado.")
            return
        self.run_git(["add", "--"] + files,
                     on_success=f"{len(files)} arquivo(s) adicionado(s).",
                     after=lambda c: self.refresh())

    # Commit / Push / Pull
    def commit(self):
        self._commit_flow(then_push=False)

    def commit_push(self):
        self._commit_flow(then_push=True)

    def _commit_flow(self, then_push):
        if not self._need_repo():
            return
        if not self.ensure_identity():
            return

        # Nada preparado: oferece adicionar tudo antes de commitar.
        if not self.git.has_staged():
            if self.change_list:
                if messagebox.askyesno(
                        "Adicionar arquivos",
                        "Nenhum arquivo foi adicionado ao commit.\n\n"
                        "Deseja adicionar todas as alterações agora?"):
                    self.run_git(["add", "."], on_success="Tudo adicionado.")
                else:
                    return
            if not self.git.has_staged():
                # Nada novo para commitar. Ainda assim, se pediram push,
                # envia os commits que já existem e ainda não foram enviados.
                if then_push:
                    self.log("Nada novo para commitar; enviando commits pendentes.", "info")
                    self.push()
                else:
                    self.log("Nada para commitar — o repositório já está atualizado.", "info")
                return

        msg = self.msg_var.get().strip()
        if not msg:
            messagebox.showinfo("Commit", "Escreva uma mensagem para o commit.")
            self.msg_entry.focus_set()
            return

        if self.run_git(["commit", "-m", msg], on_success="Commit feito.") == 0:
            self.msg_var.set("")
            if then_push:
                self.push()
        self.refresh()

    def push(self):
        if not self._need_repo():
            return
        if not self.ensure_remote():
            return
        branch = self.git.current_branch()
        if branch == "(nenhuma)":
            self.log("Faça um commit antes do primeiro push.", "err")
            return
        self.run_git_async(["push", "-u", "origin", branch],
                           on_success="Enviado para o remoto.", perm_hint=True)

    def pull(self):
        if not self._need_repo():
            return
        if not self.ensure_remote():
            return
        self.run_git_async(["pull"], on_success="Atualizado a partir do remoto.")

    def show_log(self):
        if not self._need_repo():
            return
        self.run_git(["log", "--oneline", "--graph", "--decorate", "-15"])

    # Configurações (config global + autenticação)
    def open_settings(self):
        name = self.git.get_global("user.name")
        email = self.git.get_global("user.email")
        SettingsDialog(self, self.git, name, email, self.log)

    # Gerador de .gitignore
    def open_gitignore(self):
        if not self._need_folder():
            return
        chosen = GitignoreDialog(self).result
        if not chosen:
            return
        content = "\n\n".join(GITIGNORE_PRESETS[name].strip() for name in chosen) + "\n"

        path = os.path.join(self.git.cwd, ".gitignore")
        mode = "w"
        if os.path.exists(path):
            resp = messagebox.askyesnocancel(
                ".gitignore",
                "Já existe um .gitignore nessa pasta.\n\n"
                "Sim = substituir\nNão = acrescentar ao final\nCancelar = abortar")
            if resp is None:
                return
            mode = "w" if resp else "a"
        try:
            with open(path, mode, encoding="utf-8") as fh:
                if mode == "a":
                    fh.write("\n")
                fh.write(content)
        except Exception as exc:
            self.log("Erro ao gravar .gitignore: " + str(exc), "err")
            return
        verb = "criado" if mode == "w" else "atualizado"
        self.log(f".gitignore {verb} com: " + ", ".join(chosen), "ok")
        self.refresh()

    # Lista de arquivos
    def _bind_wheel(self):
        self.list_canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.list_canvas.bind_all("<Button-4>", self._on_wheel)
        self.list_canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self):
        self.list_canvas.unbind_all("<MouseWheel>")
        self.list_canvas.unbind_all("<Button-4>")
        self.list_canvas.unbind_all("<Button-5>")

    def _on_wheel(self, event):
        if event.num == 4 or event.delta > 0:
            self.list_canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.list_canvas.yview_scroll(1, "units")

    def _check_style(self, path):
        if self.checked.get(path, False):
            return "\u2611", COLORS["ok"]
        return "\u2610", COLORS["muted"]

    def _refresh_check(self, path):
        lbl = self.check_labels.get(path)
        if lbl is not None:
            glyph, color = self._check_style(path)
            lbl.configure(text=glyph, fg=color)

    def _toggle(self, path):
        self.checked[path] = not self.checked.get(path, False)
        self._refresh_check(path)

    def set_all_checks(self, value):
        for path in self.check_labels:
            self.checked[path] = value
            self._refresh_check(path)

    def _render_list(self):
        for child in self.list_inner.winfo_children():
            child.destroy()
        self.check_labels = {}

        if not self.change_list:
            tk.Label(self.list_inner, text="Nenhuma alteração", bg=COLORS["field"],
                     fg=COLORS["muted"], font=FONT_UI, anchor="w").pack(fill="x", padx=12, pady=10)
            return

        for code, path in self.change_list:
            label, color = describe_status(code)

            row = tk.Frame(self.list_inner, bg=COLORS["field"], cursor="hand2")
            row.pack(fill="x")

            glyph, gcolor = self._check_style(path)
            chk = tk.Label(row, text=glyph, bg=COLORS["field"], fg=gcolor,
                           font=("Segoe UI", 12), width=2)
            chk.pack(side="left", padx=(10, 6), pady=2)
            self.check_labels[path] = chk

            status = tk.Label(row, text=label, bg=COLORS["field"], fg=color,
                              font=FONT_UI, width=14, anchor="w")
            status.pack(side="left")
            name = tk.Label(row, text=path, bg=COLORS["field"], fg=COLORS["text"],
                            font=FONT_UI, anchor="w")
            name.pack(side="left", fill="x", expand=True)

            # Clicar em qualquer parte da linha marca/desmarca
            for widget in (row, chk, status, name):
                widget.bind("<Button-1>", lambda e, p=path: self._toggle(p))

    # Atualização geral
    def refresh(self):
        if not self.git.cwd:
            return
        if not self.git.is_repo():
            self.repo_state.configure(text="Não é um repositório — use Inicializar (init)",
                                      foreground=COLORS["warn"])
            self.change_list = []
            self.checked = {}
            self._render_list()
            self.branch_box.configure(values=[])
            self.branch_var.set("")
            return

        self.change_list = self.git.changes()
        current_paths = {path for _, path in self.change_list}
        self.checked = {path: self.checked.get(path, False) for path in current_paths}
        self._render_list()

        branch_list = self.git.branches()
        current = self.git.current_branch()
        if current != "(nenhuma)" and current not in branch_list:
            branch_list.insert(0, current)
        self.branch_box.configure(values=branch_list)
        self.branch_var.set("" if current == "(nenhuma)" else current)

        url = self.git.remote_url()
        if url and not self.remote_var.get().strip():
            self.remote_var.set(url)

        count = len(self.change_list)
        summary = "sem alterações" if count == 0 else f"{count} alteração(ões)"
        self.repo_state.configure(text="Repositório OK · " + summary,
                                  foreground=COLORS["ok"] if count == 0 else COLORS["warn"])

    # Guardas
    def _need_folder(self):
        if not self.git.cwd:
            messagebox.showinfo("Pasta", "Escolha uma pasta primeiro.")
            return False
        return True

    def _need_repo(self):
        if not self._need_folder():
            return False
        if not self.git.is_repo():
            messagebox.showinfo("Repositório", "Inicialize (init) ou clone um repositório antes.")
            return False
        return True


def _center(parent, dialog):
    dialog.update_idletasks()
    x = parent.winfo_x() + (parent.winfo_width() - dialog.winfo_width()) // 2
    y = parent.winfo_y() + (parent.winfo_height() - dialog.winfo_height()) // 2
    dialog.geometry(f"+{x}+{y}")


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent, git, name, email, log):
        super().__init__(parent)
        self.git = git
        self.log = log
        self.title("Configurações")
        self.configure(bg=COLORS["panel"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        pad = {"padx": 18}

        ttk.Label(self, text="Identidade (git config --global)",
                  style="Title.TLabel").pack(anchor="w", pady=(16, 8), **pad)
        ttk.Label(self, text="Aparece como autor dos seus commits. Pode alterar quando quiser.",
                  style="Muted.TLabel", wraplength=360).pack(anchor="w", **pad)

        ttk.Label(self, text="Nome", style="Panel.TLabel").pack(anchor="w", pady=(10, 2), **pad)
        self.name_var = tk.StringVar(value=name)
        ttk.Entry(self, textvariable=self.name_var, width=44).pack(**pad)

        ttk.Label(self, text="E-mail", style="Panel.TLabel").pack(anchor="w", pady=(8, 2), **pad)
        self.email_var = tk.StringVar(value=email)
        ttk.Entry(self, textvariable=self.email_var, width=44).pack(**pad)

        ttk.Separator(self, orient="horizontal").pack(fill="x", pady=16, **pad)

        ttk.Label(self, text="Autenticação do GitHub",
                  style="Title.TLabel").pack(anchor="w", pady=(0, 8), **pad)
        ttk.Label(self, text="Cole um token pessoal (Personal Access Token). Ele é salvo pelo Git "
                             "para não pedir senha nos envios.",
                  style="Muted.TLabel", wraplength=360).pack(anchor="w", **pad)
        ttk.Label(self, text="Token clássico: marque o escopo repo (acesso completo aos repositórios).",
                  style="Muted.TLabel", wraplength=360).pack(anchor="w", pady=(6, 0), **pad)
        ttk.Label(self, text="Token fine-grained: em Repository access selecione o repositório e, em "
                             "Permissions, defina Contents como Read and write (Metadata já vem incluído).",
                  style="Muted.TLabel", wraplength=360).pack(anchor="w", pady=(2, 0), **pad)
        ttk.Button(self, text="Abrir github.com/settings/tokens", style="Blue.TButton",
                   command=lambda: webbrowser.open("https://github.com/settings/tokens")).pack(
            anchor="w", pady=(8, 0), **pad)

        ttk.Label(self, text="Usuário do GitHub", style="Panel.TLabel").pack(anchor="w", pady=(10, 2), **pad)
        self.user_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.user_var, width=44).pack(**pad)

        ttk.Label(self, text="Token", style="Panel.TLabel").pack(anchor="w", pady=(8, 2), **pad)
        self.token_var = tk.StringVar()
        self.token_entry = ttk.Entry(self, textvariable=self.token_var, width=44, show="\u2022")
        self.token_entry.pack(**pad)
        self.show_token = tk.BooleanVar(value=False)
        chk = tk.Checkbutton(self, text="Mostrar token", variable=self.show_token,
                             command=self._toggle_token, bg=COLORS["panel"], fg=COLORS["muted"],
                             selectcolor=COLORS["field"], activebackground=COLORS["panel"],
                             activeforeground=COLORS["text"], font=FONT_UI, borderwidth=0,
                             highlightthickness=0)
        chk.pack(anchor="w", pady=(6, 0), **pad)

        row = ttk.Frame(self, style="Panel.TFrame")
        row.pack(fill="x", pady=18, **pad)
        ttk.Button(row, text="Salvar", style="Green.TButton", command=self._save).pack(side="right")
        ttk.Button(row, text="Fechar", style="Gray.TButton", command=self.destroy).pack(side="right", padx=(0, 8))

        _center(parent, self)

    def _toggle_token(self):
        self.token_entry.configure(show="" if self.show_token.get() else "\u2022")

    def _save(self):
        name = self.name_var.get().strip()
        email = self.email_var.get().strip()
        if name and email:
            self.git.set_global("user.name", name)
            self.git.set_global("user.email", email)
            self.log(f"Identidade global salva: {name} <{email}>", "ok")
        elif name or email:
            messagebox.showinfo("Configurações", "Preencha nome e e-mail juntos.", parent=self)
            return

        user = self.user_var.get().strip()
        token = self.token_var.get().strip()
        if user and token:
            ok, msg = self.git.store_credential(user, token)
            self.log("Autenticação: " + msg, "ok" if ok else "err")
        elif user or token:
            messagebox.showinfo("Configurações", "Preencha usuário e token juntos.", parent=self)
            return

        self.destroy()


class GitignoreDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.result = None
        self.title("Gerar .gitignore")
        self.configure(bg=COLORS["panel"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        ttk.Label(self, text="Escolha os presets", style="Title.TLabel").pack(
            anchor="w", padx=18, pady=(16, 4))
        ttk.Label(self, text="Você pode marcar mais de um. Eles serão combinados em um só arquivo.",
                  style="Muted.TLabel", wraplength=320).pack(anchor="w", padx=18)

        self.vars = {}
        box = ttk.Frame(self, style="Panel.TFrame")
        box.pack(fill="x", padx=18, pady=(10, 4))
        for name in GITIGNORE_PRESETS:
            var = tk.BooleanVar(value=False)
            self.vars[name] = var
            tk.Checkbutton(box, text=name, variable=var, bg=COLORS["panel"], fg=COLORS["text"],
                           selectcolor=COLORS["field"], activebackground=COLORS["panel"],
                           activeforeground=COLORS["text"], font=FONT_UI, borderwidth=0,
                           highlightthickness=0, anchor="w").pack(fill="x", pady=1)

        row = ttk.Frame(self, style="Panel.TFrame")
        row.pack(fill="x", padx=18, pady=16)
        ttk.Button(row, text="Gerar", style="Green.TButton", command=self._confirm).pack(side="right")
        ttk.Button(row, text="Cancelar", style="Gray.TButton", command=self.destroy).pack(side="right", padx=(0, 8))

        _center(parent, self)
        parent.wait_window(self)

    def _confirm(self):
        chosen = [name for name, var in self.vars.items() if var.get()]
        if not chosen:
            messagebox.showinfo("Gerar .gitignore", "Marque pelo menos um preset.", parent=self)
            return
        self.result = chosen
        self.destroy()


def ask_text(parent, title, label):
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.configure(bg=COLORS["panel"])
    dialog.resizable(False, False)
    dialog.transient(parent)
    dialog.grab_set()

    ttk.Label(dialog, text=label, style="Panel.TLabel").pack(anchor="w", padx=18, pady=(18, 6))
    var = tk.StringVar()
    entry = ttk.Entry(dialog, textvariable=var, width=36)
    entry.pack(padx=18)
    entry.focus_set()

    result = {"value": None}

    def confirm():
        result["value"] = var.get()
        dialog.destroy()

    row = ttk.Frame(dialog, style="Panel.TFrame")
    row.pack(fill="x", padx=18, pady=16)
    ttk.Button(row, text="OK", style="Green.TButton", command=confirm).pack(side="right")
    ttk.Button(row, text="Cancelar", style="Gray.TButton", command=dialog.destroy).pack(side="right", padx=(0, 8))
    entry.bind("<Return>", lambda e: confirm())

    _center(parent, dialog)
    parent.wait_window(dialog)
    return result["value"]


def ask_identity(parent, name="", email=""):
    dialog = tk.Toplevel(parent)
    dialog.title("Identidade do Git")
    dialog.configure(bg=COLORS["panel"])
    dialog.resizable(False, False)
    dialog.transient(parent)
    dialog.grab_set()

    ttk.Label(dialog, text="O Git precisa de um nome e um e-mail para registrar os commits.",
              style="Muted.TLabel", wraplength=340).pack(anchor="w", padx=18, pady=(18, 10))

    ttk.Label(dialog, text="Nome", style="Panel.TLabel").pack(anchor="w", padx=18)
    name_var = tk.StringVar(value=name)
    name_entry = ttk.Entry(dialog, textvariable=name_var, width=40)
    name_entry.pack(padx=18, pady=(2, 8))
    name_entry.focus_set()

    ttk.Label(dialog, text="E-mail", style="Panel.TLabel").pack(anchor="w", padx=18)
    email_var = tk.StringVar(value=email)
    ttk.Entry(dialog, textvariable=email_var, width=40).pack(padx=18, pady=(2, 4))

    result = {"value": None}

    def confirm():
        n, e = name_var.get().strip(), email_var.get().strip()
        if not n or not e:
            messagebox.showinfo("Identidade", "Preencha o nome e o e-mail.", parent=dialog)
            return
        result["value"] = (n, e)
        dialog.destroy()

    row = ttk.Frame(dialog, style="Panel.TFrame")
    row.pack(fill="x", padx=18, pady=16)
    ttk.Button(row, text="Salvar", style="Green.TButton", command=confirm).pack(side="right")
    ttk.Button(row, text="Cancelar", style="Gray.TButton", command=dialog.destroy).pack(side="right", padx=(0, 8))

    _center(parent, dialog)
    parent.wait_window(dialog)
    return result["value"]


if __name__ == "__main__":
    App().mainloop()
