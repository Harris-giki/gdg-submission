import type { AppConfig } from "./lib/types";

export const APP_CONFIG_DEFAULTS: AppConfig = {
  companyName: "LiveKit",
  pageTitle: "Rahbar",
  pageDescription: "Urdu and Pashto voice assistant for filing your FBR tax return",

  supportsChatInput: true,
  supportsVideoInput: false,
  supportsScreenShare: false,
  isPreConnectBufferEnabled: true,

  logo: "/lk-logo.svg",
  accent: "#002cf2",
  logoDark: "/lk-logo-dark.svg",
  accentDark: "#1fd5f9",
  startButtonText: "Start call",

  agentName: undefined,
};
