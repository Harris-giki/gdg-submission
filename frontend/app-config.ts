import type { AppConfig } from "./lib/types";

export const APP_CONFIG_DEFAULTS: AppConfig = {
  companyName: "Rahbar",
  pageTitle: "Rahbar",
  pageDescription: "Urdu and Pashto voice assistant for filing your FBR tax return",

  supportsChatInput: true,
  supportsVideoInput: false,
  supportsScreenShare: false,
  isPreConnectBufferEnabled: true,

  logo: "/rahbar.png",
  accent: "#002cf2",
  logoDark: "/rahbar.png",
  accentDark: "#1fd5f9",
  startButtonText: "Start call",

  agentName: undefined,
};
