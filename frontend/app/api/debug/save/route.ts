import { NextResponse } from "next/server";
import { runBackend } from "@/lib/backend";

export async function POST(request: Request) {
  const body = await request.text();
  try {
    const payload = await runBackend("fixes", body);
    if (payload.error) return NextResponse.json(payload, { status: 404 });
    return NextResponse.json({ saved: true });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Falha ao registrar";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
