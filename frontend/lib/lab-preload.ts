const pending = new Map<string, Promise<any>>();

export function preloadLab(quizId: string): Promise<any> {
  const current = pending.get(quizId);
  if (current) return current;
  const request = fetch("/api/project", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ quizId }),
  })
    .then((response) => response.json())
    .then((payload) => {
      if (payload?.error) pending.delete(quizId);
      return payload;
    })
    .catch(() => {
      pending.delete(quizId);
      return { error: "Não foi possível abrir o laboratório." };
    });
  pending.set(quizId, request);
  return request;
}
