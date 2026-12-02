import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { base44 } from "@/api/base44Client";
import { AuthError, SubmitButton } from "@/components/auth/parts";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";

const isAlreadyVerified = (err) => err?.status === 400 && /already verified/i.test(err?.message ?? "");

/**
 * The code step for an account that exists but was never verified — reached from
 * the login page when a sign-in comes back "Please verify your email". Sends a
 * fresh code on open, then verifies it and hands the session back to the caller.
 */
export function VerifyEmailStep({ email, onVerified, onAlreadyVerified, onMfa, onBack }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const sentOnce = useRef(false);

  async function send() {
    setError("");
    setSending(true);
    try {
      await base44.auth.resendOtp(email);
      setSent(true);
      toast("Code sent", { description: "Check your inbox, and the spam or junk folder too." });
    } catch (err) {
      if (isAlreadyVerified(err)) {
        onAlreadyVerified();
        return;
      }
      setError(err.message || "Could not send the code");
    } finally {
      setSending(false);
    }
  }

  // The sign-in attempt that led here sent nothing, so ask for a code once.
  useEffect(() => {
    if (sentOnce.current) return;
    sentOnce.current = true;
    send();
  }, []);

  async function verify(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result = await base44.auth.verifyOtp({ email, otpCode: code });
      if (result?.mfa_required) {
        onMfa(result);
        return;
      }
      if (result?.access_token) base44.auth.setToken(result.access_token);
      onVerified();
    } catch (err) {
      if (isAlreadyVerified(err)) {
        onAlreadyVerified();
        return;
      }
      setError(err.message || "Invalid verification code");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={verify}>
      <p className="mb-4 text-sm text-muted-foreground">
        {sent ? (
          <>
            A 6-digit code was sent to <span className="font-medium text-foreground">{email}</span>. It can take a
            minute to arrive, and it sometimes lands in spam or junk.
          </>
        ) : (
          <>
            Send a 6-digit code to <span className="font-medium text-foreground">{email}</span> to finish signing in.
          </>
        )}
      </p>
      <AuthError>{error}</AuthError>
      <div className="mb-6 flex justify-center">
        <InputOTP maxLength={6} value={code} onChange={setCode} autoFocus autoComplete="one-time-code">
          <InputOTPGroup>
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <InputOTPSlot key={i} index={i} />
            ))}
          </InputOTPGroup>
        </InputOTP>
      </div>
      <SubmitButton busy={busy} busyLabel="Verifying..." disabled={busy || code.length < 6}>
        Verify and sign in
      </SubmitButton>
      <div className="mt-4 flex items-center justify-center gap-3 text-sm text-muted-foreground">
        <button type="button" onClick={send} disabled={sending} className="font-medium text-primary hover:underline disabled:opacity-60">
          {sending ? "Sending..." : sent ? "Send another code" : "Send code"}
        </button>
        <span aria-hidden="true">·</span>
        <button type="button" onClick={onBack} className="hover:underline">
          Back to sign in
        </button>
      </div>
    </form>
  );
}