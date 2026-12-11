"use client";

type KycStatus = "unverified" | "pending" | "verified" | "declined";

function displayStatus(status?: string, verified?: boolean): KycStatus {
  if (verified) return "verified";
  switch (status) {
    case "unverified":
    case "pending":
    case "verified":
    case "declined":
      return status;
    default:
      return "pending";
  }
}

export function IdentityVerification({
  status,
  verified,
  starting,
  refreshing,
  checkingReturn,
  feedback,
  onStart,
  onRefresh,
}: {
  status?: string;
  verified?: boolean;
  starting: boolean;
  refreshing: boolean;
  checkingReturn: boolean;
  feedback: string;
  onStart: () => void;
  onRefresh: () => void;
}) {
  const currentStatus = displayStatus(status, verified);

  return (
    <section className="account-kyc" aria-labelledby="account-kyc-title">
      <div className="account-kyc-copy">
        <p className="account-v2-kicker">Verificação opcional</p>
        <h2 id="account-kyc-title">Verificação de identidade</h2>
        {currentStatus === "unverified" ? (
          <p>A verificação é feita pela Didit com documento e selfie. O Trust the Prompt não guarda seu documento nem sua foto.</p>
        ) : null}
        {currentStatus === "pending" ? (
          <p role="status">
            Verificação em andamento{checkingReturn ? ". Estamos aguardando a confirmação da Didit." : "."}
          </p>
        ) : null}
        {currentStatus === "verified" ? <p>Identidade verificada</p> : null}
        {currentStatus === "declined" ? <p>Não foi possível verificar sua identidade.</p> : null}
        {feedback ? <p className="account-kyc-feedback" role="alert">{feedback}</p> : null}
      </div>

      <div className="account-kyc-actions">
        {currentStatus === "unverified" || currentStatus === "declined" ? (
          <button className="btn btn-primary" type="button" onClick={onStart} disabled={starting}>
            {starting ? "Conectando à Didit…" : currentStatus === "declined" ? "Tentar novamente" : "Verificar identidade"}
          </button>
        ) : null}
        {currentStatus === "pending" ? (
          <button className="btn btn-line" type="button" onClick={onRefresh} disabled={refreshing || checkingReturn}>
            {checkingReturn || refreshing ? "Atualizando status…" : "Atualizar status"}
          </button>
        ) : null}
        {currentStatus === "verified" ? <span className="account-kyc-badge">Identidade verificada</span> : null}
      </div>
    </section>
  );
}
