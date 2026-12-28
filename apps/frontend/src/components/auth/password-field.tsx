"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";

/** A password box with a button to read what was typed. `minLength` marks a new password. */
export function PasswordField({
  id,
  label,
  value,
  onChange,
  minLength,
  aside,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  minLength?: number;
  aside?: React.ReactNode;
}) {
  const [visible, setVisible] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={id} className="label">{label}</label>
        {aside}
      </div>
      <div className="relative">
        <input
          id={id}
          type={visible ? "text" : "password"}
          className="field pr-12"
          required
          minLength={minLength}
          autoComplete={minLength ? "new-password" : "current-password"}
          autoCapitalize="none"
          spellCheck={false}
          aria-describedby={minLength ? `${id}-hint` : undefined}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="button"
          aria-label={visible ? "Hide what I typed" : "Show what I typed"}
          onClick={() => setVisible(!visible)}
          className="absolute right-1 top-1 grid h-9 w-9 place-items-center rounded-xl text-muted hover:bg-fill hover:text-ink"
        >
          <Icon className="h-4 w-4" aria-hidden />
        </button>
      </div>
      {minLength ? (
        <p id={`${id}-hint`} className="mt-1.5 text-xs text-muted">At least {minLength} characters</p>
      ) : null}
    </div>
  );
}
