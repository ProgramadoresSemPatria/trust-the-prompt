"use client";

const DEFAULT_AVATAR = "/images/brand/avatar-default.svg";

export function AvatarControl({
  avatarUrl,
  busy,
  onUpload,
}: {
  avatarUrl: string;
  busy: boolean;
  onUpload: (file: File) => Promise<void>;
}) {
  return (
    <div className="account-photo-edit">
      <img className="account-photo" src={avatarUrl || DEFAULT_AVATAR} alt="" />
      <label>
        {busy ? "..." : avatarUrl ? "Trocar" : "Foto"}
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          hidden
          disabled={busy}
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) void onUpload(file);
          }}
        />
      </label>
    </div>
  );
}
