"""Executa o código do debug num diretório temporário, com limite de tempo."""

import os
import re
import shutil
import subprocess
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
                timeout=5,
                shell=False,
                env=_safe_env(str(root)),
                **_run_flags(),
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "Tempo esgotado. O código passou de 5 segundos."}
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
        return ["python", "main.py"]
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
            timeout=8,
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
            timeout=15,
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
