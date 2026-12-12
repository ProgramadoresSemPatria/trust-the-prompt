import { API_BASE } from "./auth";

export async function downloadCertificatePdf(certificateId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/api/v1/verify/${encodeURIComponent(certificateId)}/pdf`, {
    method: "GET",
    cache: "no-store",
  });

  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const message = payload && typeof payload === "object" && "detail" in payload && typeof payload.detail === "string"
      ? payload.detail
      : "Não foi possível baixar o certificado em PDF.";
    throw new Error(message);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `certificado-${certificateId}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}
