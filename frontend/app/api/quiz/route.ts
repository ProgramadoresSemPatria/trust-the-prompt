import { NextResponse } from "next/server";
import { runBackend } from "@/lib/backend";

export async function POST(request: Request) {
  const body = await request.text();
  try {
    const payload = await runBackend("quiz", body || "{}");
    if (payload.error) return NextResponse.json(payload, { status: 502 });
    const questions = (payload.questions as { id: string; question: string; choices: string[] }[]) ?? [];
    return NextResponse.json({
      quizId: payload.quizId,
      questions: questions.map(({ id, question, choices }) => ({ id, question, choices })),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Falha ao gerar o quiz";
    return NextResponse.json({ error: message }, { status: 502 });
  }
}
