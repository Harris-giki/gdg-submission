import React, { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Eye, EyeSlash } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";

interface SignupProps {
  disabled: boolean;
  onSignupSuccess?: () => void;
  onBackToLogin?: () => void;
}

export const Signup = React.forwardRef<HTMLDivElement, SignupProps>(
  ({ disabled, onSignupSuccess, onBackToLogin }, ref) => {
    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const [cnic, setCnic] = useState("");
    const [phone, setPhone] = useState("");
    const [password, setPassword] = useState("");
    const [irisPortalEmail, setIrisPortalEmail] = useState("");
    const [irisPortalPassword, setIrisPortalPassword] = useState("");
    const [sameCredentials, setSameCredentials] = useState(false);
    const [showPassword, setShowPassword] = useState(false);
    const [showIrisPassword, setShowIrisPassword] = useState(false);
    const [error, setError] = useState("");
    const [isLoading, setIsLoading] = useState(false);

    // Auto-fill Iris Portal credentials when checkbox is checked
    useEffect(() => {
      if (sameCredentials) {
        setIrisPortalEmail(email);
        setIrisPortalPassword(password);
      }
    }, [sameCredentials, email, password]);

    const handleSignup = async (e: React.FormEvent<HTMLFormElement>) => {
      e.preventDefault();
      setError("");
      setIsLoading(true);

      try {
        const response = await fetch("/api/auth/signup", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name,
            email,
            cnic,
            phone,
            password,
            irisPortalEmail: sameCredentials ? email : irisPortalEmail,
            irisPortalPassword: sameCredentials ? password : irisPortalPassword,
          }),
        });

        const data = await response.json();

        if (!response.ok) {
          setError(data.error || "Signup failed. Please try again.");
          setIsLoading(false);
          return;
        }

        // Signup successful - reset form and show success
        setIsLoading(false);
        if (onSignupSuccess) {
          onSignupSuccess();
        }
        
        // Reset form
        setName("");
        setEmail("");
        setCnic("");
        setPhone("");
        setPassword("");
        setIrisPortalEmail("");
        setIrisPortalPassword("");
        setSameCredentials(false);
      } catch {
        setError("An error occurred. Please try again.");
        setIsLoading(false);
      }
    };

    return (
      <section
        ref={ref}
        inert={disabled}
        className={cn(
          "bg-background fixed inset-0 mx-auto flex h-svh flex-col items-center justify-center text-center overflow-hidden",
          disabled ? "z-10" : "z-20",
        )}
      >
        <div className="flex flex-col items-center w-full max-w-md px-4 py-8 h-full overflow-y-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
          <svg
            width="64"
            height="64"
            viewBox="0 0 64 64"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            className="text-fg0 mb-4 size-16 shrink-0"
          >
            <path
              d="M15 24V40C15 40.7957 14.6839 41.5587 14.1213 42.1213C13.5587 42.6839 12.7956 43 12 43C11.2044 43 10.4413 42.6839 9.87868 42.1213C9.31607 41.5587 9 40.7957 9 40V24C9 23.2044 9.31607 22.4413 9.87868 21.8787C10.4413 21.3161 11.2044 21 12 21C12.7956 21 13.5587 21.3161 14.1213 21.8787C14.6839 22.4413 15 23.2044 15 24ZM22 5C21.2044 5 20.4413 5.31607 19.8787 5.87868C19.3161 6.44129 19 7.20435 19 8V56C19 56.7957 19.3161 57.5587 19.8787 58.1213C20.4413 58.6839 21.2044 59 22 59C22.7956 59 23.5587 58.6839 24.1213 58.1213C24.6839 57.5587 25 56.7957 25 56V8C25 7.20435 24.6839 6.44129 24.1213 5.87868C23.5587 5.31607 22.7956 5 22 5ZM32 13C31.2044 13 30.4413 13.3161 29.8787 13.8787C29.3161 14.4413 29 15.2044 29 16V48C29 48.7957 29.3161 49.5587 29.8787 50.1213C30.4413 50.6839 31.2044 51 32 51C32.7956 51 33.5587 50.6839 34.1213 50.1213C34.6839 49.5587 35 48.7957 35 48V16C35 15.2044 34.6839 14.4413 34.1213 13.8787C33.5587 13.3161 32.7956 13 32 13ZM42 21C41.2043 21 40.4413 21.3161 39.8787 21.8787C39.3161 22.4413 39 23.2044 39 24V40C39 40.7957 39.3161 41.5587 39.8787 42.1213C40.4413 42.6839 41.2043 43 42 43C42.7957 43 43.5587 42.6839 44.1213 42.1213C44.6839 41.5587 45 40.7957 45 40V24C45 23.2044 44.6839 22.4413 44.1213 21.8787C43.5587 21.3161 42.7957 21 42 21ZM52 17C51.2043 17 50.4413 17.3161 49.8787 17.8787C49.3161 18.4413 49 19.2044 49 20V44C49 44.7957 49.3161 45.5587 49.8787 46.1213C50.4413 46.6839 51.2043 47 52 47C52.7957 47 53.5587 46.6839 54.1213 46.1213C54.6839 45.5587 55 44.7957 55 44V20C55 19.2044 54.6839 18.4413 54.1213 17.8787C53.5587 17.3161 52.7957 17 52 17Z"
              fill="currentColor"
            />
          </svg>

          <p className="text-fg1 max-w-prose pt-1 leading-6 font-medium mb-6 shrink-0">
            Create your account
          </p>

          <form
            onSubmit={handleSignup}
            className="flex flex-col gap-4 w-full max-w-sm"
          >
            <Input
              type="text"
              placeholder="User Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={disabled || isLoading}
              required
              className="w-full"
            />
            
            <Input
              type="text"
              placeholder="CNIC No. (13 digits)"
              value={cnic}
              onChange={(e) => {
                const value = e.target.value.replace(/\D/g, "");
                if (value.length <= 13) {
                  setCnic(value);
                }
              }}
              disabled={disabled || isLoading}
              required
              className="w-full"
              maxLength={13}
            />
            
            <Input
              type="tel"
              placeholder="Phone No."
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              disabled={disabled || isLoading}
              required
              className="w-full"
            />

            <Input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={disabled || isLoading}
              required
              className="w-full"
            />
            
            <div className="relative w-full">
              <Input
                type={showPassword ? "text" : "password"}
                placeholder="Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={disabled || isLoading}
                required
                className="w-full pr-10"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                disabled={disabled || isLoading}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? (
                  <EyeSlash className="h-5 w-5" />
                ) : (
                  <Eye className="h-5 w-5" />
                )}
              </button>
            </div>

            <div className="flex items-center gap-2 pt-2">
              <input
                type="checkbox"
                id="sameCredentials"
                checked={sameCredentials}
                onChange={(e) => setSameCredentials(e.target.checked)}
                disabled={disabled || isLoading}
                className="w-4 h-4 rounded border-gray-300 text-[#1fd5f9] focus:ring-[#1fd5f9]"
              />
              <label
                htmlFor="sameCredentials"
                className="text-sm text-fg1 cursor-pointer"
              >
                Iris Portal credentials are same as signup credentials
              </label>
            </div>

            <Input
              type="email"
              placeholder="Iris Portal Email"
              value={irisPortalEmail}
              onChange={(e) => setIrisPortalEmail(e.target.value)}
              disabled={disabled || isLoading || sameCredentials}
              required
              className="w-full"
            />

            <div className="relative w-full">
              <Input
                type={showIrisPassword ? "text" : "password"}
                placeholder="Iris Portal Password"
                value={irisPortalPassword}
                onChange={(e) => setIrisPortalPassword(e.target.value)}
                disabled={disabled || isLoading || sameCredentials}
                required
                className="w-full pr-10"
              />
              <button
                type="button"
                onClick={() => setShowIrisPassword(!showIrisPassword)}
                disabled={disabled || isLoading || sameCredentials}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                aria-label={showIrisPassword ? "Hide password" : "Show password"}
              >
                {showIrisPassword ? (
                  <EyeSlash className="h-5 w-5" />
                ) : (
                  <Eye className="h-5 w-5" />
                )}
              </button>
            </div>

            {error && (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={
                disabled ||
                isLoading ||
                !name ||
                !email ||
                !cnic ||
                !phone ||
                !password ||
                (!sameCredentials && (!irisPortalEmail || !irisPortalPassword))
              }
              className="mt-2 w-full font-mono !bg-[#1fd5f9] text-black dark:text-white"
            >
              {isLoading ? "Signing up..." : "Sign Up"}
            </Button>

            {onBackToLogin && (
              <Button
                type="button"
                variant="outline"
                size="lg"
                onClick={onBackToLogin}
                disabled={disabled || isLoading}
                className="w-full font-mono"
              >
                Back to Sign In
              </Button>
            )}
          </form>
        </div>
      </section>
    );
  },
);

Signup.displayName = "Signup";

