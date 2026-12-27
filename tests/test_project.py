"""Every module imports, and every text shown has its translations."""
import ast, importlib, json, os, pkgutil, re, unittest
from pathlib import Path

import longarm
from longarm import paths

JAVA = paths.ROOT / "app/src/main/java"


def shown_texts():
    """The literal texts given to t("...") in Python and L.t("...") in Java."""
    for path in (paths.ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t" and node.args:
                if isinstance(node.args[0], ast.Constant):
                    yield node.args[0].value
    for path in JAVA.rglob("*.java"):
        for found in re.findall(r'L\.t\(\s*"((?:[^"\\]|\\.)*)"', path.read_text()):
            yield json.loads(f'"{found}"')


class Project(unittest.TestCase):
    def test_every_module_imports(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        for module in pkgutil.walk_packages(longarm.__path__, "longarm."):
            if ".helpers." not in module.name and not module.name.endswith("__main__"):
                with self.subTest(module.name):
                    importlib.import_module(module.name)

    def test_no_import_is_overwritten(self):
        """A variable with the name of an import breaks only when the line runs."""
        for path in (paths.ROOT / "src").rglob("*.py"):
            tree = ast.parse(path.read_text())
            imported = {(a.asname or a.name).split(".")[0] for n in tree.body
                        if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
            assigned = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            assigned |= {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
            assigned |= {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments) for a in n.args + n.kwonlyargs}
            with self.subTest(str(path.relative_to(paths.ROOT))):
                self.assertEqual(sorted(imported & assigned), [])

    def test_translations_are_complete(self):
        texts = set(shown_texts())
        for language in ("ru", "et"):
            with self.subTest(language):
                table = json.loads((paths.LANG / f"{language}.json").read_text())
                self.assertEqual(sorted(texts - set(table)), [])


if __name__ == "__main__":
    unittest.main()
