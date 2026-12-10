import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def runtime_modules(entrypoint="shop"):
    available = {path.stem for path in ROOT.glob("*.py")}
    found = set()
    pending = [entrypoint]
    while pending:
        module = pending.pop()
        if module in found:
            continue
        found.add(module)
        tree = ast.parse((ROOT / f"{module}.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            imported = []
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.append(node.module.split(".", 1)[0])
            pending.extend(name for name in imported if name in available and name not in found)
    return found


class DockerConfigTests(unittest.TestCase):
    def test_docker_image_copies_all_modules_imported_by_bot_entrypoint(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        copied = set()
        for line in dockerfile.splitlines():
            if line.startswith("COPY "):
                copied.update(Path(part).stem for part in line.split()[1:] if part != "./")

        missing = runtime_modules() - copied

        self.assertFalse(missing, f"Docker image omits runtime modules: {sorted(missing)}")
        self.assertIn('CMD ["python", "shop.py"]', dockerfile)

    def test_compose_defines_a_bot_image_from_the_project_dockerfile(self):
        compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
        self.assertIn("services:", compose)
        self.assertIn("  bot:", compose)
        self.assertIn("    build: .", compose)
        self.assertIn("SHOP_DB: /data/shop.sqlite", compose)
        self.assertIn("STARS_TEST_DB: /data/stars-test.sqlite", compose)
        self.assertIn("TELEGRAM_TEST_BOT_TOKEN:", compose)
        self.assertIn("STARS_TEST_DELIVERY_KEY:", compose)
        self.assertIn("INTERNAL_INVENTORY_KEY:", compose)
