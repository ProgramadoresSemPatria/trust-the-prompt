"use client";

import { useState } from "react";
import { MOCK_PRIVACY_DEFAULTS } from "./mock-data";
import { formatWhen } from "./account-format";

type PrivacySetting = { id: string; label: string; description: string; enabled: boolean };

export function PrivacySettings({ termsVersion, acceptedAt }: { termsVersion?: string; acceptedAt?: string | null }) {
  const [settings, setSettings] = useState<PrivacySetting[]>(() => MOCK_PRIVACY_DEFAULTS.map((item) => ({ ...item })));

  return (
    <section className="account-v2-section" id="privacidade">
      <div className="account-v2-heading">
        <div><p className="account-v2-kicker">05 / Privacidade</p><h2>Seus dados, sua decisão.</h2></div>
        <p>Altere como seu perfil e certificado podem ser usados.</p>
      </div>
      <article className="account-v2-privacy">
        <p className="account-v2-privacy-notice" role="note">Prévia demonstrativa: estas opções ainda não estão sendo salvas.</p>
        {settings.map((setting) => (
          <div className="account-v2-privacy-row" key={setting.id}>
            <div><strong>{setting.label}</strong><p>{setting.description}</p></div>
            <button
              className={`account-v2-switch${setting.enabled ? " is-on" : ""}`}
              type="button"
              role="switch"
              aria-checked={setting.enabled}
              aria-label={`${setting.label} (demonstração, não salva)`}
              onClick={() => setSettings((current) => current.map((item) => item.id === setting.id ? { ...item, enabled: !item.enabled } : item))}
            ><span /></button>
          </div>
        ))}
        <footer className="account-v2-privacy-footer">
          <div><span className="account-v2-eyebrow">Versão dos termos</span><strong>{termsVersion || "Não informado"}{acceptedAt ? ` · aceitos em ${formatWhen(acceptedAt)}` : ""}</strong></div>
          <div className="account-v2-actions">
            <button type="button" className="btn btn-line" disabled title="Ainda não disponível">Solicitar exclusão dos dados · indisponível</button>
            <button type="button" className="btn btn-line" disabled title="Ainda não disponível">Solicitar revisão · indisponível</button>
          </div>
        </footer>
      </article>
    </section>
  );
}
