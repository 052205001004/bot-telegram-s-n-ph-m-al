"""Generate a conservative AST symbol/call-site inventory for V9.1 review."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("FUNCTION_LEVEL_COMPARISON.md")
sources = sorted(path for path in ROOT.glob("*.py") if path.name != Path(__file__).name)
trees = {path: ast.parse(path.read_text(encoding="utf-8"), filename=path.name) for path in sources}
defs = []
calls = {}
module_imports = {}

def module(path):
    return path.stem

def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""

for path, tree in trees.items():
    module_imports[path] = sorted({
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    })

    def visit(node, owner=""):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = f"{owner}.{node.name}" if owner else node.name
            body_calls = sorted({dotted(child.func) for child in ast.walk(node) if isinstance(child, ast.Call)})
            sql = any(isinstance(child, ast.Constant) and isinstance(child.value, str)
                      and any(key in child.value.upper() for key in ("SELECT ", "INSERT ", "UPDATE ", "DELETE ", "CREATE TABLE"))
                      for child in ast.walk(node))
            env = any(dotted(child.func).endswith(("getenv", "environ.get"))
                      for child in ast.walk(node) if isinstance(child, ast.Call))
            defs.append((path, name, node.lineno, body_calls, sql, env))
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(child, name)
            return
        if isinstance(node, ast.ClassDef):
            cname = f"{owner}.{node.name}" if owner else node.name
            defs.append((path, f"class {cname}", node.lineno, [], False, False))
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    visit(child, cname)
            return
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(child, owner)

    visit(tree)

callers = {}
for path, tree in trees.items():
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            target = dotted(node.func).split(".")[-1]
            callers.setdefault(target, set()).add(module(path))

lines = [
    "# V9.1 function-level source comparison",
    "",
    f"Generated from {len(sources)} root Python files ({sum(p.name.startswith('test_') for p in sources)} test modules) at the current worktree. The AST scan records definitions, syntactic call-name sites, SQL-like strings and environment reads; it is not a whole-program proof. Dynamic imports, callbacks, Telegram dispatch, SQL assembled across helpers and external effects require the prose path review below.",
    "",
    "## Symbol inventory",
    "",
    "| File | Symbol | Line | Static callers (modules) | Database | Environment |",
    "|---|---|---:|---|---|---|",
]
for path, name, lineno, body_calls, sql, env in defs:
    basename = path.name
    caller_modules = sorted(callers.get(name.split(".")[-1], set()) - {module(path)})
    if basename.startswith("test_"):
        caller_modules = []
    lines.append(f"| `{basename}` | `{name}` | {lineno} | {', '.join(caller_modules) or 'none observed'} | {'yes' if sql else 'not detected'} | {'yes' if env else 'not detected'} |")

lines += [
    "",
    "## Runtime path comparison by boundary",
    "",
    "| Boundary | Entrypoint → runtime path | Persistence/config | Proof limits / reference comparison |",
    "|---|---|---|---|",
    "| Customer Telegram | `shop.main` → `Shop` + `TelegramUI`/`CustomerCare`/`Restock` → `sendMessage`/`sendDocument` via injected Telegram transport | SQLite; `SHOP_MODE`, DB path, bot credentials; command/callback dispatch | Unit/update fakes prove local routing only; no live bot or reference-bot action performed. See `FEATURE_MATRIX.md`. |",
    "| Catalog/supplier | mode wiring → `supplier.fetch_products` → `parse_products` → `CatalogSnapshot` → `SupplierCheckout` → `CanBoSoPurchase.buy` → `Fulfillment` | SQLite snapshots/quotes/jobs; CanBoSo key; current account/VND subset | API 2.3.0 has four operations and three product types; BWD parser/purchase coverage is narrower. See `API_PARITY.md`. |",
    "| Internal inventory | MOCK admin import → `InternalInventory.add` → payment `reserve` → `Shop.fulfill_mock` → `allocate` → Telegram delivery | encrypted SQLite payloads, separate 32-byte key, audit/admin routes | Runtime only in MOCK; TXT/manual text path; no live product mapping. See gap report. |",
    "| Stars/refunds | `LiveCommerce`/`Stars` → invoice/update handlers → idempotent payment record → durable job → fulfillment/refund review | SQLite per-order invoice/job/refund tables | Sandbox/fake tests; no actual Stars charge/delivery. Existing one-order/one-invoice model. |",
    "| Web dashboard | `admin_web.main` → loopback `ThreadingHTTPServer` → authenticated GET / CSRF POST routes | same SQLite components; `ADMIN_PASSWORD`, localhost | HTTP route tests; no deployed browser workflow. Export route is separately authenticated and uses the same filter/export core. |",
    "| Reseller API | `reseller.main` → loopback MOCK server → bearer key auth → order/catalog/idempotency handlers | hashed operator-issued keys + SQLite mock orders | No self-service application/approval, live payment or public deployment. |",
    "| Background jobs | `background.background` → bounded worker/refresh/notification loops; mock worker CLI only | SQLite jobs/inbox states; mode flags | A process restart is covered by local tests, not service supervision/distributed locking. |",
    "",
    "## Reachability interpretation",
    "",
    "The table's static callers are name-based and can overcount same-name symbols or miss dynamic/imported call paths. `main` functions and handlers routed by string/callback tables are reachable even when no direct AST call name is found. 'none observed' is a review candidate only, not a claim that code is dead. Production module responsibilities and focused tests are cross-referenced in `SOURCE_INVENTORY.md`, `FEATURE_MATRIX.md`, and `TEST_RESULTS.md`.",
]
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {OUT} with {len(defs)} class/function symbols across {len(sources)} files")
