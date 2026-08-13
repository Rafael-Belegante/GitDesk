#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import queue
import subprocess
import threading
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

FONT_UI   = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_MONO = ("Consolas", 10)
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
        code, out, _ = self.run(["status", "--porcelain"])
        if code != 0:
            return []
        result = []
        for line in out.splitlines():
            if not line.strip():
                continue
            result.append((line[:2], line[3:].strip().strip('"')))
        return result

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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.git = Git()
        self.checked = {}
        self.change_list = []
        self.msg_queue = queue.Queue()

        self.title("GitDesk")
        self.geometry("1080x700")
        self.minsize(880, 560)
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

        style.configure("Treeview", background=COLORS["field"], fieldbackground=COLORS["field"],
                        foreground=COLORS["text"], borderwidth=0, rowheight=27, font=FONT_UI)
        style.configure("Treeview.Heading", background=COLORS["gray"], foreground=COLORS["muted"],
                        font=FONT_BOLD, borderwidth=0)
        style.map("Treeview", background=[("selected", COLORS["gray_hi"])])
        style.configure("TSeparator", background=COLORS["border"])

    def _build_layout(self):
        # Only the file list row grows; every other row keeps its natural height,
        # so the action bar and console are never pushed off-screen.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        self._build_paths(row=0)
        self._build_toolbar(row=1)
        self._build_files(row=2)   # header of the files section
        self._build_actions(row=4)
        self._build_console(row=5)

    def _card(self, row, pady=(0, 8)):
        frame = ttk.Frame(self, style="Panel.TFrame")
        frame.grid(row=row, column=0, sticky="nsew", padx=12, pady=pady)
        frame.columnconfigure(0, weight=1)
        return frame

    def _build_paths(self, row):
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
        ttk.Button(inner, text="Clonar", style="Gray.TButton",
                   command=self.clone_repo).grid(row=0, column=3, padx=(6, 0))

        ttk.Label(inner, text="Remoto", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(10, 0), padx=(0, 10))
        self.remote_var = tk.StringVar()
        ttk.Entry(inner, textvariable=self.remote_var).grid(row=1, column=1, sticky="ew", pady=(10, 0))
        ttk.Button(inner, text="Salvar remoto", style="Gray.TButton",
                   command=self.save_remote).grid(row=1, column=2, columnspan=2, sticky="ew", padx=(8, 0), pady=(10, 0))

    def _build_toolbar(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 8))
        inner = ttk.Frame(card, style="Panel.TFrame")
        inner.pack(fill="x", padx=14, pady=10)

        self.repo_state = ttk.Label(inner, text="Sem repositório", style="Muted.TLabel")
        self.repo_state.pack(side="left")

        ttk.Button(inner, text="Atualizar", style="Gray.TButton", command=self.refresh).pack(side="right")
        ttk.Button(inner, text="Inicializar (init)", style="Green.TButton", command=self.git_init).pack(side="right", padx=(0, 6))
        ttk.Button(inner, text="Nova branch", style="Gray.TButton", command=self.new_branch).pack(side="right", padx=(0, 6))

        self.branch_var = tk.StringVar()
        self.branch_box = ttk.Combobox(inner, textvariable=self.branch_var, width=20, state="readonly")
        self.branch_box.pack(side="right", padx=(6, 6))
        self.branch_box.bind("<<ComboboxSelected>>", lambda e: self.switch_branch())
        ttk.Label(inner, text="Branch", style="Muted.TLabel").pack(side="right")

    def _build_files(self, row):
        # Header (row 2) + list (row 3, the one that expands).
        header = ttk.Frame(self, style="Panel.TFrame")
        header.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 0))
        bar = ttk.Frame(header, style="Panel.TFrame")
        bar.pack(fill="x", padx=14, pady=(12, 8))
        ttk.Label(bar, text="Alterações", style="Title.TLabel").pack(side="left")
        ttk.Button(bar, text="Marcar tudo", style="Gray.TButton",
                   command=lambda: self.set_all_checks(True)).pack(side="right")
        ttk.Button(bar, text="Limpar", style="Gray.TButton",
                   command=lambda: self.set_all_checks(False)).pack(side="right", padx=(0, 6))

        body = ttk.Frame(self, style="Panel.TFrame")
        body.grid(row=row + 1, column=0, sticky="nsew", padx=12, pady=(0, 8))
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(body, columns=("state", "file"), show="headings", selectmode="none")
        self.tree.heading("state", text="  Situação")
        self.tree.heading("file", text="Arquivo")
        self.tree.column("state", width=150, anchor="w", stretch=False)
        self.tree.column("file", anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(14, 0), pady=(0, 14))

        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=1, sticky="ns", padx=(0, 14), pady=(0, 14))

        self.tree.bind("<Button-1>", self._on_tree_click)
        for code, (_, color) in STATUS_LABELS.items():
            self.tree.tag_configure(code, foreground=color)

    def _build_actions(self, row):
        card = ttk.Frame(self, style="Panel.TFrame")
        card.grid(row=row, column=0, sticky="ew", padx=12, pady=(0, 8))
        inner = ttk.Frame(card, style="Panel.TFrame")
        inner.pack(fill="x", padx=14, pady=12)
        inner.columnconfigure(1, weight=1)

        ttk.Button(inner, text="+ Adicionar marcados", style="Blue.TButton",
                   command=self.add_checked).grid(row=0, column=0, sticky="w")
        ttk.Label(inner, text="Mensagem do commit", style="Muted.TLabel").grid(
            row=0, column=1, sticky="w", padx=(14, 6))
        ttk.Button(inner, text="+ Adicionar tudo", style="Blue.TButton",
                   command=self.add_all).grid(row=0, column=2, sticky="e")

        self.msg_var = tk.StringVar()
        self.msg_entry = ttk.Entry(inner, textvariable=self.msg_var)
        self.msg_entry.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 10))

        buttons = ttk.Frame(inner, style="Panel.TFrame")
        buttons.grid(row=2, column=0, columnspan=3, sticky="ew")
        ttk.Button(buttons, text="\u2713 Commit", style="Green.TButton",
                   command=self.commit).pack(side="left")
        ttk.Button(buttons, text="\u2713 Commit + Push \u2191", style="Green.TButton",
                   command=self.commit_push).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Histórico", style="Gray.TButton",
                   command=self.show_log).pack(side="right")
        ttk.Button(buttons, text="Pull \u2193", style="Gray.TButton",
                   command=self.pull).pack(side="right", padx=(0, 6))
        ttk.Button(buttons, text="Push \u2191", style="Gray.TButton",
                   command=self.push).pack(side="right", padx=(0, 6))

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

    # console helpers
    def log(self, text, tag="info"):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n", tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    def clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    # command execution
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

    def run_git_async(self, args, on_success=None):
        self.log("$ git " + " ".join(args), "cmd")

        def worker():
            code, out, err = self.git.run(args)
            self.msg_queue.put(("out", out))
            if code == 0:
                self.msg_queue.put(("ok", on_success or "Concluído."))
            else:
                self.msg_queue.put(("err", err or "Falhou."))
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

    # top actions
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

    # branches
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

    # staging / commit / sync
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

    def add_all(self):
        if not self._need_repo():
            return
        self.run_git(["add", "."], on_success="Tudo adicionado.", after=lambda c: self.refresh())

    def commit(self):
        if not self._need_repo():
            return
        msg = self.msg_var.get().strip()
        if not msg:
            messagebox.showinfo("Commit", "Escreva uma mensagem.")
            return
        if self.run_git(["commit", "-m", msg], on_success="Commit feito.") == 0:
            self.msg_var.set("")
        self.refresh()

    def commit_push(self):
        if not self._need_repo():
            return
        msg = self.msg_var.get().strip()
        if not msg:
            messagebox.showinfo("Commit", "Escreva uma mensagem.")
            return
        if self.run_git(["commit", "-m", msg], on_success="Commit feito.") == 0:
            self.msg_var.set("")
            self.push()
        else:
            self.refresh()

    def push(self):
        if not self._need_repo():
            return
        branch = self.git.current_branch()
        if branch == "(nenhuma)":
            self.log("Faça um commit antes do primeiro push.", "err")
            return
        self.run_git_async(["push", "-u", "origin", branch], on_success="Enviado.")

    def pull(self):
        if not self._need_repo():
            return
        self.run_git_async(["pull"], on_success="Atualizado a partir do remoto.")

    def show_log(self):
        if not self._need_repo():
            return
        self.run_git(["log", "--oneline", "--graph", "--decorate", "-15"])

    # file list
    def _on_tree_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return
        values = self.tree.item(item, "values")
        if not values:
            return
        path = values[1][2:].strip()
        self.checked[path] = not self.checked.get(path, False)
        self._render_tree()

    def set_all_checks(self, value):
        for path in self.checked:
            self.checked[path] = value
        self._render_tree()

    def _render_tree(self):
        self.tree.delete(*self.tree.get_children())
        for code, path in self.change_list:
            label, _ = describe_status(code)
            mark = "\u2611" if self.checked.get(path, False) else "\u2610"
            self.tree.insert("", "end", values=(f"  {label}", f"{mark} {path}"), tags=(code,))

    # refresh
    def refresh(self):
        if not self.git.cwd:
            return
        if not self.git.is_repo():
            self.repo_state.configure(text="Não é um repositório — use Inicializar (init)",
                                      foreground=COLORS["warn"])
            self.change_list = []
            self.checked = {}
            self._render_tree()
            self.branch_box.configure(values=[])
            self.branch_var.set("")
            return

        self.change_list = self.git.changes()
        current_paths = {path for _, path in self.change_list}
        self.checked = {path: self.checked.get(path, False) for path in current_paths}
        self._render_tree()

        self.branch_box.configure(values=self.git.branches())
        self.branch_var.set(self.git.current_branch())

        url = self.git.remote_url()
        if url and not self.remote_var.get().strip():
            self.remote_var.set(url)

        count = len(self.change_list)
        summary = "sem alterações" if count == 0 else f"{count} alteração(ões)"
        self.repo_state.configure(text="Repositório OK · " + summary,
                                  foreground=COLORS["ok"] if count == 0 else COLORS["warn"])

    # guards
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

    dialog.update_idletasks()
    x = parent.winfo_x() + (parent.winfo_width() - dialog.winfo_width()) // 2
    y = parent.winfo_y() + (parent.winfo_height() - dialog.winfo_height()) // 2
    dialog.geometry(f"+{x}+{y}")

    parent.wait_window(dialog)
    return result["value"]


if __name__ == "__main__":
    App().mainloop()
