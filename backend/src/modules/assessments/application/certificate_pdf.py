"""Geração de PDF oficial e verificável para certificados emitidos."""

from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote

import qrcode
from fpdf import FPDF

from src.modules.assessments.application.certificates import public_key_fingerprint, signature_algorithm

TRACK_LABELS = {
    "fullstack": "Full Stack",
    "data": "Data Engineer",
    "ai": "AI Engineer",
    "ai-engineer": "AI Engineer",
}


def _safe(value: object) -> str:
    text = str(value or "").strip()
    text = text.replace("→", "->").replace("—", "-").replace("–", "-").replace("·", "|")
    return text.encode("latin-1", "replace").decode("latin-1")


def _format_date(value: object) -> str:
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y")
    text = str(value or "").strip()
    if not text:
        return "-"
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.strftime("%d/%m/%Y")
    except ValueError:
        return text[:10]


def _track_label(track: object) -> str:
    raw = str(track or "").strip().lower()
    return TRACK_LABELS.get(raw, str(track or "Avaliação Técnica"))


def render_certificate_pdf(
    cert_id: str,
    payload: dict,
    payload_hash: str,
    signature: str,
    valid_until: datetime | None,
    *,
    expired: bool = False,
    site_url: str = "",
) -> bytes:
    """Renderiza um certificado A4 paisagem no visual do card da conta."""
    data = payload if isinstance(payload, dict) else {}
    holder = _safe(data.get("name") or "Candidato")
    track = _safe(_track_label(data.get("track")))
    level = _safe(data.get("level") or "Avaliado")
    score_val = data.get("score")
    score = f"{round(float(score_val))}/100" if score_val is not None else "-"
    issued_at = _format_date(data.get("issued_at"))
    expires_at = _format_date(valid_until or data.get("valid_until"))

    algo = signature_algorithm(signature)
    key_id = _safe(data.get("key_id") or (public_key_fingerprint() if algo == "Ed25519" else "-"))
    kyc_verified = bool(data.get("kyc_verified"))
    kyc_commitment = _safe(data.get("kyc_commitment") or "")

    validation_conf = data.get("validation_confidence") if isinstance(data.get("validation_confidence"), dict) else {}
    confidence_level = _safe(validation_conf.get("level") or "inconclusiva")
    verification_path = f"/verificar/{quote(cert_id, safe='')}"
    verification_url = f"{site_url.rstrip('/')}{verification_path}" if site_url else ""

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Fundo escuro com o card em pergaminho e painel de QR, seguindo /conta.
    pdf.set_fill_color(12, 17, 14)
    pdf.rect(0, 0, 297, 210, style="F")

    card_x, card_y, card_w, card_h = 13, 17, 271, 176
    left_w = 207
    panel_x = card_x + left_w
    pdf.set_fill_color(242, 233, 208)
    pdf.set_draw_color(42, 52, 45)
    pdf.set_line_width(0.45)
    pdf.rect(card_x, card_y, card_w, card_h, style="DF")
    pdf.set_fill_color(12, 17, 14)
    pdf.rect(panel_x, card_y, card_w - left_w, card_h, style="F")

    # Nome em destaque, com trilha e nível logo abaixo.
    pdf.set_xy(24, 25)
    pdf.set_font("Courier", "", 8.5)
    pdf.set_text_color(54, 62, 55)
    pdf.cell(left_w - 22, 5, _safe("CERTIFICADO TRUST THE PROMPT"))
    name_size = 27
    pdf.set_font("Times", "B", name_size)
    while pdf.get_string_width(holder) > left_w - 22 and name_size > 15:
        name_size -= 1
        pdf.set_font("Times", "B", name_size)
    pdf.set_xy(24, 32)
    pdf.set_text_color(20, 27, 23)
    pdf.cell(left_w - 22, 11, holder)
    pdf.set_xy(24, 45)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(35, 43, 37)
    pdf.cell(left_w - 22, 7, _safe(f"{track} | {level}"))

    # Selo de validade
    badge_y = 57
    if expired:
        pdf.set_fill_color(218, 219, 211)
        pdf.set_text_color(69, 76, 70)
        badge_text = "EXPIRADO"
    else:
        pdf.set_fill_color(61, 220, 106)
        pdf.set_text_color(12, 17, 14)
        badge_text = "VÁLIDO"
    pdf.set_xy(24, badge_y)
    pdf.set_font("Courier", "B", 7)
    pdf.cell(26, 7, _safe(badge_text), align="C", fill=True)
    pdf.set_xy(54, badge_y + 1)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(42, 50, 43)
    pdf.cell(left_w - 50, 5, _safe("Certificado verificado"))

    # Resumo do certificado
    pdf.set_xy(24, 69)
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(20, 27, 23)
    pdf.multi_cell(left_w - 22, 5.5, _safe(f"Concluiu a avaliação com nota {score}."))

    # Metadados em três colunas, como no card da conta
    meta = [
        ("EMITIDO EM", issued_at),
        ("VÁLIDO ATÉ", expires_at),
        ("ID DO CERTIFICADO", cert_id),
    ]
    meta_x, meta_y, meta_w = 24, 87, left_w - 22
    col_w = meta_w / 3
    pdf.set_draw_color(190, 183, 160)
    pdf.set_line_width(0.25)
    pdf.line(meta_x, meta_y, meta_x + meta_w, meta_y)
    pdf.line(meta_x, meta_y + 27, meta_x + meta_w, meta_y + 27)
    for index, (label, value) in enumerate(meta):
        x = meta_x + index * col_w
        if index:
            pdf.line(x, meta_y + 4, x, meta_y + 23)
        offset = 0 if index == 0 else 4
        pdf.set_xy(x + offset, meta_y + 5)
        pdf.set_font("Courier", "", 8)
        pdf.set_text_color(20, 27, 23)
        pdf.cell(col_w - 8, 4, label)
        pdf.set_xy(x + offset, meta_y + 14)
        pdf.set_font("Courier", "", 9)
        pdf.set_text_color(20, 27, 23)
        pdf.multi_cell(col_w - 8, 4.5, _safe(value))

    # Mantém os detalhes de validação e competências do PDF atual
    pdf.set_xy(24, 119)
    pdf.set_font("Courier", "B", 8)
    pdf.set_text_color(0, 112, 53)
    pdf.cell(meta_w, 4.5, _safe(f"CONFIANÇA DA VALIDAÇÃO · {confidence_level.upper()}"))
    areas = data.get("areas") if isinstance(data.get("areas"), list) else []
    top_areas = [
        f"{item.get('name')}: {round(float(item.get('score') or 0))}"
        for item in areas[:6]
        if isinstance(item, dict) and item.get("name")
    ]
    if top_areas:
        pdf.set_draw_color(0, 112, 53)
        pdf.set_line_width(0.8)
        pdf.line(24, 126, 24, 141)
        pdf.set_xy(28, 125)
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(42, 50, 43)
        pdf.multi_cell(
            meta_w - 4,
            4,
            _safe("Competências avaliadas, com notas estimadas de 0 a 100 com base nas evidências observadas nesta avaliação:"),
        )
        pdf.set_xy(28, 133)
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(20, 27, 23)
        pdf.multi_cell(meta_w - 4, 4, _safe("  |  ".join(top_areas)))

    # Prova criptográfica preservada em um rodapé compacto
    proof_y = 149
    pdf.set_fill_color(230, 223, 208)
    pdf.set_draw_color(205, 197, 174)
    pdf.rect(24, proof_y, meta_w, 39, style="DF")
    pdf.set_xy(28, proof_y + 3)
    pdf.set_font("Courier", "B", 6.5)
    pdf.set_text_color(20, 27, 23)
    pdf.cell(meta_w - 8, 4, _safe("PROVA CRIPTOGRÁFICA E VERIFICAÇÃO PÚBLICA"))

    pdf.set_font("Courier", "", 6.2)
    pdf.set_text_color(35, 43, 37)
    lines = [
        f"Algoritmo: {algo}  |  Key ID: {key_id}  |  Identidade: {'Verificada via Didit' if kyc_verified else 'Não verificada'}",
        f"Hash SHA-256: {payload_hash}",
        f"Verificação online: {verification_url or 'Configure PUBLIC_SITE_URL'}",
        "Chave pública: /api/v1/certificates/public-key",
    ]
    if kyc_commitment:
        lines.append(f"Prova KYC: {kyc_commitment}")
    y = proof_y + 10
    for line in lines:
        pdf.set_xy(26, y)
        pdf.cell(meta_w - 4, 4.5, _safe(line))
        y += 5

    # QR real gerado no servidor; nenhum dado é enviado a terceiros.
    panel_w = card_w - left_w
    pdf.set_xy(panel_x + 5, 42)
    pdf.set_font("Courier", "", 7.5)
    pdf.set_text_color(224, 229, 218)
    pdf.cell(panel_w - 10, 5, _safe("TRUST THE PROMPT"), align="C")
    if verification_url:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(verification_url)
        qr.make(fit=True)
        qr_image = qr.make_image(fill_color=(20, 27, 23), back_color=(242, 233, 208))
        qr_buffer = BytesIO()
        qr_image.save(qr_buffer, format="PNG")
        qr_buffer.seek(0)
        qr_size = 46
        pdf.image(qr_buffer, x=panel_x + (panel_w - qr_size) / 2, y=66, w=qr_size, h=qr_size)
        pdf.set_xy(panel_x + 3, 116)
        pdf.set_font("Courier", "", 7)
        pdf.set_text_color(224, 229, 218)
        pdf.cell(panel_w - 6, 5, _safe("ESCANEIE PARA VERIFICAR"), align="C")
    else:
        pdf.set_xy(panel_x + 5, 85)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(189, 198, 188)
        pdf.multi_cell(panel_w - 10, 4.5, _safe("Configure PUBLIC_SITE_URL para gerar o QR."), align="C")

    pdf.set_draw_color(42, 52, 45)
    pdf.set_line_width(0.45)
    pdf.rect(card_x, card_y, card_w, card_h)

    raw = pdf.output()
    return bytes(raw)
