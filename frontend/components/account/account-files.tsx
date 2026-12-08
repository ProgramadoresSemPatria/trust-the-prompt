"use client";

export function AccountFiles({
  hasCv,
  uploadBusy,
  downloadBusy,
  onUpload,
  onDownload,
  onRemove,
}: {
  hasCv: boolean;
  uploadBusy: boolean;
  downloadBusy: boolean;
  onUpload: (file: File) => Promise<void>;
  onDownload: () => Promise<void>;
  onRemove: () => Promise<void>;
}) {
  return (
    <>
      <div className="account-file-row">
        <label className="btn btn-line">
          {uploadBusy ? "Enviando" : hasCv ? "Trocar currículo" : "Enviar currículo PDF"}
          <input
            type="file"
            accept="application/pdf"
            hidden
            disabled={uploadBusy || downloadBusy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) void onUpload(file);
            }}
          />
        </label>
        {hasCv ? (
          <>
            <button className="btn btn-line" type="button" onClick={() => void onDownload()} disabled={uploadBusy || downloadBusy}>
              {downloadBusy ? "Carregando" : "Baixar PDF"}
            </button>
            <button className="btn btn-line" type="button" onClick={() => void onRemove()} disabled={uploadBusy || downloadBusy}>
              Remover PDF
            </button>
          </>
        ) : null}
      </div>
      <p className="quiz-note">Foto até 2 MB. Currículo em PDF até 5 MB.</p>
    </>
  );
}
