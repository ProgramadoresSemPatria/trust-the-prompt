import { spawn } from "child_process";
import path from "path";

export function runBackend(command: string, input?: string): Promise<Record<string, unknown>> {
  const backend = path.join(process.cwd(), "..", "backend", "assessment");
  return new Promise((resolve, reject) => {
    const child = spawn("python", ["cli.py", command], { cwd: backend });
    let out = "";
    let err = "";
    child.stdout.on("data", (chunk) => {
      out += chunk.toString();
    });
    child.stderr.on("data", (chunk) => {
      err += chunk.toString();
    });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) {
        reject(new Error(err.trim() || out.trim() || "backend falhou"));
        return;
      }
      try {
        resolve(JSON.parse(out));
      } catch {
        reject(new Error(out.trim() || "resposta inválida"));
      }
    });
    if (input) child.stdin.write(input);
    child.stdin.end();
  });
}
