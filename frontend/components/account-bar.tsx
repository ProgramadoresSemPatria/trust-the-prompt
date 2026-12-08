"use client";

import { useEffect, useState } from "react";
import { API_BASE, PROFILE_EVENT, accessToken, currentUser, loginUrl, logout, type Profile } from "@/lib/auth";

export function AccountBar({ compact = false }: { compact?: boolean }) {
  const [user, setUser] = useState<Profile | null>(null);
  const [ready, setReady] = useState(false);
  const [avatar, setAvatar] = useState("");

  useEffect(() => {
    function sync() {
      const next = currentUser();
      setUser(next);
      setReady(true);
      if (!next?.card?.has_avatar) {
        setAvatar("");
        return;
      }
      const token = accessToken();
      if (!token) return;
      fetch(`${API_BASE}/api/v1/me/avatar`, {
        headers: { Authorization: `Bearer ${token}` },
      })
        .then((response) => (response.ok ? response.blob() : null))
        .then((blob) => {
          if (blob) setAvatar(URL.createObjectURL(blob));
        });
    }
    sync();
    window.addEventListener(PROFILE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(PROFILE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  if (!ready) return <span className="account-bar" />;

  if (!user) {
    return (
      <a className={compact ? undefined : "entrar"} href={loginUrl()}>
        Entrar
      </a>
    );
  }

  const first = user.full_name.trim().split(/\s+/)[0] || user.full_name;

  function confirmLogout() {
    const inExam = window.location.pathname.startsWith("/prova");
    const message = inExam
      ? "Sair agora fecha a sessão. A prova em andamento continua na conta, mas você precisa entrar de novo para retomar."
      : "Sair fecha a sessão neste navegador.";
    if (!window.confirm(message)) return;
    void logout();
  }

  return (
    <div className="account-bar">
      {avatar ? <img className="account-bar-photo" src={avatar} alt="" /> : null}
      <span>{first}</span>
      <a href="/conta">Conta</a>
      <button type="button" onClick={confirmLogout}>
        Sair
      </button>
    </div>
  );
}
