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

function alignedPlanFeatures(plan: CatalogPlan) {
  const intervalFeature = plan.features.find((feature) => /avaliação por trilha/i.test(feature));
  const certificateFeature = plan.features.find((feature) => /certificado e ranking/i.test(feature));
  const profileFeature = plan.features.find((feature) => /perfil público/i.test(feature));
  const studyFeature = plan.features.find((feature) => /trilha de estudos/i.test(feature));
  const aligned = [
    certificateFeature ? { id: "certificate-ranking", label: "Certificado e ranking", marker: "=", startsDifference: false } : null,
    profileFeature ? { id: "public-profile", label: "Perfil público, foto e currículo", marker: "=", startsDifference: false } : null,
    intervalFeature ? {
      id: "assessment-frequency",
      label: `Uma avaliação por trilha a cada ${plan.wait_days} dias`,
      marker: plan.study_path ? "+" : "•",
      startsDifference: true,
    } : null,
    studyFeature ? {
      id: "study-path",
      label: plan.study_path ? "Trilha de estudos após a avaliação" : "Sem trilha de estudos após a nota",
      marker: plan.study_path ? "+" : "•",
      startsDifference: false,
    } : null,
  ].filter((feature): feature is { id: string; label: string; marker: string; startsDifference: boolean } => Boolean(feature));
  const knownFeature = (feature: string) =>
    /avaliação por trilha|certificado e ranking|perfil público|trilha de estudos/i.test(feature);
  return [
    ...aligned,
    ...plan.features
      .filter((feature) => !knownFeature(feature))
      .map((feature, index) => ({ id: `other-${index}`, label: feature, marker: "•", startsDifference: false })),
  ];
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
      <p>Demonstração: os dados digitados no {label.toLowerCase()} não são enviados nem usados para cobrança.</p>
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
            <a className="plan-account-link" href="/conta">Conta</a>
            <AccountBar compact />
          </div>
        </div>
      </header>
      <div className="wrap plan-page">
        <div className="plan-overview">
          <header className="plan-head">
            <p className="kicker">Assinatura</p>
            <h1>O plano muda o ritmo, não a prova.</h1>
            <p>
              Free e Membro fazem a mesma avaliação. Muda o intervalo entre tentativas e se a trilha de estudos abre
              depois da nota.
            </p>
          </header>
          <aside className="plan-current" aria-label="Plano atual">
            <p className="plan-card-kicker">Seu plano atual</p>
            {user ? (
              <>
                <div className="plan-current-value"><PlanChip plan={user.plan} /><strong>{user.plan === "member" ? "Acesso Membro" : "Acesso Free"}</strong></div>
                <p>{user.plan === "member" ? user.plan_interval === "year" ? "Cobrança anual" : "Cobrança mensal" : "Sem cobrança"}</p>
              </>
            ) : (
              <p>Entre na conta para conferir seu plano. <a href={loginUrl("/planos")}>Entrar</a></p>
            )}
          </aside>
        </div>

        <section className="plan-comparison" id="planos" aria-labelledby="plan-comparison-title">
          <div className="plan-section-heading">
            <div><p className="kicker">01 / Comparação</p><h2 id="plan-comparison-title">Escolha o seu ritmo.</h2></div>
            <p>Compare os benefícios e selecione o plano que combina com a sua frequência.</p>
          </div>
          <div className="plan-grid">
            {plans.map((item) => {
              const on = Boolean(user && user.plan === item.id);
              const annualSavings = item.price_month * 12 - item.price_year;
              const savingsPercent = item.price_month > 0
                ? Math.round((annualSavings / (item.price_month * 12)) * 100)
                : 0;
              return (
                <article key={item.id} className={`plan-card${on ? " is-on" : ""}${item.id === "member" ? " is-member" : ""}`}>
                  <p className="plan-card-kicker">{on ? "Seu plano atual" : item.name}</p>
                  <h3>{item.name}</h3>
                  <p className="plan-price">
                    {item.id === "free" ? (
                      <><b>{money(0)}</b><span>para sempre</span></>
                    ) : interval === "year" ? (
                      <><b>{money(item.price_year)}</b><span>/ ano</span></>
                    ) : (
                      <><b>{money(item.price_month)}</b><span>/ mês</span></>
                    )}
                  </p>
                  {item.id === "member" ? (
                    <p className="plan-year">
                      {interval === "year"
                        ? <>Equivale a {money(Math.round(item.price_year / 12))}/mês{annualSavings > 0 ? ` · economize ${money(annualSavings)} (${savingsPercent}%)` : ""}</>
                        : <>ou {money(item.price_year)}/ano{annualSavings > 0 ? ` · economize ${money(annualSavings)} (${savingsPercent}%)` : ""}</>}
                    </p>
                  ) : <p className="plan-year">Sem cobrança</p>}
                  <ul>
                    {alignedPlanFeatures(item).map((feature) => (
                      <li key={feature.id} className={feature.startsDifference ? "is-difference-start" : undefined}>
                        <span className={`plan-feature-marker${feature.marker === "+" ? " is-improvement" : feature.marker === "=" ? " is-shared" : " is-bullet"}`} aria-hidden="true">
                          {feature.marker}
                        </span>
                        <span>{feature.label}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="plan-card-actions">
                    {on && item.id === "member" ? (
                      <a className="btn btn-primary" href="#pagar">Gerenciar cobrança <span aria-hidden="true">↓</span></a>
                    ) : on ? (
                      <button className="btn btn-line" type="button" disabled aria-current="true">Seu plano atual</button>
                    ) : item.id === "member" ? (
                      <a className="btn btn-primary" href="#pagar">Escolher Membro <span aria-hidden="true">↓</span></a>
                    ) : member ? (
                      <button className="btn btn-line" type="button" onClick={() => void backToFree()} disabled={busy}>Voltar ao Free</button>
                    ) : (
                      <a className="btn btn-line" href="/conta">Continuar no Free</a>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        <section className="plan-checkout-section" aria-labelledby="plan-checkout-title">
          <div className="plan-section-heading">
            <div><p className="kicker">02 / Assinatura</p><h2 id="plan-checkout-title">Configure o Membro.</h2></div>
            <p>Escolha o ciclo e a forma de pagamento. Confira o resumo antes de ativar.</p>
          </div>
          <div className="plan-pay exam-card" id="pagar">
            <p className="plan-payment-demo-note"><strong>Modo de demonstração</strong> · Nenhuma cobrança real é processada. Ao ativar, o plano é atualizado apenas nesta demonstração.</p>
            <div className="plan-checkout-grid">
              <div className="plan-checkout-options">
                <section className="plan-step" aria-labelledby="billing-step-title">
                  <p className="plan-step-kicker" id="billing-step-title">01 · Ciclo de cobrança</p>
                  <div className="plan-intervals" role="group" aria-label="Ciclo de cobrança">
                    {intervals.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={interval === item.id}
                        className={interval === item.id ? "is-on" : undefined}
                        onClick={() => setInterval(item.id as "month" | "year")}
                      >
                        <strong>{item.label}</strong>
                        <span>{item.hint}</span>
                      </button>
                    ))}
                  </div>
                </section>
                <section className="plan-step" aria-labelledby="payment-step-title">
                  <p className="plan-step-kicker" id="payment-step-title">02 · Forma de pagamento</p>
                  <div className="plan-methods" role="radiogroup" aria-label="Forma de pagamento">
                    {methods.map((item) => (
                      <label key={item.id} className={method === item.id ? "is-on" : undefined}>
                        <input type="radio" name="method" checked={method === item.id} onChange={() => setMethod(item.id)} />
                        <strong>{item.label}</strong>
                        <span>{item.hint}</span>
                      </label>
                    ))}
                  </div>
                </section>
              </div>

              <aside className="plan-summary" aria-label="Resumo e ativação do plano">
                <p className="plan-card-kicker">03 · Revisar e ativar</p>
                <h3>Membro</h3>
                <p className="plan-summary-price">{money(price)} <span>/ {interval === "year" ? "ano" : "mês"}</span></p>
                <p className="plan-summary-cycle">
                  {interval === "year"
                    ? "Cobrança anual. Equivale a 12 meses pelo preço de 10."
                    : "Cobrança mensal, renovada a cada 30 dias."}
                </p>

                {method === "pix" ? (
                  <div className="plan-pay-box">
                    <p>Esta demonstração não fornece um código Pix nem processa transferências.</p>
                  </div>
                ) : null}
                {method === "boleto" ? (
                  <div className="plan-pay-box">
                    <p>Referência ilustrativa — não é um boleto pagável.</p>
                    <code>34191.79001 01043.510047 91020.150008 1 75870000{String(price).padStart(8, "0")}</code>
                  </div>
                ) : null}
                {method === "paypal" ? (
                  <div className="plan-pay-box"><p>Demonstração: nenhuma cobrança é enviada ao PayPal.</p></div>
                ) : null}
                {needsCard ? <CardFields label={method === "debit" ? "Cartão de débito" : "Cartão de crédito"} onReady={setCardOk} /> : null}

                {status ? <p className="plan-feedback" role="status">{status}</p> : null}
                <div className="flow-actions plan-summary-actions">
                  <button className="btn btn-primary" type="button" onClick={() => void pay()} disabled={busy}>
                    {busy ? "Ativando…" : member ? "Trocar cobrança" : `Ativar Membro · ${money(price)}`}
                  </button>
                </div>
              </aside>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
