import { NextResponse } from "next/server";
import { runBackend } from "@/lib/backend";

export async function POST(request: Request) {
  const body = await request.text();
  try {
    const payload = await runBackend("project", body);
    if (payload.error) return NextResponse.json(payload, { status: 404 });
    return NextResponse.json(payload);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Falha ao abrir o mini projeto";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
