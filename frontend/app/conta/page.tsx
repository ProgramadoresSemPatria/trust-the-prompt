"use client";

import { AccountBar } from "@/components/account-bar";
import { InternalBackButton } from "@/components/navigation/route-history";
import { AccountEditPanel } from "@/components/account/account-edit-panel";
import { IdentityVerification } from "@/components/account/identity-verification";
import { AccountHero } from "@/components/account/account-hero";
import { AssessmentHistory } from "@/components/account/assessment-history";
import { AssessmentInProgress } from "@/components/account/assessment-in-progress";
import { CertificateCard } from "@/components/account/certificate-card";
import { Competencies } from "@/components/account/competencies";
import { PublicProfileForm } from "@/components/account/public-profile-form";
import { useAccount } from "@/components/account/use-account";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

export default function ContaPage() {
  const account = useAccount();
  const router = useRouter();
  const [editPanelOpen, setEditPanelOpen] = useState(false);
  const [checkingDiditReturn, setCheckingDiditReturn] = useState(false);
  const [shouldPollKyc, setShouldPollKyc] = useState(false);
  const [certificateScrollRequest, setCertificateScrollRequest] = useState<{ id: string } | null>(null);
  const [highlightedCertificateId, setHighlightedCertificateId] = useState<string | null>(null);
  const [certificateNavigationMessage, setCertificateNavigationMessage] = useState("");
  const diditReturnHandled = useRef(false);
  const hasScrolledRef = useRef(false);
  const highlightTimerRef = useRef<number | null>(null);

  useEffect(() => () => {
    if (highlightTimerRef.current !== null) window.clearTimeout(highlightTimerRef.current);
  }, []);

  useEffect(() => {
    if (diditReturnHandled.current) return;
    const returnUrl = new URL(window.location.href);
    const returnedFromDidit = returnUrl.searchParams.has("verificationSessionId") || returnUrl.searchParams.has("status");
    if (!returnedFromDidit) return;

    diditReturnHandled.current = true;
    returnUrl.searchParams.delete("verificationSessionId");
    returnUrl.searchParams.delete("status");
    router.replace(`${returnUrl.pathname}${returnUrl.search}${returnUrl.hash}`, { scroll: false });
    setCheckingDiditReturn(true);
    setShouldPollKyc(true);
  }, [router]);

  useEffect(() => {
    if (!shouldPollKyc) return;
    let cancelled = false;
    let timeout: number | undefined;
    const startedAt = Date.now();

    const poll = async () => {
      try {
        while (!cancelled && Date.now() - startedAt < 30_000) {
          const status = await account.refreshKycStatus();
          if (status && status !== "pending") break;
          const remaining = 30_000 - (Date.now() - startedAt);
          if (remaining <= 0) break;
          await new Promise<void>((resolve) => {
            timeout = window.setTimeout(resolve, Math.min(3_000, remaining));
          });
        }
      } finally {
        if (!cancelled) setCheckingDiditReturn(false);
      }
    };

    void poll();
    return () => {
      cancelled = true;
      if (timeout !== undefined) window.clearTimeout(timeout);
    };
  }, [account.refreshKycStatus, shouldPollKyc]);

  useEffect(() => {
    if (hasScrolledRef.current) return;
    const url = new URL(window.location.href);
    const certificateId = url.searchParams.get("certificate");
    const targetId = url.hash.slice(1);
    if (!certificateId && targetId !== "certificado" && targetId !== "historico" && targetId !== "avaliacao-em-andamento") return;
    if (account.loading || account.certificatesLoading) return;

    let frame = 0;
    let attempts = 0;
    const scrollToTarget = () => {
      const target = certificateId
        ? document.getElementById(`certificado-${certificateId}`)
        : document.getElementById(targetId);
      if (target) {
        hasScrolledRef.current = true;
        target.scrollIntoView({ behavior: "smooth", block: certificateId ? "center" : "start" });
        if (certificateId) {
          setHighlightedCertificateId(certificateId);
          highlightTimerRef.current = window.setTimeout(() => {
            setHighlightedCertificateId(null);
            highlightTimerRef.current = null;
          }, 2_500);
        }
        url.searchParams.delete("certificate");
        url.hash = "";
        window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
        return;
      }
      attempts += 1;
      if (attempts < 12) {
        frame = window.requestAnimationFrame(scrollToTarget);
      } else if (certificateId) {
        hasScrolledRef.current = true;
        document.getElementById("certificado")?.scrollIntoView({ behavior: "smooth", block: "start" });
        setCertificateNavigationMessage("Este certificado não está disponível nesta conta.");
        url.searchParams.delete("certificate");
        url.hash = "";
        window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
      }
    };

    frame = window.requestAnimationFrame(scrollToTarget);
    return () => window.cancelAnimationFrame(frame);
  }, [account.certificatesLoading, account.loading, account.user]);

  useEffect(() => {
    if (!certificateScrollRequest || account.loading || account.certificatesLoading) return;
    const frame = window.requestAnimationFrame(() => {
      const target = document.getElementById(`certificado-${certificateScrollRequest.id}`);
      if (target) {
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        setHighlightedCertificateId(certificateScrollRequest.id);
        if (highlightTimerRef.current !== null) window.clearTimeout(highlightTimerRef.current);
        highlightTimerRef.current = window.setTimeout(() => {
          setHighlightedCertificateId(null);
          highlightTimerRef.current = null;
        }, 2_500);
      } else {
        document.getElementById("certificado")?.scrollIntoView({ behavior: "smooth", block: "start" });
        setCertificateNavigationMessage("Este certificado não está disponível nesta conta.");
      }
      setCertificateScrollRequest(null);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [account.certificatesLoading, account.loading, certificateScrollRequest]);

  const showCertificate = (id: string) => {
    setCertificateNavigationMessage("");
    setCertificateScrollRequest({ id });
  };

  const activeAttempt = account.attempts.find((attempt) => attempt.quiz_id === account.activeAssessment?.quizId)
    || account.attempts.find((attempt) => attempt.status === "in_progress");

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
          <AccountBar compact profile={account.user} avatarUrl={account.avatarUrl} />
        </div>
      </header>
      <div className="wrap account-page">
        {account.loading ? <p className="account-toast" role="status">Carregando sua conta e certificados…</p> : null}
        {account.accountError ? <p className="account-toast" role="alert">{account.accountError}</p> : null}
        {account.status ? <p className="account-toast" role="status">{account.status}</p> : null}

        {account.user && account.draft ? (
          <>
            <AccountHero
              user={account.user}
              displayName={account.draft.fullName.trim() || account.user.full_name || "Sua conta"}
              avatarUrl={account.avatarUrl}
              avatarBusy={Boolean(account.busy.avatar)}
              onAvatarUpload={account.saveAvatar}
              onAvatarRemove={account.removeAvatar}
              onCopyLink={account.copyLink}
              editPanelOpen={editPanelOpen}
              onEditPanelToggle={() => setEditPanelOpen((open) => !open)}
            />

            <AccountEditPanel
              open={editPanelOpen}
              name={account.draft.fullName}
              email={account.user.email || ""}
              nameBusy={Boolean(account.busy.name)}
              passwordBusy={Boolean(account.busy.password)}
              nameFeedback={account.nameFeedback}
              passwordFeedback={account.passwordFeedback}
              onNameChange={account.setFullName}
              onSaveName={account.saveName}
              onSavePassword={account.savePassword}
              onClose={() => setEditPanelOpen(false)}
            />

            {account.user.kyc_verified !== true ? (
              <IdentityVerification
                status={account.user.kyc_status}
                verified={account.user.kyc_verified}
                starting={Boolean(account.busy.kyc)}
                refreshing={Boolean(account.busy.kycRefresh)}
                checkingReturn={checkingDiditReturn}
                feedback={account.kycFeedback}
                onStart={() => void account.startIdentityVerification()}
                onRefresh={() => void account.refreshKycStatus()}
              />
            ) : null}

            <section className="account-v2-section account-v2-profile-section" id="perfil-extraido">
              <div className="account-v2-heading">
                <div><p className="account-v2-kicker">01 / Perfil público</p><h2>Seu perfil público.</h2></div>
                <p>Escolha o que aparece para quem abrir o seu link.</p>
              </div>
              <PublicProfileForm
                draft={account.draft.card}
                hasCv={Boolean(account.user.card?.has_cv)}
                cardBusy={Boolean(account.busy.card)}
                cvUploadBusy={Boolean(account.busy.cv)}
                cvDownloadBusy={Boolean(account.busy.cvDownload)}
                onDraftChange={account.updateCardDraft}
                onSave={account.savePublicProfile}
                onCvUpload={account.saveCv}
                onCvDownload={account.downloadCv}
                onCvRemove={account.removeCv}
              />
            </section>

            <AssessmentInProgress
              active={account.activeAssessment}
              attempt={activeAttempt}
              error={account.activeAssessmentError}
              busy={Boolean(account.busy.resume || account.busy.abandon)}
              onContinue={account.resumeAttempt}
              onAbandon={account.abandonAttempt}
            />
            <Competencies
              areas={account.certificate?.payload?.areas || []}
              loading={account.loading}
              error={account.certificates.length ? "" : account.certificateError}
            />
            <CertificateCard
              certificates={account.certificates}
              highlightedCertificateId={highlightedCertificateId}
              navigationMessage={certificateNavigationMessage}
              error={account.certificateError || account.historyError}
              loading={account.certificatesLoading}
              identityVerified={account.user.kyc_verified === true}
              showPdfDownload
              pdfBusy={Boolean(account.busy.certificatePdf)}
              onCopy={account.copyCertificateLink}
              onDownloadPdf={account.downloadCertificate}
            />
            <section className="account-v2-section" id="historico">
              <div className="account-v2-heading">
                <div><p className="account-v2-kicker">05 / Histórico</p><h2>Histórico de avaliações</h2></div>
                <p>Todas as tentativas feitas nesta conta, do início ao resultado.</p>
              </div>
              <AssessmentHistory
                attempts={account.attempts}
                locks={account.locks}
                error={account.historyError}
                historyBusy={Boolean(account.busy.history)}
                abandonBusy={Boolean(account.busy.abandon)}
                onRetry={account.retryHistory}
                onResume={account.resumeAttempt}
                onAbandon={account.abandonAttempt}
                onShowCertificate={showCertificate}
              />
            </section>
          </>
        ) : null}

        {!account.loading && !account.user && !account.accountError ? (
          <p className="account-toast" role="alert">Não foi possível carregar os dados da conta.</p>
        ) : null}

        <p className="account-legal">
          <a href="/termos">Termos</a> · <a href="/privacidade">Privacidade</a> · <a href="/ia">Uso de IA</a>
        </p>
      </div>
    </main>
  );
}
