"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { PasswordField } from "@/components/password-field";
import { TurnstileWidget } from "@/components/turnstile-widget";
import { API_BASE, accessAlive, safeNext, saveSession } from "@/lib/auth";

const TURNSTILE_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY || "";
const CAPTCHA_ON = Boolean(TURNSTILE_SITE_KEY);

function statusFromDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String((item as { msg: string }).msg) : ""))
      .filter(Boolean);
    if (parts.length) return parts.join(" ");
  }
  return "Não foi possível entrar.";
}

function EnterForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"), "/avaliacao");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [allowName, setAllowName] = useState(true);
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [acceptPrivacy, setAcceptPrivacy] = useState(false);
  const [acceptAi, setAcceptAi] = useState(false);
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaResetKey, setCaptchaResetKey] = useState(0);

  useEffect(() => {
    if (accessAlive()) router.replace(next);
  }, [next, router]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (mode === "register" && password !== confirm) {
      setStatus("As senhas não conferem.");
      return;
    }
    if (mode === "register" && (!acceptTerms || !acceptPrivacy || !acceptAi)) {
      setStatus("Aceite termos, LGPD e o uso de IA para criar a conta.");
      return;
    }
    if (mode === "register" && CAPTCHA_ON && (!captchaToken || captchaToken.length > 2048)) {
      setStatus("Conclua a verificação de segurança para criar sua conta.");
      return;
    }
    setBusy(true);
    setStatus("");
    try {
      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : {
              full_name: fullName,
              email,
              password,
              password_confirm: confirm,
              accept_terms: acceptTerms,
              accept_privacy_lgpd: acceptPrivacy,
              accept_ai_processing: acceptAi,
              allow_public_certificate_name: allowName,
              captcha_token: captchaToken,
            };
      const response = await fetch(`${API_BASE}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok) {
        if (response.status === 503) {
          setStatus("Serviço temporariamente indisponível. Tente novamente em instantes.");
        } else {
          setStatus(statusFromDetail(payload.detail));
        }
        return;
      }
      saveSession(payload.tokens, payload.user);
      router.replace(next);
    } catch {
      setStatus("A API não respondeu. Suba o backend na porta 8000.");
    } finally {
      if (mode === "register") {
        setCaptchaToken("");
        setCaptchaResetKey((key) => key + 1);
      }
      setBusy(false);
    }
  }

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <p>Conta</p>
        </div>
      </header>
      <div className="wrap exam-grid">
        <div className="exam-copy">
          <p className="kicker">Acesso</p>
          <h1>{mode === "login" ? "Entre para fazer a prova." : "Crie a conta da prova."}</h1>
          <p className="lead">
            {mode === "login"
              ? "A prova, a nota e o certificado ficam nesta conta. Entre para retomar de onde parou."
              : "Crie a conta para fazer a prova. Termos, privacidade e o uso de IA na correção são obrigatórios."}
          </p>
        </div>
        <form className="exam-card" onSubmit={submit}>
          <p className="exam-card-kicker">{mode === "login" ? "Login" : "Cadastro"}</p>
          {mode === "register" && (
            <label>
              Nome
              <input value={fullName} onChange={(event) => setFullName(event.target.value)} required minLength={2} />
            </label>
          )}
          <label>
            E-mail
            <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </label>
          <PasswordField label="Senha" value={password} onChange={setPassword} required minLength={8} />
          {mode === "register" && (
            <>
              <PasswordField label="Confirmar senha" value={confirm} onChange={setConfirm} required minLength={8} />
              <label className="choice">
                <input type="checkbox" checked={acceptTerms} onChange={(event) => setAcceptTerms(event.target.checked)} required />
                <span>
                  Li e aceito os <a href="/termos">termos de uso</a>
                </span>
              </label>
              <label className="choice">
                <input type="checkbox" checked={acceptPrivacy} onChange={(event) => setAcceptPrivacy(event.target.checked)} required />
                <span>
                  Li e aceito a <a href="/privacidade">política de privacidade</a>
                </span>
              </label>
              <label className="choice">
                <input type="checkbox" checked={acceptAi} onChange={(event) => setAcceptAi(event.target.checked)} required />
                <span>
                  Aceito o <a href="/ia">uso de IA na correção</a>
                </span>
              </label>
              <label className="choice">
                <input type="checkbox" checked={allowName} onChange={(event) => setAllowName(event.target.checked)} />
                Mostrar meu nome no certificado
              </label>
              {CAPTCHA_ON ? (
                <TurnstileWidget siteKey={TURNSTILE_SITE_KEY} resetKey={captchaResetKey} onToken={setCaptchaToken} />
              ) : null}
            </>
          )}
          <p className="status">{status}</p>
          <div className="flow-actions">
            <button className="btn btn-primary" type="submit" disabled={busy || (mode === "register" && CAPTCHA_ON && !captchaToken)}>
              {busy ? "Enviando" : mode === "login" ? "Entrar" : "Criar conta"}
            </button>
            <button
              className="btn btn-line"
              type="button"
              onClick={() => {
                setStatus("");
                setMode(mode === "login" ? "register" : "login");
              }}
            >
              {mode === "login" ? "Não tenho conta" : "Já tenho conta"}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}

export default function EnterPage() {
  return (
    <Suspense fallback={<main className="flow" />}>
      <EnterForm />
    </Suspense>
  );
}
