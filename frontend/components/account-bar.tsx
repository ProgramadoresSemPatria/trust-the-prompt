"use client";

import { useEffect, useRef, useState } from "react";
import { PlanChip } from "@/components/plan-chip";
import { fetchMe } from "@/lib/api";
import { API_BASE, PROFILE_EVENT, accessToken, currentUser, loginUrl, logout, saveProfile, type Profile } from "@/lib/auth";

const DEFAULT_AVATAR = "/images/brand/avatar-default.svg";

type AccountBarProps = {
  compact?: boolean;
  profile?: Profile | null;
  avatarUrl?: string;
};

export function AccountBar({ compact = false, profile, avatarUrl }: AccountBarProps) {
  const externallyManaged = profile !== undefined;
  const [user, setUser] = useState<Profile | null>(null);
  const [ready, setReady] = useState(false);
  const [avatar, setAvatar] = useState("");
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (externallyManaged) return;
    let alive = true;
    let objectUrl = "";
    function sync() {
      const next = currentUser();
      setUser(next);
      setReady(true);
      if (!next?.card?.has_avatar) {
        if (objectUrl) URL.revokeObjectURL(objectUrl);
        objectUrl = "";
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
          if (!alive || !blob) return;
          if (objectUrl) URL.revokeObjectURL(objectUrl);
          objectUrl = URL.createObjectURL(blob);
          setAvatar(objectUrl);
        });
    }
    sync();
    if (accessToken() && currentUser()?.plan == null) {
      fetchMe().then((payload) => {
        if (!alive || payload.error) return;
        saveProfile(payload);
        setUser(payload);
      });
    }
    window.addEventListener(PROFILE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      alive = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      window.removeEventListener(PROFILE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, [externallyManaged]);

  useEffect(() => {
    if (!open) return;
    function onPointer(event: MouseEvent) {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if ((!externallyManaged && !ready) || (externallyManaged && !profile)) return <span className="account-bar" />;

  const activeUser = externallyManaged ? profile : user;
  if (!activeUser) {
    return (
      <a className={compact ? undefined : "entrar"} href={loginUrl()}>
        Entrar
      </a>
    );
  }

  const first = activeUser.full_name.trim().split(/\s+/)[0] || activeUser.full_name;

  function confirmLogout() {
    setOpen(false);
    const inExam = window.location.pathname.startsWith("/prova");
    const message = inExam
      ? "Sair agora fecha a sessão. A prova em andamento continua na conta, mas você precisa entrar de novo para retomar."
      : "Sair fecha a sessão neste navegador.";
    if (!window.confirm(message)) return;
    void logout();
  }

  return (
    <div className={`account-bar${compact ? " is-compact" : ""}`} ref={box}>
      <PlanChip plan={activeUser.plan} />
      <button
        type="button"
        className="account-avatar"
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label={first ? `Conta de ${first}` : "Conta"}
        onClick={() => setOpen((value) => !value)}
      >
        <img src={(externallyManaged ? avatarUrl : avatar) || DEFAULT_AVATAR} alt="" />
      </button>
      {open ? (
        <div className="account-menu" role="menu">
          <p className="account-menu-name">{first}</p>
          <a href="/conta" role="menuitem" onClick={() => setOpen(false)}>
            Conta
          </a>
          <a href="/planos" role="menuitem" onClick={() => setOpen(false)}>
            Plano
          </a>
          <button type="button" role="menuitem" onClick={confirmLogout}>
            Sair
          </button>
        </div>
      ) : null}
    </div>
  );
}
