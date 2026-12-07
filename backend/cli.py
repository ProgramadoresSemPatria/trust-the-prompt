"""Entrada usada pelo Next. Um processo só abre o Qdrant e devolve JSON."""

import json
import sys

from main import run_debug, run_fixes, run_grade, run_quiz
from runner import run_code


def main() -> None:
    try:
        command = sys.argv[1]
        if command == "quiz":
            raw = sys.stdin.read() or "{}"
            payload = run_quiz(json.loads(raw))
        elif command == "grade":
            payload = run_grade(json.loads(sys.stdin.read() or "{}"))
        elif command == "debug":
            payload = run_debug(json.loads(sys.stdin.read() or "{}"))
        elif command == "fixes":
            payload = run_fixes(json.loads(sys.stdin.read() or "{}"))
        elif command == "run":
            payload = run_code(json.loads(sys.stdin.read() or "{}"))
        else:
            payload = {"error": "comando desconhecido"}
    except Exception as exc:
        print(exc, file=sys.stderr)
        payload = {"error": "Não foi possível falar com o modelo agora. Tente de novo."}
    json.dump(payload, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
