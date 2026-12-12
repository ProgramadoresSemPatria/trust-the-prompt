import { TRACK_LABEL } from "./account-format";

export type PublicCertificate = {
  id: string;
  track: string;
  level?: string | null;
  score?: number | null;
  issued_at?: string | null;
  valid_until?: string | null;
  status: "valid" | "expired";
};

function issuedTimestamp(certificate: PublicCertificate) {
  const timestamp = Date.parse(certificate.issued_at || "");
  return Number.isNaN(timestamp) ? 0 : timestamp;
}

function scoreValue(certificate: PublicCertificate) {
  return certificate.score ?? Number.NEGATIVE_INFINITY;
}

export function selectPublicCertificates(certificates: PublicCertificate[]) {
  const byTrack = new Map<string, PublicCertificate[]>();

  for (const certificate of certificates) {
    const trackLabel = TRACK_LABEL[certificate.track] || certificate.track;
    const trackKey = trackLabel.trim().toLocaleLowerCase("pt-BR");
    const group = byTrack.get(trackKey) || [];
    group.push(certificate);
    byTrack.set(trackKey, group);
  }

  return [...byTrack.values()]
    .map((group) => {
      const valid = group.filter((certificate) => certificate.status === "valid");
      const candidates = valid.length ? valid : group;
      return [...candidates].sort((a, b) =>
        scoreValue(b) - scoreValue(a) || issuedTimestamp(b) - issuedTimestamp(a),
      )[0];
    })
    .sort((a, b) => issuedTimestamp(b) - issuedTimestamp(a));
}
