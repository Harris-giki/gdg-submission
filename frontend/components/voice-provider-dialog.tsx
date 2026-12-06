"use client";

import { useEffect } from "react";
import { X } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";

export type VoiceProvider = "openai" | "google";

const OPTIONS: {
  id: VoiceProvider;
  title: string;
  subtitle: string;
  detail: string;
}[] = [
  {
    id: "openai",
    title: "OpenAI voice",
    subtitle: "Speech-to-text, LLM and voice as three models",
    detail: "gpt-4o-transcribe · gpt-5.4-mini · gpt-4o-mini-tts",
  },
  {
    id: "google",
    title: "Google voice",
    subtitle: "One Gemini Live model that hears and speaks",
    detail: "Gemini Live native audio on Google Cloud",
  },
];

interface VoiceProviderDialogProps {
  open: boolean;
  onSelect: (provider: VoiceProvider) => void;
  onClose: () => void;
}

export function VoiceProviderDialog({
  open,
  onSelect,
  onClose,
}: VoiceProviderDialogProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="voice-provider-title"
        className="bg-background border-separator1 relative w-full max-w-md rounded-lg border p-6 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="text-muted-foreground hover:text-foreground absolute top-4 right-4 cursor-pointer"
        >
          <X className="size-5" />
        </button>
        <h2
          id="voice-provider-title"
          className="text-foreground text-lg font-semibold"
        >
          Choose a voice for Rahbar
        </h2>
        <p className="text-muted-foreground mt-1 text-sm">
          Both speak Urdu and Pashto and file your return the same way.
        </p>
        <div className="mt-5 flex flex-col gap-3">
          {OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => onSelect(option.id)}
              className={cn(
                "bg-card border-separator1 flex cursor-pointer flex-col gap-1 rounded-lg border p-4 text-left transition-all duration-200",
                "hover:border-separator2 focus-visible:ring-ring/50 outline-none hover:shadow-md focus-visible:ring-[3px]",
              )}
            >
              <span className="text-foreground font-semibold">
                {option.title}
              </span>
              <span className="text-foreground text-sm">{option.subtitle}</span>
              <span className="text-muted-foreground text-xs">
                {option.detail}
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
