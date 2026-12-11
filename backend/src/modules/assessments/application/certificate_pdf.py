"""Geração de PDF oficial e verificável para certificados emitidos."""

from datetime import datetime, timezone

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
) -> bytes:
    """Renderiza o certificado em PDF A4 paisagem pronto para download."""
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

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Fundo escuro elegante (#121417) e moldura dourada (#D99B43)
    pdf.set_fill_color(18, 20, 23)
    pdf.rect(0, 0, 297, 210, style="F")

    pdf.set_draw_color(217, 155, 67)
    pdf.set_line_width(0.8)
    pdf.rect(10, 10, 277, 190)
    pdf.set_draw_color(72, 62, 46)
    pdf.set_line_width(0.3)
    pdf.rect(13.5, 13.5, 270, 183)

    # Cabeçalho
    pdf.set_xy(22, 22)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(217, 155, 67)
    pdf.cell(160, 7, _safe("TRUST THE PROMPT  |  CERTIFICADO VERIFICÁVEL"))

    # Selo de status no canto superior direito
    badge_text = "CERTIFICADO EXPIRADO" if expired else "DOCUMENTO AUTÊNTICO"
    if expired:
        pdf.set_fill_color(145, 52, 52)
    else:
        pdf.set_fill_color(38, 102, 72)
    pdf.set_text_color(246, 243, 234)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(215, 21)
    pdf.cell(60, 8, _safe(badge_text), align="C", fill=True)

    # Título e titular
    pdf.set_xy(22, 42)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(178, 173, 162)
    pdf.cell(253, 7, _safe("Certificamos que"))

    pdf.set_xy(22, 51)
    pdf.set_font("Helvetica", "B", 28)
    pdf.set_text_color(246, 243, 234)
    pdf.cell(253, 14, holder)

    pdf.set_xy(22, 69)
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(205, 200, 188)
    summary = (
        f"concluiu a avaliação técnica prática da trilha {track}, alcançando o nível {level} "
        f"com pontuação geral de {score}."
    )
    pdf.multi_cell(253, 6.5, _safe(summary))

    # Cards de resumo (Trilha, Nível/Nota, Validade, Identidade KYC)
    cards = [
        ("TRILHA", track),
        ("NÍVEL / NOTA", f"{level} ({score})"),
        ("EMISSÃO / VALIDADE", f"{issued_at} a {expires_at}"),
        ("IDENTIDADE (KYC)", "Verificada via Didit" if kyc_verified else "Não verificada"),
    ]
    card_w = 60.5
    gap = 3.5
    start_x = 22.0
    card_y = 94.0
    for idx, (label, val) in enumerate(cards):
        x = start_x + idx * (card_w + gap)
        pdf.set_fill_color(28, 31, 36)
        pdf.set_draw_color(60, 64, 72)
        pdf.rect(x, card_y, card_w, 26, style="DF")
        pdf.set_xy(x + 4, card_y + 4.5)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.set_text_color(217, 155, 67)
        pdf.cell(card_w - 8, 5, _safe(label))
        pdf.set_xy(x + 4, card_y + 12)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(246, 243, 234)
        pdf.cell(card_w - 8, 8, _safe(val))

    # Confiança da validação + resumo das competências (até 6 principais)
    pdf.set_xy(22, 128)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(217, 155, 67)
    pdf.cell(253, 6, _safe(f"CONFIANÇA DA VALIDAÇÃO: {confidence_level.upper()}"))

    areas = data.get("areas") if isinstance(data.get("areas"), list) else []
    top_areas = [
        f"{item.get('name')}: {round(float(item.get('score') or 0))}"
        for item in areas[:6]
        if isinstance(item, dict) and item.get("name")
    ]
    if top_areas:
        pdf.set_xy(22, 135)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(192, 187, 176)
        pdf.multi_cell(253, 5.5, _safe("Competências avaliadas: " + "  |  ".join(top_areas)))

    # Bloco criptográfico de verificação para empresas
    pdf.set_fill_color(24, 26, 30)
    pdf.set_draw_color(68, 60, 48)
    pdf.rect(22, 154, 253, 34, style="DF")

    pdf.set_xy(26, 157.5)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(217, 155, 67)
    pdf.cell(245, 5, _safe("PROVA CRIPTOGRÁFICA E VERIFICAÇÃO PÚBLICA"))

    pdf.set_font("Courier", "", 7.8)
    pdf.set_text_color(214, 210, 200)
    lines = [
        f"ID: {cert_id}    |    Algoritmo: {algo}    |    Key ID: {key_id}",
        f"Hash SHA-256: {payload_hash}",
        f"Verificação online: /verificar/{cert_id}    |    Chave pública: /api/v1/certificates/public-key",
    ]
    if kyc_commitment:
        lines.append(f"Prova KYC: {kyc_commitment}")
    y = 164.0
    for line in lines:
        pdf.set_xy(26, y)
        pdf.cell(245, 5.2, _safe(line))
        y += 5.3

    raw = pdf.output()
    return bytes(raw)
