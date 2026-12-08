"use client";

import { AccountBar } from "@/components/account-bar";
import { AccountDetailsForm } from "@/components/account/account-details-form";
import { AccountHero } from "@/components/account/account-hero";
import { AssessmentHistory } from "@/components/account/assessment-history";
import { PasswordForm } from "@/components/account/password-form";
import { PublicProfileForm } from "@/components/account/public-profile-form";
import { useAccount } from "@/components/account/use-account";

export default function ContaPage() {
  const account = useAccount();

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
