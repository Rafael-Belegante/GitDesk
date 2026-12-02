# -*- coding: utf-8 -*-
"""Testes do GitDesk. Rodar com:  python -m unittest -v test_gitdesk

Usam repositórios temporários e o Git instalado; não mexem na configuração
global. Os testes da janela são pulados se não houver Tk disponível.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import gitdesk
from gitdesk import Git, describe_status, needs_add, merge_gitignore, repo_name_from_url, auth_hint


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   **gitdesk.SUBPROCESS_OPTS)


def write(root, rel, text="x\n"):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="gitdesk-"))
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "Teste")
        git(self.root, "config", "user.email", "teste@example.com")
        git(self.root, "config", "core.autocrlf", "false")
        self.git = Git()
        self.git.cwd = self.root

    def tearDown(self):
        def onerror(func, path, _):
            os.chmod(path, 0o700)
            func(path)
        shutil.rmtree(self.root, onerror=onerror)

    def commit_all(self, msg="c"):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg)


class TestFunctions(unittest.TestCase):
    def test_repo_name_from_url(self):
        self.assertEqual(repo_name_from_url("https://github.com/u/GitDesk.git"), "GitDesk")
        self.assertEqual(repo_name_from_url("https://github.com/u/GitDesk/"), "GitDesk")
        self.assertEqual(repo_name_from_url("git@github.com:u/proj.git"), "proj")
        self.assertEqual(repo_name_from_url("git@host:proj.git"), "proj")
        self.assertEqual(repo_name_from_url(r"C:\repos\proj"), "proj")

    def test_describe_status(self):
        self.assertEqual(describe_status("??")[0], "Novo")
        self.assertEqual(describe_status("AM")[0], "Adicionado")
        self.assertEqual(describe_status("RM")[0], "Renomeado")
        self.assertEqual(describe_status("AA")[0], "Conflito")
        self.assertEqual(describe_status("DU")[0], "Conflito")
        self.assertEqual(describe_status("MD")[0], "Removido")
        self.assertEqual(describe_status(" T")[0], "Modificado")

    def test_needs_add(self):
        self.assertTrue(needs_add("??"))
        self.assertTrue(needs_add(" M"))
        self.assertTrue(needs_add("MM"))
        self.assertTrue(needs_add(" D"))
        self.assertFalse(needs_add("M "))
        self.assertFalse(needs_add("D "))
        self.assertFalse(needs_add("R "))

    def test_merge_gitignore(self):
        existing = "node_modules/\n.env\n"
        self.assertEqual(merge_gitignore(existing, "# Node\nnode_modules/\n.env\n"), "")
        merged = merge_gitignore(existing, "# Node\nnode_modules/\ndist/\n")
        self.assertIn("dist/", merged)
        self.assertNotIn("node_modules/", merged)

    def test_auth_hint(self):
        self.assertIn("Configurações", auth_hint(
            "fatal: could not read Username for 'https://github.com': terminal prompts disabled"))
        self.assertIn("permissão", auth_hint("remote: Permission to u/r.git denied to x. 403"))
        self.assertIsNone(auth_hint("fatal: not a git repository"))


class TestGit(RepoCase):
    def test_changes_rename_and_special_names(self):
        write(self.root, "a.txt")
        self.commit_all()
        git(self.root, "mv", "a.txt", "b.txt")
        write(self.root, "com espaço.txt")
        write(self.root, "acentuação.txt")
        changes = dict((p, c) for c, p in self.git.changes())
        self.assertEqual(changes["b.txt"], "R ")
        self.assertNotIn("a.txt", changes)
        self.assertEqual(changes["com espaço.txt"], "??")
        self.assertEqual(changes["acentuação.txt"], "??")

    def test_fresh_repo(self):
        self.assertTrue(self.git.is_repo())
        self.assertFalse(self.git.has_commits())
        self.assertFalse(self.git.has_staged())
        write(self.root, "a.txt")
        git(self.root, "add", "a.txt")
        self.assertTrue(self.git.has_staged())

    def test_toplevel_from_subfolder(self):
        write(self.root, "sub/a.txt")
        self.git.cwd = os.path.join(self.root, "sub")
        self.assertEqual(os.path.normcase(self.git.toplevel()), os.path.normcase(os.path.normpath(self.root)))

    def test_missing_folder(self):
        self.git.cwd = os.path.join(self.root, "nao-existe")
        code, _, err = self.git.run(["status"])
        self.assertNotEqual(code, 0)
        self.assertIn("Pasta não encontrada", err)

    def test_no_terminal_prompt(self):
        # Remoto HTTP inexistente com login: deve falhar rápido, sem travar.
        code, _, _ = self.git.run(["ls-remote", "http://127.0.0.1:9/repo.git"])
        self.assertNotEqual(code, 0)

    def test_store_credential_rejects_newlines(self):
        ok, msg = self.git.store_credential("user\nhost=evil", "tok")
        self.assertFalse(ok)


def _tk_available():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(_tk_available(), "Tk indisponível")
class TestApp(RepoCase):
    def setUp(self):
        super().setUp()
        self.app = gitdesk.App()
        self.app.withdraw()
        patcher = mock.patch.multiple(gitdesk.messagebox, showinfo=mock.DEFAULT,
                                      askyesno=mock.DEFAULT, showerror=mock.DEFAULT)
        self.mb = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.app.destroy()
        super().tearDown()

    def staged(self):
        out = subprocess.run(["git", "diff", "--cached", "--name-only", "-z"], cwd=self.root,
                             capture_output=True, text=True, encoding="utf-8").stdout
        return sorted(p for p in out.split("\0") if p)

    def test_open_subfolder_uses_root_and_add_works(self):
        write(self.root, "sub/a.txt")
        self.commit_all()
        write(self.root, "sub/a.txt", "mudou\n")
        self.app.open_folder(os.path.join(self.root, "sub"))
        self.assertEqual(os.path.normcase(self.app.git.cwd), os.path.normcase(os.path.normpath(self.root)))
        self.app.set_all_checks(True)
        self.app.add_checked()
        self.assertEqual(self.staged(), ["sub/a.txt"])

    def test_add_literal_names_and_staged_deletion(self):
        write(self.root, "apagar.txt", "conteudo antigo\n")
        self.commit_all()
        git(self.root, "rm", "-q", "apagar.txt")
        write(self.root, "f[1].txt", "colchetes\n")
        write(self.root, "f1.txt", "outro\n")
        self.app.open_folder(self.root)
        self.app.checked["f[1].txt"] = True
        self.app.checked["apagar.txt"] = True
        self.app.add_checked()
        # Só f[1].txt entra; f1.txt não pode ser adicionado por engano e a
        # remoção já preparada não pode derrubar o comando.
        self.assertEqual(self.staged(), ["apagar.txt", "f[1].txt"])

    def test_commit_asks_message_before_staging(self):
        write(self.root, "a.txt")
        self.app.open_folder(self.root)
        self.app.msg_var.set("")
        self.app.commit()
        self.mb["askyesno"].assert_not_called()
        self.assertEqual(self.staged(), [])

    def test_first_commit_with_add_all(self):
        write(self.root, "a.txt")
        self.app.open_folder(self.root)
        self.mb["askyesno"].return_value = True
        self.app.msg_var.set("primeiro")
        self.app.commit()
        self.assertTrue(self.app.git.has_commits())
        self.assertEqual(self.app.change_list, [])

    def test_remote_field_follows_folder(self):
        git(self.root, "remote", "add", "origin", "https://example.com/a.git")
        self.app.open_folder(self.root)
        self.assertEqual(self.app.remote_var.get(), "https://example.com/a.git")
        other = os.path.realpath(tempfile.mkdtemp(prefix="gitdesk-"))
        try:
            git(other, "init", "-q")
            self.app.open_folder(other)
            self.assertEqual(self.app.remote_var.get(), "")
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_rejects_option_like_url(self):
        self.app.open_folder(self.root)
        self.app.remote_var.set("--upload-pack=calc")
        self.app.save_remote()
        self.assertEqual(self.app.git.remote_url(), "")

    def test_tree_toggle_and_weird_names(self):
        names = ["a b.txt", "{chave}.txt", "x;y.txt"]
        for n in names:
            write(self.root, n)
        self.app.open_folder(self.root)
        self.assertEqual(sorted(self.app.tree.get_children()), sorted(names))
        self.app._toggle("{chave}.txt")
        self.assertTrue(self.app.checked["{chave}.txt"])
        self.assertEqual(self.app.tree.set("{chave}.txt", "check"), "\u2611")


if __name__ == "__main__":
    unittest.main()
