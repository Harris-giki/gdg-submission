import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Eye, EyeSlash, Clock } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";

interface DashboardProps {
  disabled: boolean;
  userData: {
    name: string;
    email: string;
    cnic: string;
    phone: string;
  };
  onStartCall: () => void;
  onTestAutomation?: () => void;
}

interface FeatureCardProps {
  title: string;
  description: string;
  logo?: string;
  isAvailable: boolean;
  onAction?: () => void;
}

const FeatureCard = ({
  title,
  description,
  logo,
  isAvailable,
  onAction,
}: FeatureCardProps) => {
  const [showComingSoon, setShowComingSoon] = useState(false);

  return (
    <div
      className={cn(
        "relative flex flex-col gap-4 p-6 rounded-lg border transition-all duration-300",
        isAvailable
          ? "bg-card border-separator1 hover:border-separator2 hover:shadow-md cursor-pointer"
          : "bg-muted border-separator1 opacity-75 cursor-not-allowed",
      )}
      onClick={isAvailable ? onAction : undefined}
      onMouseEnter={() => {
        if (!isAvailable) {
          setShowComingSoon(true);
        }
      }}
      onMouseLeave={() => {
        if (!isAvailable) {
          setShowComingSoon(false);
        }
      }}
      title={!isAvailable ? "Coming soon" : undefined}
    >
      {!isAvailable && (
        <div
          className={cn(
            "absolute top-3 right-3 flex items-center gap-1 text-xs transition-opacity duration-200",
            showComingSoon
              ? "text-foreground opacity-100"
              : "text-muted-foreground opacity-60",
          )}
        >
          <Clock className="h-4 w-4" />
          <span>Coming soon</span>
        </div>
      )}

      {logo && (
        <div className="w-16 h-16 mb-2 flex items-center justify-center">
          <img
            src={logo}
            alt={`${title} logo`}
            className="max-w-full max-h-full object-contain"
          />
        </div>
      )}

      {!logo && (
        <div className="w-16 h-16 mb-2 flex items-center justify-center bg-muted rounded">
          {/* Space reserved for logo */}
        </div>
      )}

      <div className="flex-1">
        <h3 className="text-lg font-semibold text-foreground mb-2">{title}</h3>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>

      {isAvailable && (
        <Button
          variant="primary"
          size="lg"
          className="w-full font-mono !bg-[#1fd5f9] text-black dark:text-white"
          onClick={(e) => {
            e.stopPropagation();
            onAction?.();
          }}
        >
          Start a call now
        </Button>
      )}
    </div>
  );
};

export const Dashboard = React.forwardRef<HTMLDivElement, DashboardProps>(
  ({ disabled, userData, onStartCall, onTestAutomation }, ref) => {
    const [showCNIC, setShowCNIC] = useState(false);
    const [showEmail, setShowEmail] = useState(false);
    const [showPhone, setShowPhone] = useState(false);

    // Format CNIC for display (partially hidden)
    const formatCNIC = (cnic: string, show: boolean) => {
      if (!cnic) return "Not available";
      if (show) {
        if (cnic.length === 13) {
          return `${cnic.slice(0, 5)}-${cnic.slice(5, 12)}-${cnic.slice(12)}`;
        }
        return cnic;
      }

      if (cnic.length >= 13) {
        return `${cnic.slice(0, 5)}-${"*".repeat(7)}-${cnic.slice(-4)}`;
      }
      if (cnic.length > 4) {
        return `${cnic.slice(0, 3)}${"*".repeat(cnic.length - 4)}${cnic.slice(-1)}`;
      }
      return `${"*".repeat(cnic.length)}`;
    };

    // Format phone number for display (partially hidden)
    const formatPhone = (phone: string, show: boolean) => {
      if (!phone) return "Not available";
      if (show) {
        // Format phone number with dashes if it's a standard length
        if (phone.length === 11) {
          return `${phone.slice(0, 4)}-${phone.slice(4, 7)}-${phone.slice(7)}`;
        }
        if (phone.length === 10) {
          return `${phone.slice(0, 3)}-${phone.slice(3, 6)}-${phone.slice(6)}`;
        }
        return phone;
      }
      // Hide middle digits
      if (phone.length >= 7) {
        return `${phone.slice(0, 3)}${"*".repeat(phone.length - 6)}${phone.slice(-3)}`;
      }
      if (phone.length > 3) {
        return `${phone.slice(0, 2)}${"*".repeat(phone.length - 2)}`;
      }
      return `${"*".repeat(phone.length)}`;
    };

    const features = [
      {
        title: "File Tax Returns",
        description: "Submit your tax returns via FBR",
        logo: "/FBR.png",
        isAvailable: true,
        onAction: onStartCall,
      },
      {
        title: "Update CNIC info",
        description: "Update or verify details via NADRA",
        logo: "/NADRA.png",
        isAvailable: false,
      },
      {
        title: "Register New Vehicle",
        description: "Initiate vehicle registration process",
        logo: "/ITP.png",
        isAvailable: false,
      },
    ];

    return (
      <section
        ref={ref}
        inert={disabled}
        className={cn(
          "bg-background fixed inset-0 mx-auto flex h-svh flex-col overflow-y-auto",
          disabled ? "z-10" : "z-20",
        )}
      >
        <div className="w-full max-w-6xl mx-auto px-4 py-8 md:px-6 md:py-12">
          {/* Welcome Section */}
          <div className="mb-8">
            <h1 className="text-3xl md:text-4xl font-bold text-foreground mb-6">
              Welcome {userData.name}
            </h1>

            {/* User Info Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
              {/* CNIC Card */}
              <div className="bg-card border border-separator1 rounded-lg p-4">
                <label className="text-sm font-medium text-muted-foreground mb-2 block">
                  CNIC Number
                </label>
                <div className="flex items-center gap-2">
                  <span className="flex-1 text-foreground font-mono text-sm">
                    {formatCNIC(userData.cnic, showCNIC)}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowCNIC(!showCNIC)}
                    className="text-muted-foreground hover:text-foreground transition-colors"
                    aria-label={showCNIC ? "Hide CNIC" : "Show CNIC"}
                  >
                    {showCNIC ? (
                      <EyeSlash className="h-5 w-5" />
                    ) : (
                      <Eye className="h-5 w-5" />
                    )}
                  </button>
                </div>
              </div>

              {/* Email Card */}
              <div className="bg-card border border-separator1 rounded-lg p-4">
                <label className="text-sm font-medium text-muted-foreground mb-2 block">
                  Email Address
                </label>
                <div className="flex items-center gap-2">
                  <span className="flex-1 text-foreground text-sm break-all">
                    {showEmail
                      ? userData.email
                      : userData.email
                        ? `${userData.email.slice(0, 3)}***${userData.email.slice(userData.email.indexOf("@"))}`
                        : "Not available"}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowEmail(!showEmail)}
                    className="text-muted-foreground hover:text-foreground transition-colors"
                    aria-label={showEmail ? "Hide email" : "Show email"}
                  >
                    {showEmail ? (
                      <EyeSlash className="h-5 w-5" />
                    ) : (
                      <Eye className="h-5 w-5" />
                    )}
                  </button>
                </div>
              </div>

              {/* Phone Card */}
              <div className="bg-card border border-separator1 rounded-lg p-4">
                <label className="text-sm font-medium text-muted-foreground mb-2 block">
                  Phone Number
                </label>
                <div className="flex items-center gap-2">
                  <span className="flex-1 text-foreground font-mono text-sm">
                    {formatPhone(userData.phone, showPhone)}
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowPhone(!showPhone)}
                    className="text-muted-foreground hover:text-foreground transition-colors"
                    aria-label={showPhone ? "Hide phone" : "Show phone"}
                  >
                    {showPhone ? (
                      <EyeSlash className="h-5 w-5" />
                    ) : (
                      <Eye className="h-5 w-5" />
                    )}
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Features Section */}
          <div className="mb-8">
            <h2 className="text-2xl font-semibold text-foreground mb-6">
              Available Services
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {features.map((feature, index) => (
                <FeatureCard key={index} {...feature} />
              ))}
            </div>
          </div>

          {/* Test Automation Button (for development) */}
          {onTestAutomation && (
            <div className="mb-8">
              <h2 className="text-lg font-semibold text-foreground mb-4">
                Quick Actions
              </h2>
              <Button
                variant="secondary"
                size="lg"
                className="font-mono border-2 border-dashed border-separator2 bg-transparent hover:bg-muted text-foreground dark:text-secondary-foreground"
                onClick={onTestAutomation}
              >
                🧪 Test Automation (Prefilled Data)
              </Button>
              <p className="text-xs text-muted-foreground mt-2">
                Skip voice conversation and test automation with prefilled data
              </p>
            </div>
          )}

          {/* Footer */}
          <footer className="mt-12 text-center">
            <p className="text-fg1 text-xs leading-5 font-normal text-pretty md:text-sm">
              Reliable, Affordable, and Effortless Tax Filing for Every
              Pakistani with
              <span> </span>{" "}
              <span className="underline">
                AI powered Telephony/Web Voice AI Agents
              </span>{" "}
              .
            </p>
          </footer>
        </div>
      </section>
    );
  },
);

Dashboard.displayName = "Dashboard";
