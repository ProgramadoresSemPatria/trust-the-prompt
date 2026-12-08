"use client";

import { useState } from "react";

export function PasswordField({
  label,
  value,
  onChange,
  minLength,
  required = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  minLength?: number;
  required?: boolean;
}) {
  const [show, setShow] = useState(false);
  return (
    <label className="password-field">
      {label}
      <span className="password-field-row">
        <input
          type={show ? "text" : "password"}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          required={required}
          minLength={minLength}
        />
        <button type="button" onClick={() => setShow((current) => !current)}>
          {show ? "Ocultar" : "Mostrar"}
        </button>
      </span>
    </label>
  );
}
