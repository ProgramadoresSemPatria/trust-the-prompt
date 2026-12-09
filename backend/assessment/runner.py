"""Executa o código do debug num diretório temporário, com limite de tempo."""

import ast
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _run_flags() -> dict:
    if os.name == "nt":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {}


def _safe_env(workdir: str) -> dict[str, str]:
    keep = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "PATH", "HOME", "USERPROFILE", "LANG")
    env = {key: os.environ[key] for key in keep if os.environ.get(key)}
    env.update(
        {
            "TMP": workdir,
            "TEMP": workdir,
            "TMPDIR": workdir,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "GOFLAGS": "-mod=readonly",
            "GOTOOLCHAIN": "local",
            "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
            "DOTNET_SKIP_FIRST_TIME_EXPERIENCE": "1",
            "HTTP_PROXY": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "NO_PROXY": "",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        }
    )
    return env


def run_snippet(language: str, code: str) -> dict:
    source = (code or "")[:30_000]
    kind = language.strip().lower()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        command = _command(kind, source, root)
        if command is None:
            return {"ok": False, "output": f"{language} não está instalado nesta máquina."}
        try:
            result = subprocess.run(
                command,
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=2,
                shell=False,
                env=_safe_env(str(root)),
                **_run_flags(),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "Tempo esgotado. O código passou de 2 segundos."}
        text = (result.stdout + (("\n" + result.stderr) if result.stderr else "")).strip()
        if not text and result.returncode == 0:
            text = "O programa terminou sem imprimir nada e sem erro. A saída pedida não apareceu."
        elif not text:
            text = f"O programa terminou com erro (código {result.returncode}) e não imprimiu mensagem."
        else:
            text = f"código de saída {result.returncode}\n{text}"
        return {"ok": result.returncode == 0, "output": text[:4000]}


def _command(kind: str, source: str, root: Path) -> list[str] | None:
    if kind == "python":
        (root / "main.py").write_text(source, encoding="utf-8")
        return ["python", "-S", "-B", "main.py"]
    if kind == "javascript":
        if not shutil.which("node"):
            return None
        (root / "main.js").write_text(source, encoding="utf-8")
        return ["node", "main.js"]
    if kind == "typescript":
        if not shutil.which("node"):
            return None
        (root / "main.ts").write_text(source, encoding="utf-8")
        return ["node", "--experimental-strip-types", "main.ts"]
    if kind == "java":
        if not shutil.which("javac") or not shutil.which("java"):
            return None
        match = re.search(r"public\s+class\s+(\w+)", source)
        name = match.group(1) if match else "Main"
        (root / f"{name}.java").write_text(source, encoding="utf-8")
        compiled = subprocess.run(
            ["javac", f"{name}.java"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            env=_safe_env(str(root)),
            **_run_flags(),
        )
        if compiled.returncode != 0:
            raise _CompileError((compiled.stdout + compiled.stderr).strip() or "Falha ao compilar.")
        return ["java", name]
    if kind == "go":
        if not shutil.which("go"):
            return None
        (root / "main.go").write_text(source, encoding="utf-8")
        return ["go", "run", "main.go"]
    if kind == "c#":
        if not shutil.which("dotnet"):
            return None
        (root / "Program.cs").write_text(source, encoding="utf-8")
        (root / "app.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            "<TargetFramework>net8.0</TargetFramework><ImplicitUsings>enable</ImplicitUsings>"
            "</PropertyGroup></Project>",
            encoding="utf-8",
        )
        return ["dotnet", "run", "--nologo"]
    if kind == "rust":
        if not shutil.which("rustc"):
            return None
        (root / "main.rs").write_text(source, encoding="utf-8")
        compiled = subprocess.run(
            ["rustc", "main.rs", "-o", "main_bin"],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            env=_safe_env(str(root)),
            **_run_flags(),
        )
        if compiled.returncode != 0:
            raise _CompileError((compiled.stdout + compiled.stderr).strip() or "Falha ao compilar.")
        return [str(root / "main_bin")]
    if kind == "sql":
        if not shutil.which("sqlite3"):
            return None
        (root / "query.sql").write_text(source, encoding="utf-8")
        return ["sqlite3", ":memory:", f".read {root / 'query.sql'}"]
    return None


class _CompileError(Exception):
    pass


_BIN = {"python": "python", "py": "python", "node": "node", "go": "go", "dotnet": "dotnet"}


def run_files(body: dict) -> dict:
    files = body.get("files") or []
    written = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for item in files:
            if not isinstance(item, dict):
                continue
            name = Path(str(item.get("name") or "")).name
            if not name or name in {".", ".."}:
                continue
            (root / name).write_text(str(item.get("code") or "")[:30_000], encoding="utf-8")
            written.append(name)
        command = _terminal_command(str(body.get("command") or ""), written)
        if isinstance(command, str):
            return {"ok": False, "output": command}
        try:
            result = subprocess.run(
                command,
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
                shell=False,
                env=_safe_env(str(root)),
                **_run_flags(),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "Tempo esgotado. Passou de 8 segundos."}
        text = (result.stdout + (("\n" + result.stderr) if result.stderr else "")).strip()
        if not text:
            text = f"código de saída {result.returncode}"
        return {"ok": result.returncode == 0, "output": text[:4000]}


def _terminal_command(line: str, names: list[str]) -> list[str] | str:
    if re.search(r"[|&;<>`$]", line):
        return "O terminal roda um arquivo da montagem. Sem encadear comandos."
    parts = line.split()
    if len(parts) < 2 or parts[0].lower() not in _BIN:
        known = "python, node, go ou dotnet"
        return f"Use {known}, depois o nome do arquivo. Exemplo: python main.py"
    binary = _BIN[parts[0].lower()]
    if not shutil.which(binary):
        return f"{binary} não está instalado nesta máquina."
    target = next((part for part in parts[1:] if part in names), "")
    if not target:
        return "Esse arquivo não está na montagem."
    args = [part for part in parts[1:] if part != target and not part.startswith("-")]
    if binary == "go":
        return ["go", "run", target, *args]
    return [binary, target, *args]


def run_code(body: dict) -> dict:
    try:
        return run_snippet(str(body.get("language") or ""), str(body.get("code") or ""))
    except _CompileError as error:
        return {"ok": False, "output": str(error)[:4000]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": "Tempo esgotado ao compilar."}


def function_name(signature: str, language: str = "") -> str:
    del language
    text = str(signature or "").strip()
    if re.fullmatch(r"[A-Za-z_]\w*", text):
        return text
    for pattern in (
        r"def\s+([A-Za-z_]\w*)",
        r"function\s+([A-Za-z_]\w*)",
        r"(?:const|let|var)\s+([A-Za-z_]\w*)\s*=",
        r"(?:func|fn)\s+([A-Za-z_]\w*)",
        r"(?:public|private|static)[\w\s<>,\[\]]+\s+([A-Za-z_]\w*)\s*\(",
    ):
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    match = re.search(r"([A-Za-z_]\w*)\s*\(", text)
    return match.group(1) if match else ""


def normalize_tests(raw) -> list[dict]:
    tests = []
    for item in raw or []:
        if not isinstance(item, dict) or "expected" not in item and not item.get("raises"):
            continue
        args = item.get("args")
        if args is None:
            args = []
        if not isinstance(args, list):
            args = [args]
        tests.append(
            {
                "file": str(item.get("file") or ""),
                "function": str(item.get("function") or ""),
                "args": args,
                "expected": item.get("expected"),
                "raises": str(item.get("raises") or "").strip(),
            }
        )
        if len(tests) == 3:
            break
    return tests


def inspect_candidate(code: str, language: str, name: str) -> str:
    """Mensagem de erro se print/retorno fixo, senão string vazia."""
    source = code or ""
    kind = (language or "").strip().lower()
    if not name:
        return "A assinatura da função não veio. Sem função, print não passa."
    if kind in {"python", "py"}:
        return _inspect_python(source, name)
    if kind in {"javascript", "js", "typescript", "ts"}:
        return _inspect_script(source, name)
    if not re.search(rf"\b{re.escape(name)}\s*\(", source):
        return f"A função {name} não existe. Print sozinho não passa. Implemente a lógica."
    return ""


def _inspect_python(source: str, name: str) -> str:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return f"Sintaxe inválida: {error.msg or error}"
    fn_node = next(
        (
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
        ),
        None,
    )
    if fn_node is None:
        return f"A função {name} não existe. Print sozinho não passa. Implemente a lógica."
    params = [arg.arg for arg in fn_node.args.args if arg.arg not in {"self", "cls"}]
    used = {
        child.id
        for child in ast.walk(fn_node)
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load) and child.id in params
    }
    body = [
        stmt
        for stmt in fn_node.body
        if not (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        )
    ]
    if params and not used:
        return f"A função {name} ignora os argumentos. Print ou retorno fixo não passa."
    if body and all(_is_print_or_literal_return(stmt) for stmt in body):
        return f"A função {name} só devolve um valor fixo. Os testes ocultos exigem a lógica."
    return ""


def _is_print_or_literal_return(stmt: ast.AST) -> bool:
    if isinstance(stmt, ast.Pass):
        return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
        func = stmt.value.func
        return isinstance(func, ast.Name) and func.id == "print"
    if isinstance(stmt, ast.Return):
        return stmt.value is None or _is_literal(stmt.value)
    return False


def _is_literal(node: ast.AST | None) -> bool:
    if node is None or isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        return _is_literal(node.operand)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_is_literal(item) for item in node.elts)
    if isinstance(node, ast.Dict):
        return all(_is_literal(key) and _is_literal(value) for key, value in zip(node.keys, node.values))
    return False


def _inspect_script(source: str, name: str) -> str:
    if not re.search(
        rf"(?:function\s+{re.escape(name)}\s*\(|(?:const|let|var)\s+{re.escape(name)}\s*=)",
        source,
    ):
        return f"A função {name} não existe. Print sozinho não passa. Implemente a lógica."
    if re.search(
        rf"(?:function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{|\b{re.escape(name)}\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_]\w*)\s*=>\s*\{{?)\s*return\s+(?:\[[^\]]*\]|\{{[^}}]*\}}|['\"][^'\"]*['\"]|\d+)",
        source,
        re.S,
    ) and not re.search(rf"function\s+{re.escape(name)}\s*\(([^)]+)\)", source):
        return f"A função {name} só devolve um valor fixo. Os testes ocultos exigem a lógica."
    match = re.search(rf"(?:function\s+{re.escape(name)}\s*\(([^)]*)\)|{re.escape(name)}\s*=\s*(?:async\s*)?\(([^)]*)\))", source)
    params = []
    if match:
        raw = match.group(1) if match.group(1) is not None else match.group(2)
        params = [part.strip().split("=")[0].strip() for part in (raw or "").split(",") if part.strip()]
    body_match = re.search(
        rf"(?:function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{|{re.escape(name)}\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_]\w*)\s*=>\s*\{{)([\s\S]*?)\n\}}",
        source,
    )
    body = body_match.group(1) if body_match else source
    used = [param for param in params if param and re.search(rf"\b{re.escape(param)}\b", body)]
    if params and not used:
        return f"A função {name} ignora os argumentos. Print ou retorno fixo não passa."
    return ""


_PY_HARNESS = r'''
import importlib.util
import json
import sys
from pathlib import Path

META = Path(__file__).resolve().parent
WORK = Path.cwd()
NONCE = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv[1:] = []

FUNC = (META / "func.txt").read_text(encoding="utf-8").strip()
CASES_PATH = META / "cases.json"
TESTS = json.loads(CASES_PATH.read_text(encoding="utf-8"))
CASES_PATH.unlink(missing_ok=True)
FILES = json.loads((META / "files.json").read_text(encoding="utf-8")) if (META / "files.json").exists() else []
REPORT_PATH = META / "report.json"

def write_report(passed_count):
    REPORT_PATH.write_text(
        json.dumps({"nonce": NONCE, "passed": passed_count, "total": len(TESTS)}),
        encoding="utf-8",
    )

if str(WORK) not in sys.path:
    sys.path.insert(0, str(WORK))

def load(name):
    path = WORK / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = mod
    spec.loader.exec_module(mod)
    return mod

modules = {}
for name in FILES:
    if str(name).endswith(".py"):
        try:
            modules[name] = load(name)
        except Exception as error:
            write_report(0)
            print(f"0/{len(TESTS)} testes passaram. Erro ao importar {name}: {error}")
            sys.exit(1)
if (WORK / "candidate.py").exists() and "candidate.py" not in modules:
    try:
        modules["candidate.py"] = load("candidate.py")
    except Exception as error:
        write_report(0)
        print(f"0/{len(TESTS)} testes passaram. Erro ao importar candidate.py: {error}")
        sys.exit(1)

def find_fn(case):
    target = case.get("function") or FUNC
    wanted = case.get("file") or ""
    if wanted and wanted in modules:
        found = getattr(modules[wanted], target, None)
        if callable(found):
            return found
    for mod in modules.values():
        found = getattr(mod, target, None)
        if callable(found):
            return found
    return None

passed = 0
total = len(TESTS)
for index, case in enumerate(TESTS, 1):
    fn = find_fn(case)
    if not callable(fn):
        write_report(passed)
        print(f"Teste {index}/{total}: a função {case.get('function') or FUNC} não existe. Print sozinho não passa.")
        print(f"{passed}/{total} testes passaram.")
        sys.exit(1)
    args = case.get("args") or []
    want_raise = str(case.get("raises") or "").strip()
    try:
        got = fn(*args)
    except Exception as error:
        if want_raise and type(error).__name__ == want_raise:
            print(f"Teste {index}/{total}: passou")
            passed += 1
            continue
        write_report(passed)
        print(f"Teste {index}/{total}: erro — {type(error).__name__}: {error}")
        print(f"{passed}/{total} testes passaram.")
        sys.exit(1)
    if want_raise:
        write_report(passed)
        print(f"Teste {index}/{total}: falhou. Esperava {want_raise} e a função devolveu {got!r}.")
        print(f"{passed}/{total} testes passaram.")
        sys.exit(1)
    want = case.get("expected")
    if got != want:
        write_report(passed)
        print(f"Teste {index}/{total}: falhou. Entrada {args!r} → obtido {got!r}, esperado {want!r}")
        print(f"{passed}/{total} testes passaram.")
        sys.exit(1)
    print(f"Teste {index}/{total}: passou")
    passed += 1
write_report(passed)
print(f"{passed}/{total} testes passaram.")
'''

_JS_HARNESS = r'''
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const META = __dirname;
const WORK = process.cwd();
const NONCE = process.argv[2] || "";
process.argv.splice(2);

const FUNC = fs.readFileSync(path.join(META, "func.txt"), "utf8").trim();
const CASES_PATH = path.join(META, "cases.json");
const TESTS = JSON.parse(fs.readFileSync(CASES_PATH, "utf8"));
try { fs.unlinkSync(CASES_PATH); } catch (_) {}
const FILES_PATH = path.join(META, "files.json");
const FILES = fs.existsSync(FILES_PATH) ? JSON.parse(fs.readFileSync(FILES_PATH, "utf8")) : [];
const REPORT_PATH = path.join(META, "report.json");
const modules = {};

function writeReport(passedCount) {
  fs.writeFileSync(REPORT_PATH, JSON.stringify({ nonce: NONCE, passed: passedCount, total: TESTS.length }), "utf8");
}

function load(name) {
  const code = fs.readFileSync(path.join(WORK, name), "utf8");
  const context = {
    console,
    module: { exports: {} },
    exports: {},
    require,
    Buffer,
    setTimeout,
    clearTimeout,
  };
  vm.createContext(context);
  vm.runInContext(code, context);
  modules[name] = context;
  return context;
}

if (fs.existsSync(path.join(WORK, "candidate.js"))) load("candidate.js");
for (const name of FILES) {
  if (/\.(js|ts)$/.test(name) && fs.existsSync(path.join(WORK, name))) load(name);
}

function findFn(caseItem) {
  const target = caseItem.function || FUNC;
  const wanted = caseItem.file || "";
  const pick = (ctx) => ctx[target] || ctx.module.exports[target] || ctx.exports[target] ||
    (typeof ctx.module.exports === "function" ? ctx.module.exports : null);
  if (wanted && modules[wanted]) {
    const found = pick(modules[wanted]);
    if (typeof found === "function") return found;
  }
  for (const ctx of Object.values(modules)) {
    const found = pick(ctx);
    if (typeof found === "function") return found;
  }
  return null;
}

function canon(value) {
  if (Array.isArray(value)) return value.map(canon);
  if (value && typeof value === "object") {
    return Object.keys(value).sort().reduce((acc, key) => {
      acc[key] = canon(value[key]);
      return acc;
    }, {});
  }
  return value;
}

let passed = 0;
const total = TESTS.length;
for (let index = 0; index < TESTS.length; index += 1) {
  const caseItem = TESTS[index];
  const fn = findFn(caseItem);
  const label = `${index + 1}/${total}`;
  if (typeof fn !== "function") {
    writeReport(passed);
    console.log(`Teste ${label}: a função ${caseItem.function || FUNC} não existe. Print sozinho não passa.`);
    console.log(`${passed}/${total} testes passaram.`);
    process.exit(1);
  }
  const args = caseItem.args || [];
  const wantRaise = String(caseItem.raises || "").trim();
  let got;
  try {
    got = fn(...args);
  } catch (error) {
    if (wantRaise && error && error.name === wantRaise) {
      console.log(`Teste ${label}: passou`);
      passed += 1;
      continue;
    }
    writeReport(passed);
    console.log(`Teste ${label}: erro — ${error && error.name}: ${error && error.message}`);
    console.log(`${passed}/${total} testes passaram.`);
    process.exit(1);
  }
  if (wantRaise) {
    writeReport(passed);
    console.log(`Teste ${label}: falhou. Esperava ${wantRaise} e a função devolveu ${JSON.stringify(got)}.`);
    console.log(`${passed}/${total} testes passaram.`);
    process.exit(1);
  }
  if (JSON.stringify(canon(got)) !== JSON.stringify(canon(caseItem.expected))) {
    writeReport(passed);
    console.log(`Teste ${label}: falhou. Entrada ${JSON.stringify(args)} → obtido ${JSON.stringify(got)}, esperado ${JSON.stringify(caseItem.expected)}`);
    console.log(`${passed}/${total} testes passaram.`);
    process.exit(1);
  }
  console.log(`Teste ${label}: passou`);
  passed += 1;
}
writeReport(passed);
console.log(`${passed}/${total} testes passaram.`);
'''


def _kind(language: str) -> str:
    kind = (language or "").strip().lower()
    if kind in {"py", "python"}:
        return "python"
    if kind in {"js", "javascript", "ts", "typescript"}:
        return "javascript"
    return kind


def run_cases(language: str, code: str, function: str, tests: list, files: list | None = None) -> dict:
    cases = normalize_tests(tests)
    total = len(cases) or 3
    if not function:
        return {"ok": False, "passed": 0, "total": total, "output": "A função da assinatura não existe. Print sozinho não passa."}
    if not cases:
        return {"ok": False, "passed": 0, "total": total, "output": "Os testes ocultos não vieram neste código."}
    blame = inspect_candidate(code, language, function)
    if blame:
        return {"ok": False, "passed": 0, "total": total, "output": f"0/{total} testes passaram.\n{blame}"}
    kind = _kind(language)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        meta_dir = root / "_harness"
        work_dir = root / "work"
        meta_dir.mkdir()
        work_dir.mkdir()
        nonce = secrets.token_hex(16)
        (meta_dir / "func.txt").write_text(function, encoding="utf-8")
        (meta_dir / "cases.json").write_text(json.dumps(cases, ensure_ascii=False), encoding="utf-8")
        written = []
        for item in files or []:
            if not isinstance(item, dict):
                continue
            name = Path(str(item.get("name") or "")).name
            if not name or name in {".", ".."}:
                continue
            (work_dir / name).write_text(str(item.get("code") or "")[:30_000], encoding="utf-8")
            written.append(name)
        if written:
            (meta_dir / "files.json").write_text(json.dumps(written, ensure_ascii=False), encoding="utf-8")
        if kind == "python":
            if not written:
                (work_dir / "candidate.py").write_text(code or "", encoding="utf-8")
            harness_path = meta_dir / "harness.py"
            harness_path.write_text(_PY_HARNESS, encoding="utf-8")
            command = [sys.executable, "-S", "-B", str(harness_path), nonce]
        elif kind == "javascript":
            source = code or ""
            if (language or "").lower() in {"ts", "typescript"}:
                source = re.sub(r":\s*[A-Za-z_<>[\]|&\s,?.]+(?=\s*[=),{])", "", source)
            if not shutil.which("node"):
                return {"ok": False, "passed": 0, "total": total, "output": "node não está instalado nesta máquina."}
            if not written:
                (work_dir / "candidate.js").write_text(source, encoding="utf-8")
            harness_path = meta_dir / "harness.js"
            harness_path.write_text(_JS_HARNESS, encoding="utf-8")
            command = ["node", str(harness_path), nonce]
        else:
            return {
                "ok": False,
                "passed": 0,
                "total": total,
                "output": f"0/{total} testes passaram.\nTestes ocultos desta linguagem ainda exigem a função {function} no arquivo.",
            }
        try:
            result = subprocess.run(
                command,
                cwd=work_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=2,
                shell=False,
                env=_safe_env(str(work_dir)),
                **_run_flags(),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "passed": 0, "total": total, "output": "Tempo esgotado. Os testes passaram de 2 segundos."}
        text = (result.stdout + (("\n" + result.stderr) if result.stderr else "")).strip()
        passed, verified = _read_verified_report(meta_dir / "report.json", nonce, total)
        if not verified:
            passed = 0
        if not text:
            text = f"{passed}/{total} testes passaram."
        return {
            "ok": verified and result.returncode == 0 and passed == total,
            "passed": passed,
            "total": total,
            "output": text[:4000],
        }


def _read_verified_report(report_path: Path, expected_nonce: str, total: int) -> tuple[int, bool]:
    if not report_path.is_file():
        return 0, False
    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return 0, False
    if not isinstance(data, dict) or data.get("nonce") != expected_nonce:
        return 0, False
    try:
        passed = int(data.get("passed") or 0)
    except (TypeError, ValueError):
        return 0, False
    return max(0, min(passed, total)), True


def run_file_cases(files: list, tests: list, language: str = "python") -> dict:
    cases = normalize_tests(tests)
    name = next((str(item.get("function") or "") for item in cases if item.get("function")), "")
    target = ""
    for item in files or []:
        if not isinstance(item, dict):
            continue
        code = str(item.get("code") or "")
        if name and re.search(rf"\b(?:def|function|const|let|var)\s+{re.escape(name)}\b", code):
            target = code
            break
        if not target and code.strip():
            target = code
    if not name:
        name = function_name(target, language)
    return run_cases(language, target, name, cases, files=files)


def _passed_count(output: str, total: int) -> int:
    match = re.search(r"(\d+)\s*/\s*(\d+)\s*testes passaram", output or "")
    if match:
        return max(0, min(int(match.group(1)), total))
    return 0
