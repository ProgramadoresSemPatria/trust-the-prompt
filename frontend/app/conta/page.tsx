"use client";

import { AccountBar } from "@/components/account-bar";
import { useState } from "react";
import { AccountEditPanel } from "@/components/account/account-edit-panel";
import { AccountHero } from "@/components/account/account-hero";
import { AssessmentHistory } from "@/components/account/assessment-history";
import { AssessmentInProgress } from "@/components/account/assessment-in-progress";
import { CertificateCard } from "@/components/account/certificate-card";
import { Competencies } from "@/components/account/competencies";
import { PublicProfileForm } from "@/components/account/public-profile-form";
import { useAccount } from "@/components/account/use-account";

export default function ContaPage() {
  const account = useAccount();
  const [editPanelOpen, setEditPanelOpen] = useState(false);
  const activeAttempt = account.attempts.find((attempt) => attempt.quiz_id === account.activeAssessment?.quizId)
    || account.attempts.find((attempt) => attempt.status === "in_progress");

  return (
    <main className="flow exam">
      <header className="exam-bar">
        <div className="wrap exam-bar-inner">
          <a className="logo" href="/home">
            <img src="/images/brand/lantern.svg" alt="" width={22} height={22} />
            Trust the Prompt
          </a>
          <AccountBar compact profile={account.user} avatarUrl={account.avatarUrl} />
        </div>
      </header>
      <div className="wrap account-page">
        {account.loading ? <p className="account-toast" role="status">Carregando sua conta…</p> : null}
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
            <Competencies areas={account.certificate?.payload?.areas || []} loading={account.loading} error={account.certificateError} />
            <CertificateCard certificate={account.certificate} error={account.certificateError} onCopy={account.copyCertificateLink} />
            <section className="account-v2-section" id="historico">
              <div className="account-v2-heading">
                <div><p className="account-v2-kicker">05 / Histórico</p><h2>Cada prova conta.</h2></div>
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
