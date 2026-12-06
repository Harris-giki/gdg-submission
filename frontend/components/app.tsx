"use client";

import { useEffect, useMemo, useState, useCallback } from "react";
import { Room, RoomEvent, DataPacket_Kind } from "livekit-client";
import { motion } from "motion/react";
import {
  RoomAudioRenderer,
  RoomContext,
  StartAudio,
} from "@livekit/components-react";
import { toastAlert } from "@/components/alert-toast";
import { SessionView } from "@/components/session-view";
import { Toaster } from "@/components/ui/sonner";
import { Welcome } from "@/components/welcome";
import { Login } from "@/components/login";
import { Signup } from "@/components/signup";
import { Dashboard } from "@/components/dashboard";
import { AutomationProgress } from "@/components/automation-progress";
import {
  type VoiceProvider,
  VoiceProviderDialog,
} from "@/components/voice-provider-dialog";
import { DEMO_TAX_DATA, type TaxData } from "@/lib/tax-data";
import useConnectionDetails from "@/hooks/useConnectionDetails";
import type { AppConfig } from "@/lib/types";

const MotionWelcome = motion.create(Welcome);
const MotionLogin = motion.create(Login);
const MotionSignup = motion.create(Signup);
const MotionDashboard = motion.create(Dashboard);
const MotionSessionView = motion.create(SessionView);
const MotionAutomationProgress = motion.create(AutomationProgress);

interface AppProps {
  appConfig: AppConfig;
}

export function App({ appConfig }: AppProps) {
  const room = useMemo(() => new Room(), []);
  const [showLogin, setShowLogin] = useState(false);
  const [showSignup, setShowSignup] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [showDashboard, setShowDashboard] = useState(false);
  const [sessionStarted, setSessionStarted] = useState(false);
  const [voiceProvider, setVoiceProvider] = useState<VoiceProvider>("openai");
  const [showVoiceChoice, setShowVoiceChoice] = useState(false);
  const [showAutomation, setShowAutomation] = useState(false);
  const [automationSessionId, setAutomationSessionId] = useState<string>("");
  const [automationKey, setAutomationKey] = useState<string>("");
  const [taxData, setTaxData] = useState<TaxData | null>(null);
  const [userData, setUserData] = useState<{
    name: string;
    email: string;
    iris_email: string;
    cnic: string;
    phone: string;
  }>({
    name: "User",
    email: "",
    iris_email: "",
    cnic: "",
    phone: "",
  });
  const [voiceSessionStartTime, setVoiceSessionStartTime] = useState<
    number | null
  >(null);
  const { refreshConnectionDetails, existingOrRefreshConnectionDetails } =
    useConnectionDetails(appConfig);

  // Generate unique session ID for automation
  const generateSessionId = useCallback(() => {
    return `automation-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
  }, []);

  // Start automation process
  const startAutomation = useCallback(
    async (collectedTaxData: TaxData) => {
      const sessionId = generateSessionId();
      setAutomationSessionId(sessionId);
      setTaxData(collectedTaxData);
      // Reset automation key for initial run
      setAutomationKey("");

      // Store in sessionStorage for persistence within session
      sessionStorage.setItem("taxFilingData", JSON.stringify(collectedTaxData));
      sessionStorage.setItem("automationSessionId", sessionId);

      // Calculate time_to_automation (time from voice session start to automation trigger)
      // Always calculate and send time_to_automation, even if 0 (immediate trigger)
      let timeToAutomation = 0;
      if (voiceSessionStartTime) {
        const automationTriggerTime = Date.now();
        timeToAutomation = Math.round(
          (automationTriggerTime - voiceSessionStartTime) / 1000,
        ); // Convert to seconds
      }

      // End voice session
      room.disconnect();
      setSessionStarted(false);

      // Show automation progress
      setShowAutomation(true);
      setShowDashboard(false);

      // Start backend automation
      try {
        await fetch("/api/automation", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            action: "start",
            sessionId,
            taxData: collectedTaxData,
            userEmail: userData.iris_email,
            timeToAutomation: timeToAutomation,
          }),
        });
      } catch (error) {
        console.error("Failed to start automation:", error);
        toastAlert({
          title: "Failed to start automation",
          description: "Please try again",
        });
      }
    },
    [room, userData.iris_email, generateSessionId, voiceSessionStartTime],
  );

  // On page load/refresh, always start fresh from landing page
  // Clear any stale auth state to force re-login
  useEffect(() => {
    localStorage.removeItem("isAuthenticated");
    localStorage.removeItem("userEmail");
    localStorage.removeItem("userName");
    localStorage.removeItem("userCNIC");
    localStorage.removeItem("userPhone");
    // Clear automation session data on full page reload
    sessionStorage.removeItem("taxFilingData");
    sessionStorage.removeItem("automationSessionId");
  }, []);

  // Listen for automation trigger from voice agent via data channel
  useEffect(() => {
    const handleDataReceived = (
      payload: Uint8Array,
      participant?: unknown,
      kind?: DataPacket_Kind,
      topic?: string,
    ) => {
      try {
        const decoder = new TextDecoder();
        const messageStr = decoder.decode(payload);
        console.log("[App] 📨 Received data from voice agent:", {
          topic,
          kind,
          messagePreview: messageStr.substring(0, 100),
        });

        const message = JSON.parse(messageStr);
        console.log("[App] 📦 Parsed message:", message);

        // The agent sends {type: "automation_trigger"}; older agent builds sent {action: "start_automation"}
        const isAutomationTrigger =
          message.type === "automation_trigger" ||
          message.action === "start_automation";
        if (isAutomationTrigger && message.tax_data) {
          console.log(
            "[App] ✅ Automation trigger received! Starting automation...",
          );
          console.log(
            "[App] 📊 Tax data:",
            JSON.stringify(message.tax_data).substring(0, 200),
          );
          startAutomation(message.tax_data);
        } else {
          console.log(
            "[App] ⚠️ Message received but not an automation trigger:",
            message.action,
          );
        }
      } catch (e) {
        // Not a JSON message or not for us
        console.log("[App] ⚠️ Received non-JSON data or parse error:", e);
      }
    };

    room.on(RoomEvent.DataReceived, handleDataReceived);
    console.log(
      "[App] 👂 Listening for data channel messages from voice agent",
    );

    return () => {
      room.off(RoomEvent.DataReceived, handleDataReceived);
    };
  }, [room, startAutomation]);

  useEffect(() => {
    const onDisconnected = async () => {
      setSessionStarted(false);

      // If voice session ended without automation being triggered, calculate and store time
      if (voiceSessionStartTime && !showAutomation && userData.iris_email) {
        const sessionEndTime = Date.now();
        const timeToAutomation = Math.round(
          (sessionEndTime - voiceSessionStartTime) / 1000,
        ); // Convert to seconds

        // Store time_to_automation in MongoDB
        try {
          await fetch("/api/automation", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: "update_time_to_automation",
              userEmail: userData.iris_email,
              timeToAutomation: timeToAutomation,
            }),
          });
        } catch (error) {
          console.error("Failed to update time_to_automation:", error);
        }
      }

      // Reset session start time
      setVoiceSessionStartTime(null);

      // If automation is not running, show dashboard
      if (!showAutomation) {
        setShowDashboard(true);
        setShowLogin(false);
      }
      refreshConnectionDetails();
    };
    const onMediaDevicesError = (error: Error) => {
      toastAlert({
        title: "Encountered an error with your media devices",
        description: `${error.name}: ${error.message}`,
      });
    };
    room.on(RoomEvent.MediaDevicesError, onMediaDevicesError);
    room.on(RoomEvent.Disconnected, onDisconnected);
    return () => {
      room.off(RoomEvent.Disconnected, onDisconnected);
      room.off(RoomEvent.MediaDevicesError, onMediaDevicesError);
    };
  }, [
    room,
    refreshConnectionDetails,
    showAutomation,
    voiceSessionStartTime,
    userData.iris_email,
  ]);

  useEffect(() => {
    let aborted = false;
    if (sessionStarted && room.state === "disconnected") {
      // Track when voice session starts (when connecting to room)
      const sessionStartTime = Date.now();
      setVoiceSessionStartTime(sessionStartTime);

      Promise.all([
        room.localParticipant.setMicrophoneEnabled(true, undefined, {
          preConnectBuffer: appConfig.isPreConnectBufferEnabled,
        }),
        existingOrRefreshConnectionDetails(voiceProvider).then(
          (connectionDetails) =>
            room.connect(
              connectionDetails.serverUrl,
              connectionDetails.participantToken,
            ),
        ),
      ]).catch((error) => {
        if (aborted) {
          // Once the effect has cleaned up after itself, drop any errors
          //
          // These errors are likely caused by this effect rerunning rapidly,
          // resulting in a previous run `disconnect` running in parallel with
          // a current run `connect`
          return;
        }

        toastAlert({
          title: "There was an error connecting to the agent",
          description: `${error.name}: ${error.message}`,
        });
      });
    }
    return () => {
      aborted = true;
      room.disconnect();
    };
  }, [
    room,
    sessionStarted,
    voiceProvider,
    appConfig.isPreConnectBufferEnabled,
    existingOrRefreshConnectionDetails,
  ]);

  const { startButtonText } = appConfig;

  const handleStartCall = () => {
    setShowLogin(true);
  };

  const handleSignupClick = () => {
    setShowLogin(false);
    setShowSignup(true);
  };

  const handleBackToLogin = () => {
    setShowSignup(false);
    setShowLogin(true);
  };

  const handleLoginSuccess = (data: {
    name: string;
    email: string;
    iris_email: string;
    cnic: string;
    phone: string;
  }) => {
    setIsAuthenticated(true);
    setShowLogin(false);
    setShowSignup(false);
    setShowDashboard(true);
    setUserData(data);
  };

  const handleSignupSuccess = () => {
    // Show success alert
    toastAlert({
      title: "SignUp Successful",
      description:
        "Your account has been created successfully. Please sign in to continue.",
    });

    // Return to login screen
    setShowSignup(false);
    setShowLogin(true);
  };

  // "File Tax Returns" first asks which voice models to use for the call
  const handleDashboardStartCall = () => {
    setShowVoiceChoice(true);
  };

  const handleVoiceProviderSelect = async (provider: VoiceProvider) => {
    setShowVoiceChoice(false);
    setVoiceProvider(provider);
    try {
      // Get a token for this provider first so the call connects to one room only
      await existingOrRefreshConnectionDetails(provider);
    } catch {
      toastAlert({
        title: "Could not start the call",
        description: "Please try again",
      });
      return;
    }
    setShowDashboard(false);
    setSessionStarted(true);
  };

  const handleAutomationComplete = () => {
    // Return to dashboard after automation completes
    setShowAutomation(false);
    setShowDashboard(true);
    setTaxData(null);
    setAutomationSessionId("");
    // Clear session storage
    sessionStorage.removeItem("taxFilingData");
    sessionStorage.removeItem("automationSessionId");
  };

  const handleAutomationRetry = useCallback(async () => {
    if (!taxData || !userData.iris_email) {
      console.error("Cannot retry: missing tax data or user email");
      return;
    }

    // Immediately restart automation (don't wait for increment to complete)
    const sessionId = generateSessionId();
    setAutomationSessionId(sessionId);
    // Change key to force component remount and reset state
    setAutomationKey(`retry-${Date.now()}`);

    // Store in sessionStorage
    sessionStorage.setItem("taxFilingData", JSON.stringify(taxData));
    sessionStorage.setItem("automationSessionId", sessionId);

    // Calculate time_to_automation (should be 0 for retry since no voice session)
    const timeToAutomation = 0;

    // Start backend automation immediately
    try {
      await fetch("/api/automation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "start",
          sessionId,
          taxData: taxData,
          userEmail: userData.iris_email,
          timeToAutomation: timeToAutomation,
        }),
      });

      // Reset status to show automation is running again
      setShowAutomation(true);
    } catch (error) {
      console.error("Failed to retry automation:", error);
      toastAlert({
        title: "Failed to retry automation",
        description: "Please try again",
      });
    }

    // Increment num_of_retries in MongoDB (non-blocking, fire and forget)
    // Do this after starting automation to avoid delay
    fetch("/api/automation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: "increment_retries",
        userEmail: userData.iris_email,
      }),
    }).catch((error) => {
      console.error("Failed to increment retries (non-critical):", error);
      // Don't show toast for this as it's not critical to the user experience
    });
  }, [taxData, userData.iris_email, generateSessionId]);

  // Test automation handler (for development testing without voice)
  const handleTestAutomation = useCallback(async () => {
    // Same demo data the voice agent uses for "use pre-filled data"
    const testTaxData: TaxData = DEMO_TAX_DATA;

    startAutomation(testTaxData);
  }, [startAutomation]);

  const showWelcome =
    !showLogin &&
    !showSignup &&
    !isAuthenticated &&
    !showDashboard &&
    !showAutomation;
  const showLoginPage =
    showLogin &&
    !showSignup &&
    !isAuthenticated &&
    !showDashboard &&
    !showAutomation;
  const showSignupPage =
    showSignup && !isAuthenticated && !showDashboard && !showAutomation;
  const showDashboardPage =
    isAuthenticated && showDashboard && !sessionStarted && !showAutomation;
  const showSession = isAuthenticated && sessionStarted && !showAutomation;
  const showAutomationPage = isAuthenticated && showAutomation;

  return (
    <main>
      <MotionWelcome
        key="welcome"
        startButtonText={startButtonText}
        onStartCall={handleStartCall}
        disabled={!showWelcome}
        initial={{ opacity: 1 }}
        animate={{ opacity: showWelcome ? 1 : 0 }}
        transition={{
          duration: 0.5,
          ease: "linear",
          delay: showWelcome ? 0 : 0.5,
        }}
      />

      <MotionLogin
        key="login"
        onLoginSuccess={handleLoginSuccess}
        onSignupClick={handleSignupClick}
        disabled={!showLoginPage}
        initial={{ opacity: 0 }}
        animate={{ opacity: showLoginPage ? 1 : 0 }}
        transition={{
          duration: 0.5,
          ease: "linear",
          delay: showLoginPage ? 0.5 : 0,
        }}
      />

      <MotionSignup
        key="signup"
        onSignupSuccess={handleSignupSuccess}
        onBackToLogin={handleBackToLogin}
        disabled={!showSignupPage}
        initial={{ opacity: 0 }}
        animate={{ opacity: showSignupPage ? 1 : 0 }}
        transition={{
          duration: 0.5,
          ease: "linear",
          delay: showSignupPage ? 0.5 : 0,
        }}
      />

      <MotionDashboard
        key="dashboard"
        userData={userData}
        onStartCall={handleDashboardStartCall}
        onTestAutomation={handleTestAutomation}
        disabled={!showDashboardPage}
        initial={{ opacity: 0 }}
        animate={{ opacity: showDashboardPage ? 1 : 0 }}
        transition={{
          duration: 0.5,
          ease: "linear",
          delay: showDashboardPage ? 0.5 : 0,
        }}
      />

      <RoomContext.Provider value={room}>
        <RoomAudioRenderer />
        <StartAudio label="Start Audio" />
        {/* --- */}
        <MotionSessionView
          key="session-view"
          appConfig={appConfig}
          disabled={!showSession}
          sessionStarted={sessionStarted}
          initial={{ opacity: 0 }}
          animate={{ opacity: showSession ? 1 : 0 }}
          transition={{
            duration: 0.5,
            ease: "linear",
            delay: showSession ? 0.5 : 0,
          }}
        />
      </RoomContext.Provider>

      <MotionAutomationProgress
        key={automationKey || "automation-progress"}
        taxData={taxData || {}}
        sessionId={automationSessionId}
        onComplete={handleAutomationComplete}
        onRetry={handleAutomationRetry}
        disabled={!showAutomationPage}
        initial={{ opacity: 0 }}
        animate={{ opacity: showAutomationPage ? 1 : 0 }}
        transition={{
          duration: 0.5,
          ease: "linear",
          delay: showAutomationPage ? 0.5 : 0,
        }}
      />

      <VoiceProviderDialog
        open={showVoiceChoice}
        onSelect={handleVoiceProviderSelect}
        onClose={() => setShowVoiceChoice(false)}
      />

      <Toaster />
    </main>
  );
}
