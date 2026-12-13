"use client";

import { useEffect, useMemo, useState } from "react";
import { AccountBar } from "@/components/account-bar";
import { InternalBackButton } from "@/components/navigation/route-history";
import { PlanChip } from "@/components/plan-chip";
import { cancelPlan, checkoutPlan, fetchMe, fetchPlans } from "@/lib/api";
import { accessToken, currentUser, loginUrl, saveProfile, type Profile } from "@/lib/auth";

type CatalogPlan = {
  id: string;
  name: string;
  price_month: number;
  price_year: number;
  wait_days: number;
  study_path: boolean;
  features: string[];
};

type Method = { id: string; label: string; hint: string };
type Interval = { id: string; label: string; hint: string };

function money(cents: number) {
  return (cents / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function CardFields({
  label,
  onReady,
}: {
  label: string;
  onReady: (ok: boolean) => void;
}) {
  const [name, setName] = useState("");
  const [number, setNumber] = useState("");
  const [expiry, setExpiry] = useState("");
  const [cvv, setCvv] = useState("");

  useEffect(() => {
    const digits = number.replace(/\D/g, "");
    onReady(name.trim().length >= 3 && digits.length >= 13 && expiry.length >= 4 && cvv.length >= 3);
  }, [name, number, expiry, cvv, onReady]);

  return (
    <div className="plan-pay-form">
      <p>Os dados do {label.toLowerCase()} não saem deste navegador. Só a forma de pagamento vai para a conta.</p>
      <label>
        Nome no cartão
        <input value={name} onChange={(event) => setName(event.target.value)} autoComplete="cc-name" />
      </label>
      <label>
        Número
        <input
          value={number}
          onChange={(event) => setNumber(event.target.value.replace(/[^\d ]/g, ""))}
          inputMode="numeric"
          autoComplete="cc-number"
          placeholder="•••• •••• •••• ••••"
        />
      </label>
      <div className="plan-pay-split">
        <label>
          Validade
          <input
            value={expiry}
            onChange={(event) => setExpiry(event.target.value)}
            autoComplete="cc-exp"
            placeholder="MM/AA"
          />
        </label>
        <label>
          CVV
          <input
            value={cvv}
            onChange={(event) => setCvv(event.target.value.replace(/\D/g, "").slice(0, 4))}
            inputMode="numeric"
            autoComplete="cc-csc"
          />
        </label>
      </div>
    </div>
  );
}

export default function PlanosPage() {
  const [user, setUser] = useState<Profile | null>(null);
  const [plans, setPlans] = useState<CatalogPlan[]>([]);
  const [methods, setMethods] = useState<Method[]>([]);
  const [intervals, setIntervals] = useState<Interval[]>([]);
  const [interval, setInterval] = useState<"month" | "year">("month");
  const [method, setMethod] = useState("pix");
  const [cardOk, setCardOk] = useState(false);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const stored = currentUser();
    if (stored) setUser(stored);
    fetchPlans().then((payload) => {
      if (payload.error) {
        setStatus(payload.error);
        return;
      }
      setPlans(payload.plans || []);
      setMethods(payload.methods || []);
      setIntervals(payload.intervals || []);
    });
    if (!accessToken()) return;
    fetchMe().then((payload) => {
      if (payload.error) return;
      saveProfile(payload);
      setUser(payload);
    });
  }, []);

  const member = user?.plan === "member";
  const chosen = useMemo(() => plans.find((item) => item.id === "member"), [plans]);
  const price = interval === "year" ? chosen?.price_year || 28800 : chosen?.price_month || 3000;
  const needsCard = method === "credit" || method === "debit";
  const canPay = !needsCard || cardOk;

  async function pay() {
    if (!accessToken()) {
      window.location.href = loginUrl("/planos");
      return;
    }
    if (!canPay) {
      setStatus("Preencha o cartão para continuar.");
      return;
    }
    setBusy(true);
    setStatus("");
    const payload = await checkoutPlan(interval, method);
    setBusy(false);
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    saveProfile(payload);
    setUser(payload);
    setStatus("Plano Membro ativo. A próxima prova desta trilha libera em 10 dias, e a trilha de estudos já abre no resultado.");
  }

  async function backToFree() {
    if (!window.confirm("Voltar ao Free? A trilha de estudos fecha e o intervalo da prova volta a 30 dias.")) return;
    setBusy(true);
    setStatus("");
    const payload = await cancelPlan();
    setBusy(false);
    if (payload.error) {
      setStatus(payload.error);
      return;
    }
    saveProfile(payload);
    setUser(payload);
    setStatus("Você voltou ao Free.");
  }

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <div className="exam-bar-brand-group">
            <a className="logo" href="/home">
              <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
              Trust the Prompt
            </a>
            <InternalBackButton />
          </div>
          <div className="exam-bar-meta">
            <a href="/conta">Conta</a>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap plan-page">
        <header className="plan-head">
          <p className="kicker">Assinatura</p>
          <h1>O plano muda o ritmo, não a prova.</h1>
          <p>
            Free e Membro fazem a mesma avaliação. Muda o intervalo entre tentativas e se a trilha de estudos abre
            depois da nota.
          </p>
          {user ? (
            <p className="plan-now">
              Seu plano agora: <PlanChip plan={user.plan} />
              {user.plan_interval === "year" ? " · cobrado no ano" : user.plan === "member" ? " · cobrado no mês" : null}
            </p>
          ) : (
            <p className="plan-now">
              Entre na conta para assinar. <a href={loginUrl("/planos")}>Entrar</a>
            </p>
          )}
        </header>

        <div className="plan-grid">
          {plans.map((item) => {
            const on = (user?.plan || "free") === item.id;
            return (
              <article key={item.id} className={`plan-card${on ? " is-on" : ""}${item.id === "member" ? " is-member" : ""}`}>
                <p className="plan-card-kicker">{on ? "Seu plano" : item.name}</p>
                <h2>{item.name}</h2>
                <p className="plan-price">
                  {item.id === "free" ? (
                    <>
                      <b>{money(0)}</b>
                      <span>para sempre</span>
                    </>
                  ) : (
                    <>
                      <b>{money(item.price_month)}</b>
                      <span>/ mês</span>
                    </>
                  )}
                </p>
                {item.id === "member" ? <p className="plan-year">ou {money(item.price_year)} no ano · {money(2400)} / mês</p> : <p className="plan-year">Sem cobrança</p>}
                <ul>
                  {item.features.map((feature) => (
                    <li key={feature}>{feature}</li>
                  ))}
                </ul>
              </article>
            );
          })}
        </div>

        <section className="plan-pay exam-card" id="pagar">
          <p className="exam-card-kicker">Membro</p>
          <h2>Assinar por {money(price)}</h2>
          <p>
            {interval === "year"
              ? "No ano você paga 12 meses por 10. Equivale a R$ 24 por mês."
              : "No mês a cobrança renova a cada 30 dias."}
          </p>
          <div className="plan-intervals" role="tablist" aria-label="Cobrança">
            {intervals.map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={interval === item.id}
                className={interval === item.id ? "is-on" : undefined}
                onClick={() => setInterval(item.id as "month" | "year")}
              >
                <strong>{item.label}</strong>
                <span>{item.hint}</span>
              </button>
            ))}
          </div>

          <p className="plan-pay-label">Como você paga</p>
          <div className="plan-methods">
            {methods.map((item) => (
              <label key={item.id} className={method === item.id ? "is-on" : undefined}>
                <input type="radio" name="method" checked={method === item.id} onChange={() => setMethod(item.id)} />
                <strong>{item.label}</strong>
                <span>{item.hint}</span>
              </label>
            ))}
          </div>

          {method === "pix" ? (
            <div className="plan-pay-box">
              <p>Pix copia e cola. Depois de pagar, confirme abaixo para ativar o Membro nesta conta.</p>
              <code>TTP-MEMBRO-{interval === "year" ? "ANO" : "MES"}-{money(price).replace(/\s/g, "")}</code>
            </div>
          ) : null}
          {method === "boleto" ? (
            <div className="plan-pay-box">
              <p>Boleto com vencimento em 3 dias úteis. Confirme quando o pagamento entrar.</p>
              <code>34191.79001 01043.510047 91020.150008 1 75870000{String(price).padStart(8, "0")}</code>
            </div>
          ) : null}
          {method === "paypal" ? (
            <div className="plan-pay-box">
              <p>Você confirma aqui e a cobrança segue pelo PayPal no valor do ciclo escolhido.</p>
            </div>
          ) : null}
          {needsCard ? <CardFields label={method === "debit" ? "Cartão de débito" : "Cartão de crédito"} onReady={setCardOk} /> : null}

          {status ? <p className="account-toast" role="status">{status}</p> : null}

          <div className="flow-actions">
            <button className="btn btn-primary" type="button" onClick={() => void pay()} disabled={busy}>
              {busy ? "Ativando." : member ? "Trocar cobrança" : `Ativar Membro · ${money(price)}`}
            </button>
            {member ? (
              <button className="btn btn-line" type="button" onClick={() => void backToFree()} disabled={busy}>
                Voltar ao Free
              </button>
            ) : (
              <a className="btn btn-line" href="/conta">
                Continuar no Free
              </a>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
