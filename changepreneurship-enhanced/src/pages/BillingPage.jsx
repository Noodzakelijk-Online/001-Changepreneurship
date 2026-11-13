import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Coins, ReceiptText, WalletCards } from "lucide-react";
import apiService from "../services/api.js";
import { formatReceiptCost } from "../lib/billingAmounts.js";
import { isBillingSnapshot } from "../lib/billingSnapshot.js";

const euros = (value) => new Intl.NumberFormat("en-IE", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2,
}).format(Number(value || 0));

function ReceiptCost({ entry }) {
  const amount = formatReceiptCost(entry);
  const label = entry.category === 'CREDIT_PURCHASE' ? 'Purchase amount' : 'Provider cost';
  if (amount.length <= 40) return <p className="break-all text-xs text-muted-foreground">{label}: {amount}</p>;
  return <details className="min-w-0 text-xs text-muted-foreground">
    <summary className="cursor-pointer">Show full {label.toLowerCase()}</summary>
    <p className="mt-2 break-all">{amount}</p>
  </details>;
}

function CreditTotal({ value, label, unit }) {
  const exact = value == null ? 'Unavailable' : String(value);
  const shortened = exact.length > 14;
  return <div className="mt-1">
    <p className="break-all text-3xl font-black">{shortened ? `${exact.slice(0, 9)}…` : exact} <span className="whitespace-nowrap text-base text-muted-foreground">{unit}</span></p>
    {shortened && <details className="mt-2 text-sm text-foreground">
      <summary className="cursor-pointer">Show exact {label}</summary>
      <p className="mt-2 break-all">{exact} {unit}</p>
    </details>}
  </div>;
}

function ReceiptCredits({ entry }) {
  const purchase = entry.category === 'CREDIT_PURCHASE';
  const status = (purchase && entry.reversal_status) || entry.status;
  const adjusted = purchase && ['PARTIALLY_REVERSED', 'REVERSED'].includes(status);
  const amount = String(entry.billed_credits ?? 'Unavailable');
  return <div className="min-w-0 text-left sm:text-right">
    <p className="break-all font-semibold text-foreground">{purchase ? `${amount.replace(/^-/, '')} credits purchased` : `${amount} credits`}</p>
    <p className={`mt-1 text-xs ${adjusted || status === 'REFUNDED' ? 'text-amber-800' : 'text-emerald-700'}`}>{String(status || 'unavailable').toLowerCase().replaceAll('_', ' ')}</p>
    {adjusted ? <div className="mt-2 space-y-1 break-all text-xs text-muted-foreground">
      <p>Payment adjustment: {entry.reversed_credits ?? 'Unavailable'} credits</p>
      <p>Net purchased credits: {entry.net_credited_credits ?? 'Unavailable'}</p>
    </div> : null}
  </div>;
}

export default function BillingPage() {
  const [billing, setBilling] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [loadError, setLoadError] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [creditAmount, setCreditAmount] = useState(100);
  const [checkoutPending, setCheckoutPending] = useState(false);
  const [monthlyCapInput, setMonthlyCapInput] = useState("");
  const [capSaving, setCapSaving] = useState(false);
  const [capMessage, setCapMessage] = useState(null);
  const [institutional, setInstitutional] = useState(null);
  const [institutionalLoading, setInstitutionalLoading] = useState(true);
  const [institutionType, setInstitutionType] = useState("UNIVERSITY");
  const [organizationName, setOrganizationName] = useState("");
  const [officialWebsite, setOfficialWebsite] = useState("");
  const [institutionalSaving, setInstitutionalSaving] = useState(false);
  const [institutionalMessage, setInstitutionalMessage] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    apiService.get("/v1/billing/usage", { signal: controller.signal })
      .then((response) => {
        if (controller.signal.aborted) return;
        if (response?.success && isBillingSnapshot(response.data)) {
          setBilling(response.data);
          const cap = response.data?.account?.monthly_cap;
          setMonthlyCapInput(cap == null ? "" : String(cap));
        }
        else setLoadError(true);
      })
      .catch(() => { if (!controller.signal.aborted) setLoadError(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [loadAttempt]);

  const retryUsage = () => {
    setLoadError(false);
    setError(null);
    setLoading(true);
    setLoadAttempt((attempt) => attempt + 1);
  };

  useEffect(() => {
    apiService.get("/v1/credits/institutional-verification")
      .then((response) => {
        if (response?.success) setInstitutional(response.data);
        else setInstitutionalMessage("Institutional pricing status is temporarily unavailable.");
      })
      .catch(() => setInstitutionalMessage("Institutional pricing status is temporarily unavailable."))
      .finally(() => setInstitutionalLoading(false));
  }, []);

  if (loading) return <div className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-400">Loading usage and receipts…</div>;

  const account = billing?.account || {};
  const pricing = billing?.pricing || {};
  const usage = billing?.usage || [];
  const replenishment = billing?.replenishment || {};
  const checkoutState = new URLSearchParams(window.location.search).get("checkout");
  const creditCost = Number(creditAmount || 0) * Number(pricing.credit_value_eur);

  const startCheckout = async () => {
    if (!billing || checkoutPending) return;
    setError(null);
    setCheckoutPending(true);
    try {
      const response = await apiService.post("/v1/billing/credit-checkout", { credits: Number(creditAmount) });
      if (!response?.success || !response.data?.checkout?.url) {
        setError("Unable to create secure checkout. Your recorded balance and receipts are unchanged on this page.");
        return;
      }
      window.location.assign(response.data.checkout.url);
    } catch {
      setError("Unable to create secure checkout.");
    } finally {
      setCheckoutPending(false);
    }
  };

  const saveMonthlyCap = async () => {
    setError(null);
    setCapMessage(null);
    const cap = monthlyCapInput.trim() === "" ? null : Number(monthlyCapInput);
    if (cap !== null && (!Number.isSafeInteger(cap) || cap < 0 || cap > 1_000_000)) {
      setError("Enter a whole-credit cap from 0 to 1,000,000, or leave it blank for no cap.");
      return;
    }

    setCapSaving(true);
    try {
      const response = await apiService.patch("/v1/credits/cap", { monthly_cap: cap });
      if (!response?.success || !response.data?.account) {
        setError(response?.error || "Unable to save your monthly cap.");
        return;
      }
      setBilling((current) => current ? { ...current, account: response.data.account } : current);
      setMonthlyCapInput(response.data.account.monthly_cap == null ? "" : String(response.data.account.monthly_cap));
      setCapMessage(response.data.account.monthly_cap == null
        ? "Monthly cap removed. Paid actions can use your available balance."
        : `Monthly cap saved at ${response.data.account.monthly_cap.toLocaleString()} credits.`);
    } catch {
      setError("Unable to save your monthly cap.");
    } finally {
      setCapSaving(false);
    }
  };

  const submitInstitutionalRequest = async (event) => {
    event.preventDefault();
    setInstitutionalMessage(null);
    setInstitutionalSaving(true);
    try {
      const response = await apiService.post("/v1/credits/institutional-verification", {
        institution_type: institutionType,
        organization_name: organizationName.trim(),
        official_website: officialWebsite.trim(),
      });
      if (!response?.success || !response.data?.request) {
        setInstitutionalMessage(response?.error || "Unable to submit your verification request.");
        return;
      }
      setInstitutional((current) => ({
        ...(current || {}),
        request: response.data.request,
        pricing_status: "STANDARD",
        verification_status: response.data.request.status,
        markup_multiplier: 2.5,
      }));
      setInstitutionalMessage("Request submitted. Organization verification does not change the uniform usage rate of actual provider cost × 2.5.");
      setOrganizationName("");
      setOfficialWebsite("");
    } catch {
      setInstitutionalMessage("Unable to submit your verification request.");
    } finally {
      setInstitutionalSaving(false);
    }
  };

  return <div className="min-h-screen bg-slate-950 text-white">
    <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <header className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">Transparent usage</p>
        <h1 className="mt-2 text-3xl font-black tracking-tight">Usage, balance and receipts</h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">Changepreneurship charges only for attributable resource use. Your venture work is never locked behind a plan tier.</p>
      </header>

      {error && <div role="alert" className="mt-6 flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-800"><AlertTriangle aria-hidden="true" className="h-4 w-4 shrink-0" />{error}</div>}
      {checkoutState === "success" && <div role="status" className="mt-6 flex items-center gap-2 rounded-xl border border-border/30 bg-muted/10 px-4 py-3 text-sm text-foreground"><ReceiptText className="h-4 w-4 shrink-0" />You returned from checkout. This link does not confirm payment. Credits are added only after a verified payment confirmation; reload to check your latest balance and receipts.</div>}
      {checkoutState === "cancelled" && <div role="status" className="mt-6 flex items-center gap-2 rounded-xl border border-border/30 bg-muted/10 px-4 py-3 text-sm text-foreground"><AlertTriangle className="h-4 w-4 shrink-0" />You returned from checkout without completing it here. Check your balance and receipts for any payment processed separately.</div>}

      {loadError ? <section role="alert" className="mt-8 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-5 text-sm text-amber-800">
        <h2 className="flex items-center gap-2 font-semibold"><AlertTriangle aria-hidden="true" className="h-5 w-5 shrink-0" />Unable to load usage information</h2>
        <p className="mt-2 leading-relaxed">Your balance, receipts and current checkout availability could not be verified. This does not mean your balance or usage is zero.</p>
        <button type="button" onClick={retryUsage} className="mt-4 rounded-lg bg-amber-200 px-4 py-2.5 font-semibold text-muted-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-amber-200">Retry usage information</button>
      </section> : <>
      <section className="mt-8 grid gap-4 md:grid-cols-3">
        <div className="min-w-0 rounded-2xl border border-primary/20 bg-primary/5 p-5"><WalletCards className="h-5 w-5 text-primary" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Available balance</p><CreditTotal value={account.balance} label="balance" unit="credits" /></div>
        <div className="rounded-2xl border border-border bg-muted p-5"><Coins className="h-5 w-5 text-emerald-700" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Pricing rule</p><p className="mt-1 text-lg font-bold">Actual cost × {pricing.actual_cost_markup}</p><p className="mt-1 text-xs text-muted-foreground">One credit represents {euros(pricing.credit_value_eur)} of billed usage.</p></div>
        <div className="min-w-0 rounded-2xl border border-border bg-muted p-5"><ReceiptText className="h-5 w-5 text-primary" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">This cycle</p><CreditTotal value={account.monthly_spend} label="cycle usage" unit="credits used" /><p className="mt-1 text-xs text-muted-foreground">Cached and zero-cost actions are not charged.</p></div>
      </section>

      <section className="mt-8 rounded-2xl border border-cyan-500/20 bg-cyan-500/[0.04] p-5 sm:p-6" aria-labelledby="institutional-verification-heading">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="institutional-verification-heading" className="font-semibold">Institutional verification</h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
              Institutions use the same actual provider cost × 2.5 rate as direct founders. A reviewer checks organization details; verification does not change usage pricing.
            </p>
          </div>
          <CheckCircle2 className={`h-5 w-5 shrink-0 ${institutional?.verification_status === "VERIFIED" ? "text-emerald-300" : "text-cyan-300"}`} />
        </div>
        <div className="mt-4 rounded-xl border border-white/10 bg-slate-950/50 px-4 py-3 text-sm" role="status" aria-live="polite">
          {institutionalLoading
            ? "Checking your organization verification status…"
            : !institutional
              ? "Verification status could not be loaded. Refresh the page before submitting a request."
              : institutional?.verification_status === "VERIFIED"
            ? "Organization verified · the uniform usage rate remains actual provider cost × 2.5."
            : institutional?.request?.status === "PENDING"
              ? "Under review · the uniform usage rate remains actual provider cost × 2.5."
              : institutional?.request?.status === "REJECTED"
                ? "Not verified · usage pricing is unchanged. You may submit a new request."
                : institutional?.request?.status === "REVOKED"
                  ? "Verification revoked · usage pricing is unchanged. You may submit a new request."
                  : "Current rate: actual provider cost × 2.5."}
        </div>
        {institutionalMessage && <p className="mt-3 text-sm text-cyan-100" role="status">{institutionalMessage}</p>}
        {!institutionalLoading && institutional && institutional.verification_status !== "VERIFIED" && institutional?.request?.status !== "PENDING" && <form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={submitInstitutionalRequest}>
          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Organization type</span>
            <select value={institutionType} onChange={(event) => setInstitutionType(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-400">
              <option value="UNIVERSITY">University</option>
              <option value="INCUBATOR">Incubator</option>
              <option value="NONPROFIT">Nonprofit</option>
            </select>
          </label>
          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Organization name</span>
            <input required maxLength={200} value={organizationName} onChange={(event) => setOrganizationName(event.target.value)} placeholder="Your organization’s registered name" className="mt-2 w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-400" />
          </label>
          <label className="block sm:col-span-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Official website</span>
            <input required type="url" maxLength={500} pattern="https://.*" value={officialWebsite} onChange={(event) => setOfficialWebsite(event.target.value)} placeholder="https://example.org" className="mt-2 w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-400" />
            <span className="mt-2 block text-xs text-slate-500">We ask only for your organization’s public website. Do not submit personal or confidential documents.</span>
          </label>
          <div className="sm:col-span-2">
            <button type="submit" disabled={institutionalSaving || !organizationName.trim() || !officialWebsite.trim()} className="rounded-lg border border-cyan-300/40 px-4 py-2.5 text-sm font-semibold text-cyan-100 transition hover:bg-cyan-300/10 disabled:cursor-not-allowed disabled:opacity-60">
              {institutionalSaving ? "Submitting request…" : "Request institutional verification"}
            </button>
          </div>
        </form>}
      </section>

      <section className="mt-8 rounded-2xl border border-amber-500/20 bg-amber-500/[0.04] p-5 sm:p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-semibold">Monthly spending cap</h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
              Choose the maximum credits paid actions may use this cycle. Once reached, paid actions stop; free actions and your account balance remain available. Leave blank for no cap.
            </p>
          </div>
          <WalletCards className="h-5 w-5 shrink-0 text-amber-300" />
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
          <label className="block">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Credits per cycle</span>
            <input
              aria-label="Monthly spending cap in credits"
              type="number"
              min="0"
              max="1000000"
              step="1"
              inputMode="numeric"
              placeholder="No cap"
              value={monthlyCapInput}
              onChange={(event) => setMonthlyCapInput(event.target.value)}
              className="mt-2 w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-amber-300"
            />
          </label>
          <button
            type="button"
            onClick={saveMonthlyCap}
            disabled={capSaving}
            className="rounded-lg border border-amber-300/40 px-4 py-2.5 text-sm font-semibold text-amber-100 transition hover:bg-amber-300/10 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {capSaving ? "Saving cap…" : "Save monthly cap"}
          </button>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {account.monthly_cap == null
            ? "Current setting: no cap."
            : `Current setting: ${Number(account.monthly_cap).toLocaleString()} credits (about ${euros(Number(account.monthly_cap) * Number(pricing.credit_value_eur || 0.1))} of usage).`}
          {account.monthly_cap != null && Number(account.monthly_spend || 0) >= Number(account.monthly_cap)
            ? " This cycle’s cap is already reached; new paid actions will be blocked."
            : " This limits usage only; prepaid credit purchases do not raise the cap."}
        </p>
        {capMessage && <p className="mt-3 text-sm text-emerald-300" role="status">{capMessage}</p>}
      </section>

      <section className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-5 sm:p-6">
        <div className="flex items-center gap-2"><CheckCircle2 className="h-5 w-5 text-emerald-300" /><h2 className="font-semibold">What you are paying for</h2></div>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">Every charge records the action, direct provider cost, billed credits and resulting balance. If a paid generation fails before value is delivered, its charge is refunded.</p>
      </section>

      <section className="mt-8 rounded-2xl border border-primary/20 bg-primary/[0.04] p-5 sm:p-6">
        <div className="flex items-start justify-between gap-4"><div><h2 className="font-semibold">Add prepaid credits</h2><p className="mt-2 text-sm leading-relaxed text-muted-foreground">One-time credit replenishment (minimum {replenishment.minimum_credits || 100} credits). This does not change your access or create a subscription.</p></div><Coins className="h-5 w-5 shrink-0 text-primary" /></div>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-300">
          <span>Accepted via Stripe Checkout:</span>
          {(replenishment.supported_payment_methods || billing?.supported_payment_methods || ['card', 'ideal']).map((method) => (
            <span key={method} className="rounded-md border border-white/15 bg-white/5 px-2 py-0.5 font-semibold uppercase tracking-wide">
              {method === 'ideal' ? 'iDEAL' : 'Card'}
            </span>
          ))}
        </div>
        {replenishment.available ? <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end"><label className="block flex-1"><span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Credits</span><input type="number" min={replenishment.minimum_credits || 100} max={replenishment.maximum_credits || 10000} step="10" value={creditAmount} onChange={(event) => setCreditAmount(event.target.value)} className="mt-2 w-full rounded-lg border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary" /></label><button type="button" onClick={startCheckout} disabled={checkoutPending} className="rounded-lg bg-primary px-4 py-2.5 text-sm font-bold text-muted-foreground transition hover:bg-primary disabled:cursor-not-allowed disabled:opacity-60">{checkoutPending ? "Opening secure checkout…" : `Add credits · ${euros(creditCost)}`}</button></div> : <p className="mt-5 text-sm text-muted-foreground">Prepaid credit checkout is not configured yet. Existing credits and transparent receipts remain available.</p>}
      </section>

      <section className="mt-8 overflow-hidden rounded-2xl border border-border bg-muted">
        <div className="border-b border-border px-5 py-4 sm:px-6"><h2 className="font-semibold">Recent receipts</h2></div>
        {usage.length === 0 ? <div className="px-5 py-12 text-center text-sm text-muted-foreground">No receipts to show.</div> : <div className="divide-y divide-white/8">{usage.map((entry) => <div key={entry.id} className="grid gap-2 px-5 py-4 text-sm sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)] sm:items-center sm:px-6"><div><p className="font-medium text-foreground">{entry.description || entry.action_type}</p><p className="mt-1 text-xs text-muted-foreground">{new Date(entry.created_at).toLocaleString()} · {entry.category.replaceAll("_", " ")}</p></div><ReceiptCost entry={entry} /><ReceiptCredits entry={entry} /></div>)}</div>}
      </section>
      </>}
    </div>
  </div>;
}
