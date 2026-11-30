"use client";

import React, { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "motion/react";
import { cn } from "@/lib/utils";
import { salaryTotal, type TaxData } from "@/lib/tax-data";
import { Button } from "@/components/ui/button";
import {
  CheckCircle,
  XCircle,
  Circle,
  ArrowRight,
  Spinner,
  FileText,
  CurrencyDollar,
  Buildings,
  Receipt,
  Wallet,
  CaretDown,
  CaretUp,
  Image as ImageIcon,
  Confetti,
  Warning,
  House,
} from "@phosphor-icons/react";

interface LogEntry {
  timestamp: string;
  message: string;
  type: "info" | "success" | "error";
}

interface AutomationProgressProps {
  taxData: TaxData;
  sessionId: string;
  onComplete?: () => void;
  onRetry?: () => void;
  disabled?: boolean;
}

const formatValue = (value: unknown): string => {
  if (value === undefined || value === null) return "Not provided";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "string") {
    if (value.toLowerCase() === "yes" || value === "true") return "Yes";
    if (value.toLowerCase() === "no" || value === "false") return "No";
    return value || "Not provided";
  }
  if (Array.isArray(value)) return value.join(", ") || "None";
  return String(value);
};

const DataCatalogSection: React.FC<{
  title: string;
  icon: React.ReactNode;
  children: React.ReactNode;
  defaultExpanded?: boolean;
}> = ({ title, icon, children, defaultExpanded = true }) => {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  return (
    <div className="bg-card border border-separator1 rounded-lg overflow-hidden">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between p-4 hover:bg-muted/50 transition-colors"
      >
        <div className="flex items-center gap-3">
          <div className="p-2 bg-muted rounded-lg text-primary">{icon}</div>
          <h3 className="font-semibold text-foreground">{title}</h3>
        </div>
        {isExpanded ? (
          <CaretUp className="h-5 w-5 text-muted-foreground" />
        ) : (
          <CaretDown className="h-5 w-5 text-muted-foreground" />
        )}
      </button>
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <div className="p-4 pt-0 border-t border-separator1">
              {children}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

const DataRow: React.FC<{
  label: string;
  value: string;
  labelUrdu?: string;
}> = ({ label, value, labelUrdu }) => (
  <div className="flex justify-between items-start py-2 border-b border-separator1 last:border-0">
    <div className="flex-1">
      <span className="text-sm text-foreground">{label}</span>
      {labelUrdu && (
        <span className="block text-xs text-muted-foreground">{labelUrdu}</span>
      )}
    </div>
    <span className="text-sm font-mono text-primary ml-4 text-right">
      {value}
    </span>
  </div>
);

const LoadingSpinner: React.FC<{ size?: "sm" | "md" | "lg" }> = ({
  size = "md",
}) => {
  const sizeClasses = { sm: "w-6 h-6", md: "w-12 h-12", lg: "w-20 h-20" };

  return (
    <div className="flex flex-col items-center gap-4">
      <div className={cn("relative", sizeClasses[size])}>
        <div
          className={cn(
            "absolute inset-0 rounded-full border-4 border-separator1",
            sizeClasses[size],
          )}
        />
        <div
          className={cn(
            "absolute inset-0 rounded-full border-4 border-transparent border-t-primary animate-spin",
            sizeClasses[size],
          )}
        />
        <div className="absolute inset-2 rounded-full bg-primary/10" />
      </div>
    </div>
  );
};

const LogEntryRow: React.FC<{ entry: LogEntry; index: number }> = ({
  entry,
  index,
}) => {
  const getIcon = () => {
    switch (entry.type) {
      case "success":
        return <CheckCircle className="h-4 w-4 text-fgSuccess" weight="fill" />;
      case "error":
        return <XCircle className="h-4 w-4 text-fgSerious" weight="fill" />;
      default:
        return <Circle className="h-4 w-4 text-primary" weight="fill" />;
    }
  };

  const getBackgroundClass = () => {
    switch (entry.type) {
      case "success":
        return "bg-bgSuccess/30";
      case "error":
        return "bg-bgSerious/30";
      default:
        return "bg-muted/50";
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.3, delay: index * 0.05 }}
      className={cn(
        "flex items-start gap-3 p-3 rounded-lg",
        getBackgroundClass(),
      )}
    >
      <div className="mt-0.5">{getIcon()}</div>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-foreground break-words">{entry.message}</p>
        <p className="text-xs text-muted-foreground mt-1 font-mono">
          {new Date(entry.timestamp).toLocaleTimeString()}
        </p>
      </div>
    </motion.div>
  );
};

const ScreenshotViewer: React.FC<{ screenshots: string[] }> = ({
  screenshots,
}) => {
  const [currentIndex, setCurrentIndex] = useState(0);

  useEffect(() => {
    if (screenshots.length > 0) {
      setCurrentIndex(screenshots.length - 1);
    }
  }, [screenshots.length]);

  if (screenshots.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-48 bg-muted rounded-lg border border-separator1">
        <ImageIcon className="h-12 w-12 text-muted-foreground mb-2" />
        <p className="text-sm text-muted-foreground">
          Screenshots will appear here
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="relative rounded-lg overflow-hidden border border-separator1 bg-black">
        <img
          src={screenshots[currentIndex]}
          alt={`Screenshot ${currentIndex + 1}`}
          className="w-full h-auto"
        />
        <div className="absolute bottom-2 right-2 bg-black/70 text-white text-xs px-2 py-1 rounded">
          {currentIndex + 1} / {screenshots.length}
        </div>
      </div>
      {screenshots.length > 1 && (
        <div className="flex gap-2 overflow-x-auto pb-2">
          {screenshots.map((screenshot, idx) => (
            <button
              key={idx}
              onClick={() => setCurrentIndex(idx)}
              className={cn(
                "flex-shrink-0 w-16 h-12 rounded border-2 overflow-hidden transition-all",
                idx === currentIndex
                  ? "border-primary"
                  : "border-separator1 opacity-60 hover:opacity-100",
              )}
            >
              <img
                src={screenshot}
                alt={`Thumbnail ${idx + 1}`}
                className="w-full h-full object-cover"
              />
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

// Completion Modal Component
const CompletionModal: React.FC<{
  isSuccess: boolean;
  submitted: boolean;
  status: string;
  onReturnToDashboard: () => void;
  onRetry?: () => void;
}> = ({ isSuccess, submitted, status, onReturnToDashboard, onRetry }) => {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="fixed inset-0 z-[70] flex items-center justify-center bg-black/60 backdrop-blur-sm"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0, y: 20 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        transition={{ type: "spring", duration: 0.5 }}
        className="bg-card border border-separator1 rounded-2xl p-8 max-w-md mx-4 shadow-2xl"
      >
        <div className="text-center">
          {/* Icon */}
          <div className="mb-6">
            {isSuccess ? (
              <div className="relative inline-block">
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  transition={{ type: "spring", delay: 0.2 }}
                  className="w-20 h-20 rounded-full bg-bgSuccess flex items-center justify-center mx-auto"
                >
                  <CheckCircle
                    className="h-12 w-12 text-fgSuccess"
                    weight="fill"
                  />
                </motion.div>
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: 0.4 }}
                  className="absolute -top-2 -right-2"
                >
                  <Confetti className="h-8 w-8 text-primary" weight="fill" />
                </motion.div>
              </div>
            ) : (
              <div className="w-20 h-20 rounded-full bg-bgSerious flex items-center justify-center mx-auto">
                <Warning className="h-12 w-12 text-fgSerious" weight="fill" />
              </div>
            )}
          </div>

          {/* Title */}
          <h2 className="text-2xl font-bold text-foreground mb-3">
            {isSuccess
              ? "Automation Successful!"
              : isSuccess === false && status === "cancelled"
                ? "Automation Cancelled"
                : "Automation Failed"}
          </h2>

          {/* Message */}
          <p className="text-muted-foreground mb-2">
            {isSuccess
              ? submitted
                ? "Your tax return has been submitted to FBR."
                : "Your return is saved as a draft on IRIS. Nothing was submitted."
              : status === "cancelled"
                ? "The automation process was cancelled."
                : "Something went wrong during the automation process."}
          </p>

          {isSuccess && (
            <p className="text-sm text-primary font-medium mb-6">
              آپ کی ٹیکس فائلنگ درخواست جمع کرانے کے لیے تیار ہے
            </p>
          )}

          {!isSuccess && status === "cancelled" && (
            <p className="text-sm text-muted-foreground mb-6">
              آپ نے آٹومیشن منسوخ کر دی (You cancelled the automation)
            </p>
          )}

          {!isSuccess && status !== "cancelled" && (
            <p className="text-sm text-fgSerious mb-6">
              براہ کرم دوبارہ کوشش کریں یا سپورٹ سے رابطہ کریں
            </p>
          )}

          {/* Buttons */}
          <div className="flex flex-col gap-3">
            {!isSuccess && status === "error" && onRetry && (
              <Button
                variant="primary"
                size="lg"
                className="w-full font-mono !bg-primary hover:!bg-primary-hover text-black dark:text-white"
                onClick={onRetry}
              >
                <ArrowRight className="h-5 w-5 mr-2" />
                Retry Automation
              </Button>
            )}
            <Button
              variant={
                !isSuccess && status === "error" && onRetry
                  ? "outline"
                  : "primary"
              }
              size="lg"
              className={cn(
                "w-full font-mono",
                !isSuccess && status === "error" && onRetry
                  ? ""
                  : "!bg-primary hover:!bg-primary-hover text-black dark:text-white",
              )}
              onClick={onReturnToDashboard}
            >
              <House className="h-5 w-5 mr-2" />
              Return to Dashboard
            </Button>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
};

type AutomationStatus =
  | "idle"
  | "running"
  | "captcha_required"
  | "awaiting_confirmation"
  | "completed"
  | "error"
  | "cancelled";

interface Computation {
  code: string;
  label: string;
  values: string[];
}

interface Review {
  period?: string;
  computations?: Computation[];
  // null when IRIS refused to calculate (its totals on screen are then stale)
  unreconciled?: number | null;
  errors?: string[];
  canSubmit?: boolean;
  warnings?: string[];
  manualItems?: string[];
  demo?: boolean;
}

const formatPKR = (value: number | undefined): string =>
  `PKR ${Number(value || 0).toLocaleString()}`;

const postAutomation = (body: Record<string, unknown>) =>
  fetch("/api/automation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

// Shows the IRIS login CAPTCHA so the user can solve it inside Rahbar
const CaptchaPanel: React.FC<{
  sessionId: string;
  captcha: { image: string; expiresIn?: number | null; receivedAt: string };
}> = ({ sessionId, captcha }) => {
  const [answer, setAnswer] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);

  // New image -> fresh input
  useEffect(() => {
    setAnswer("");
    setSending(false);
    setError("");
  }, [captcha.image]);

  useEffect(() => {
    if (!captcha.expiresIn) return;
    const deadline =
      new Date(captcha.receivedAt).getTime() + captcha.expiresIn * 1000;
    const tick = () =>
      setSecondsLeft(Math.max(0, Math.round((deadline - Date.now()) / 1000)));
    tick();
    const id = setInterval(tick, 500);
    return () => clearInterval(id);
  }, [captcha]);

  const submit = async (e: React.SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!answer.trim()) return;
    setSending(true);
    const res = await postAutomation({
      action: "captcha_answer",
      sessionId,
      answer: answer.trim(),
    });
    if (!res.ok) {
      setSending(false);
      setError("Could not send the CAPTCHA. Please try again.");
    }
  };

  return (
    <div className="mb-8 rounded-lg border-2 border-primary bg-card p-6">
      <h2 className="mb-1 text-lg font-semibold text-foreground">
        FBR IRIS login: enter the CAPTCHA
      </h2>
      <p className="mb-4 text-sm text-muted-foreground">
        براہ کرم نیچے دی گئی تصویر میں حروف درج کریں — Type the characters shown
        to continue logging in.
      </p>
      <form
        onSubmit={submit}
        className="flex flex-col items-start gap-3 sm:flex-row sm:items-center"
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={captcha.image}
          alt="IRIS CAPTCHA"
          className="h-14 rounded border border-separator1 bg-white"
        />
        <input
          autoFocus
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          disabled={sending}
          placeholder="Enter CAPTCHA"
          autoComplete="off"
          className="h-11 w-48 rounded-md border border-separator1 bg-background px-3 font-mono text-lg tracking-widest"
        />
        <Button
          type="submit"
          variant="primary"
          disabled={sending || !answer.trim()}
        >
          {sending ? "Verifying..." : "Verify"}
        </Button>
        {secondsLeft !== null && !sending && (
          <span
            className={cn(
              "text-sm",
              secondsLeft <= 5 ? "text-fgSerious" : "text-muted-foreground",
            )}
          >
            {secondsLeft > 0
              ? `Expires in ${secondsLeft}s`
              : "Expired, a new one is coming"}
          </span>
        )}
      </form>
      {error && <p className="mt-2 text-sm text-fgSerious">{error}</p>}
    </div>
  );
};

// Calculation summary from IRIS; the user decides whether to submit
const ReviewPanel: React.FC<{
  sessionId: string;
  review: Review;
  awaiting: boolean;
}> = ({ sessionId, review, awaiting }) => {
  const [confirmed, setConfirmed] = useState(false);
  const [sent, setSent] = useState<string | null>(null);

  const decide = async (decision: "submit" | "draft") => {
    setSent(decision);
    const res = await postAutomation({
      action: "decision",
      sessionId,
      decision,
    });
    if (!res.ok) setSent(null);
  };

  return (
    <div className="mb-8 rounded-lg border border-separator1 bg-card p-6">
      <h2 className="mb-1 text-lg font-semibold text-foreground">
        Review before submitting
      </h2>
      <p className="mb-4 text-sm text-muted-foreground">
        Tax period {review.period || "—"}. Your return is saved as a draft on
        IRIS. These are IRIS&apos;s own calculations.
      </p>

      {review.computations && review.computations.length > 0 && (
        <div className="mb-4 space-y-1">
          {review.computations.map((c) => (
            <DataRow
              key={c.code + c.label}
              label={`${c.label} (${c.code})`}
              value={c.values.filter(Boolean).join(" / ")}
            />
          ))}
        </div>
      )}

      {review.errors && review.errors.length > 0 ? (
        <div className="mb-4 rounded-md bg-bgSerious p-3 text-sm text-fgSerious">
          <p className="mb-1 font-medium">
            IRIS could not calculate the return:
          </p>
          <ul className="list-disc pl-5">
            {review.errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </div>
      ) : (
        <div
          className={cn(
            "mb-4 rounded-md p-3 text-sm",
            review.unreconciled
              ? "bg-bgSerious text-fgSerious"
              : "bg-bgSuccess text-fgSuccess",
          )}
        >
          {review.unreconciled
            ? `Wealth statement is not reconciled: unexplained difference of ${formatPKR(review.unreconciled)}. IRIS will not accept the return until this is 0.`
            : "Wealth statement reconciles (difference 0)."}
        </div>
      )}

      {review.manualItems && review.manualItems.length > 0 && (
        <div className="mb-4 text-sm">
          <p className="mb-1 font-medium text-foreground">
            Add these yourself on IRIS (they need extra details):
          </p>
          <ul className="list-disc pl-5 text-muted-foreground">
            {review.manualItems.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        </div>
      )}

      {review.warnings && review.warnings.length > 0 && (
        <ul className="mb-4 list-disc pl-5 text-sm text-fgSerious">
          {review.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}

      {review.demo ? (
        <p className="text-sm font-medium text-primary">
          Demo mode: the draft was saved on IRIS and nothing was submitted.
        </p>
      ) : awaiting ? (
        <div className="space-y-3">
          <label className="flex items-start gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="mt-1"
            />
            I have checked these figures. Submitting files my return with FBR
            and cannot be undone.
          </label>
          <div className="flex gap-3">
            <Button
              variant="primary"
              disabled={!confirmed || !!sent || !review.canSubmit}
              onClick={() => decide("submit")}
            >
              {sent === "submit" ? "Submitting..." : "Submit return to FBR"}
            </Button>
            <Button
              variant="outline"
              disabled={!!sent}
              onClick={() => decide("draft")}
            >
              {sent === "draft" ? "Saving..." : "Keep as draft"}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
};

export const AutomationProgress = React.forwardRef<
  HTMLDivElement,
  AutomationProgressProps
>(({ taxData, sessionId, onComplete, onRetry, disabled }, ref) => {
  const [status, setStatus] = useState<AutomationStatus>("running");
  const [currentStep, setCurrentStep] = useState("Starting automation...");
  const [progress, setProgress] = useState(0);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [screenshots, setScreenshots] = useState<string[]>([]);
  const [captcha, setCaptcha] = useState<{
    image: string;
    expiresIn?: number | null;
    receivedAt: string;
  } | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [fbrData, setFbrData] = useState<Array<Record<string, string>>>([]);
  const [result, setResult] = useState<{
    submitted: boolean;
    demo: boolean;
  } | null>(null);
  const [showCompletionModal, setShowCompletionModal] = useState(false);
  const logsContainerRef = useRef<HTMLDivElement>(null);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const userScrolledUp = useRef(false);
  const prevLogsLength = useRef(0);
  const consecutiveFailuresRef = useRef(0);
  // Screenshot version we already hold; the server only resends images when it changes
  const screenshotVersionRef = useRef(-1);

  const handleReturnToDashboard = () => {
    setShowCompletionModal(false);
    if (onComplete) onComplete();
  };

  useEffect(() => {
    if (!sessionId || disabled) {
      return;
    }

    const stopWithError = (message: string) => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      setStatus("error");
      setCurrentStep(message);
      setShowCompletionModal(true);
    };

    const pollStatus = async () => {
      try {
        const response = await fetch(
          `/api/automation?sessionId=${sessionId}&have=${screenshotVersionRef.current}`,
          { signal: AbortSignal.timeout(8000) },
        );
        if (!response.ok) {
          consecutiveFailuresRef.current += 1;
          // 404 just means the server hasn't registered the session yet
          const limit = response.status === 404 ? 15 : 3;
          if (consecutiveFailuresRef.current >= limit)
            stopWithError(
              "Connection error - unable to reach automation server",
            );
          return;
        }
        const data = await response.json();
        consecutiveFailuresRef.current = 0;
        setStatus(data.status);
        setCurrentStep((prev) => data.currentStep || prev);
        setProgress(data.progress || 0);
        setLogs(data.logs || []);
        if (data.screenshots) {
          setScreenshots(data.screenshots);
          screenshotVersionRef.current = data.screenshotVersion ?? -1;
        }
        setCaptcha(data.captcha || null);
        setReview(data.review || null);
        setFbrData(data.fbrData || []);
        setResult(data.result || null);

        if (
          data.status === "completed" ||
          data.status === "error" ||
          data.status === "cancelled"
        ) {
          if (pollingRef.current) clearInterval(pollingRef.current);
          setShowCompletionModal(true);
        }
      } catch (error) {
        consecutiveFailuresRef.current += 1;
        console.error("Failed to poll automation status:", error);
        if (consecutiveFailuresRef.current >= 3) {
          stopWithError(
            "Connection error - automation server is unreachable. Please check if the backend server is running.",
          );
        }
      }
    };

    pollStatus();
    // Poll every second: the IRIS CAPTCHA only lives ~20 seconds
    pollingRef.current = setInterval(pollStatus, 1000);

    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, [sessionId, disabled]);

  useEffect(() => {
    const container = logsContainerRef.current;
    if (!container) return;
    const handleScroll = () => {
      const { scrollTop, scrollHeight, clientHeight } = container;
      userScrolledUp.current = scrollHeight - scrollTop - clientHeight >= 50;
    };
    container.addEventListener("scroll", handleScroll);
    return () => container.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    if (
      logs.length > prevLogsLength.current &&
      !userScrolledUp.current &&
      logsContainerRef.current
    ) {
      logsContainerRef.current.scrollTop =
        logsContainerRef.current.scrollHeight;
    }
    prevLogsLength.current = logs.length;
  }, [logs]);

  const busy =
    status === "running" ||
    status === "captcha_required" ||
    status === "awaiting_confirmation";
  const headline =
    status === "captcha_required"
      ? "Waiting for you to enter the CAPTCHA"
      : status === "awaiting_confirmation"
        ? "Waiting for your confirmation"
        : status === "running"
          ? "Processing your request"
          : status === "completed"
            ? result?.submitted
              ? "Return submitted to FBR"
              : "Draft saved on IRIS"
            : status === "error"
              ? "An error occurred"
              : status === "cancelled"
                ? "Automation cancelled"
                : "Starting...";
  const subline =
    status === "captcha_required"
      ? "Type the characters from the image below"
      : status === "awaiting_confirmation"
        ? "Check IRIS's calculation below, then submit or keep it as a draft"
        : status === "running"
          ? "Please wait while we prepare your tax return on IRIS"
          : status === "completed"
            ? result?.submitted
              ? "Your tax return has been filed"
              : "Nothing was submitted; you can review and submit it on IRIS"
            : status === "error"
              ? "Please try again or contact support"
              : status === "cancelled"
                ? "The automation was cancelled"
                : "Initializing...";

  const salary = taxData.salary || {};
  const assets = taxData.assets || {};

  return (
    <section
      ref={ref}
      inert={disabled}
      className={cn(
        "bg-background fixed inset-0 mx-auto flex h-svh flex-col overflow-hidden",
        disabled ? "z-10" : "z-[60]",
      )}
    >
      <div className="flex-1 overflow-y-auto">
        <div className="w-full max-w-7xl mx-auto px-4 py-6 md:px-6 md:py-8">
          <div className="mb-6">
            <h1 className="text-2xl md:text-3xl font-bold text-foreground mb-2">
              Tax Filing Automation
            </h1>
            <p className="text-muted-foreground">
              {taxData.demo
                ? "Demo mode: fills and saves a draft, never submits"
                : "Preparing your return on FBR IRIS"}
            </p>
          </div>

          <div className="mb-8 bg-card border border-separator1 rounded-lg p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-4">
                {busy ? (
                  <LoadingSpinner size="sm" />
                ) : status === "completed" ? (
                  <CheckCircle
                    className="h-8 w-8 text-fgSuccess"
                    weight="fill"
                  />
                ) : (
                  <XCircle className="h-8 w-8 text-fgSerious" weight="fill" />
                )}
                <div>
                  <p className="font-semibold text-foreground">{headline}</p>
                  <p className="text-sm text-muted-foreground">{subline}</p>
                </div>
              </div>
              <div className="text-right">
                <span className="text-2xl font-bold text-primary">
                  {progress}%
                </span>
              </div>
            </div>
            <div className="h-3 bg-muted rounded-full overflow-hidden">
              <motion.div
                className="h-full bg-gradient-to-r from-primary to-primary-hover rounded-full"
                initial={{ width: 0 }}
                animate={{ width: `${progress}%` }}
                transition={{ duration: 0.5, ease: "easeOut" }}
              />
            </div>
            <p className="mt-3 text-sm text-center text-muted-foreground">
              {currentStep}
            </p>
          </div>

          {status === "captcha_required" && captcha && (
            <CaptchaPanel sessionId={sessionId} captcha={captcha} />
          )}
          {review && (
            <ReviewPanel
              sessionId={sessionId}
              review={review}
              awaiting={status === "awaiting_confirmation"}
            />
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="space-y-4">
              <h2 className="text-lg font-semibold text-foreground flex items-center gap-2">
                <FileText className="h-5 w-5" />
                Your Information
              </h2>

              <DataCatalogSection
                title="Income"
                icon={<Receipt className="h-5 w-5" />}
              >
                <DataRow
                  label="Tax Resident of Pakistan"
                  value={formatValue(taxData.tax_resident)}
                />
                <DataRow
                  label="Income Sources"
                  value={formatValue(taxData.income_sources)}
                />
                <DataRow
                  label="Total Salary"
                  value={formatPKR(salaryTotal(taxData))}
                />
                <DataRow
                  label="Exempt Salary"
                  value={formatPKR(salary.exempt)}
                />
                <DataRow
                  label="Tax Deducted by Employer"
                  value={formatPKR(salary.tax_deducted)}
                />
              </DataCatalogSection>

              {fbrData.length > 0 && (
                <DataCatalogSection
                  title="FBR's Records (for cross-checking)"
                  icon={<Wallet className="h-5 w-5" />}
                >
                  {fbrData.map((row) => (
                    <DataRow
                      key={row.description}
                      label={row.description}
                      value={`${row.taxable_value} (tax ${row.tax_withheld})`}
                    />
                  ))}
                </DataCatalogSection>
              )}

              <DataCatalogSection
                title="Deductions"
                icon={<CurrencyDollar className="h-5 w-5" />}
                defaultExpanded={false}
              >
                <DataRow
                  label="Zakat"
                  value={formatPKR(taxData.deductions?.zakat)}
                />
                <DataRow
                  label="Educational Expenses (60D)"
                  value={formatPKR(taxData.deductions?.education_expenses)}
                />
              </DataCatalogSection>

              <DataCatalogSection
                title="Wealth Statement"
                icon={<Buildings className="h-5 w-5" />}
                defaultExpanded={false}
              >
                <DataRow
                  label="Cash in Hand"
                  value={formatPKR(assets.cash_in_hand)}
                />
                <DataRow
                  label="Household Effects"
                  value={formatPKR(assets.household_effects)}
                />
                <DataRow
                  label="Personal Items"
                  value={formatPKR(assets.personal_items)}
                />
                <DataRow
                  label="Other Assets"
                  value={formatPKR(assets.other_assets)}
                />
                <DataRow
                  label="Liabilities"
                  value={formatPKR(taxData.liabilities?.amount)}
                />
                <DataRow
                  label="Last Year's Net Assets"
                  value={formatPKR(taxData.previous_net_assets)}
                />
                <DataRow
                  label="Foreign Remittance"
                  value={formatPKR(taxData.inflows?.foreign_remittance?.amount)}
                />
                <DataRow
                  label="Personal Expenses"
                  value={formatPKR(taxData.outflows?.personal_expenses)}
                />
              </DataCatalogSection>
            </div>

            <div className="space-y-4">
              <div className="bg-card border border-separator1 rounded-lg p-4">
                <h3 className="font-semibold text-foreground mb-4 flex items-center gap-2">
                  <ImageIcon className="h-5 w-5" />
                  Live Preview
                </h3>
                <ScreenshotViewer screenshots={screenshots} />
              </div>

              <div className="bg-card border border-separator1 rounded-lg p-4">
                <h3 className="font-semibold text-foreground mb-4 flex items-center gap-2">
                  <ArrowRight className="h-5 w-5" />
                  Activity Log
                </h3>
                <div
                  ref={logsContainerRef}
                  className="max-h-64 overflow-y-auto space-y-2 pr-2"
                >
                  {logs.length === 0 ? (
                    <div className="flex items-center justify-center h-24 text-muted-foreground">
                      <Spinner className="h-5 w-5 animate-spin mr-2" />
                      Loading logs...
                    </div>
                  ) : (
                    logs.map((log, index) => (
                      <LogEntryRow key={index} entry={log} index={index} />
                    ))
                  )}
                  <div ref={logsEndRef} />
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <AnimatePresence>
        {showCompletionModal && (
          <CompletionModal
            isSuccess={status === "completed"}
            submitted={!!result?.submitted}
            status={status}
            onReturnToDashboard={handleReturnToDashboard}
            onRetry={onRetry}
          />
        )}
      </AnimatePresence>
    </section>
  );
});
