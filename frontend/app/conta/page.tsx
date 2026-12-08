"use client";

import { AccountBar } from "@/components/account-bar";
import { AccountDetailsForm } from "@/components/account/account-details-form";
import { AccountHero } from "@/components/account/account-hero";
import { AssessmentHistory } from "@/components/account/assessment-history";
import { AssessmentInProgress } from "@/components/account/assessment-in-progress";
import { CertificateCard } from "@/components/account/certificate-card";
import { Competencies } from "@/components/account/competencies";
import { PasswordForm } from "@/components/account/password-form";
import { PrivacySettings } from "@/components/account/privacy-settings";
import { PublicProfileForm } from "@/components/account/public-profile-form";
import { useAccount } from "@/components/account/use-account";

export default function ContaPage() {
  const account = useAccount();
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
            />

            <section className="account-v2-section account-v2-profile-section" id="perfil-extraido">
              <div className="account-v2-heading">
                <div><p className="account-v2-kicker">01 / Perfil extraído</p><h2>O que entendemos.</h2></div>
                <p>Uma leitura concisa dos dados profissionais que você escolheu compartilhar.</p>
              </div>
              <div className="account-split">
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
                <div className="account-stack">
                  <AccountDetailsForm
                    name={account.draft.fullName}
                    email={account.user.email || ""}
                    busy={Boolean(account.busy.name)}
                    onNameChange={account.setFullName}
                    onSave={account.saveName}
                  />
                  <PasswordForm busy={Boolean(account.busy.password)} onSave={account.savePassword} />
                </div>
              </div>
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
            <PrivacySettings
              termsVersion={account.user.consents?.[0]?.policy_version}
              acceptedAt={account.user.consents?.[0]?.accepted_at}
            />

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
