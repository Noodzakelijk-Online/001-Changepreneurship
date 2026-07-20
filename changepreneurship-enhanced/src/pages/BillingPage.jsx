import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Coins, ReceiptText, WalletCards } from "lucide-react";
import apiService from "../services/api.js";

const euros = (value) => new Intl.NumberFormat("en-IE", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2,
}).format(Number(value || 0));

export default function BillingPage() {
  const [billing, setBilling] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [creditAmount, setCreditAmount] = useState(100);
  const [checkoutPending, setCheckoutPending] = useState(false);

  useEffect(() => {
    apiService.get("/v1/billing/usage")
      .then((response) => {
        if (response?.success) setBilling(response.data);
        else setError(response?.error || "Unable to load usage information.");
      })
      .catch(() => setError("Unable to load usage information."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="flex min-h-screen items-center justify-center bg-slate-950 text-sm text-slate-400">Loading usage and receipts…</div>;

  const account = billing?.account || {};
  const pricing = billing?.pricing || {};
  const usage = billing?.usage || [];
  const replenishment = billing?.replenishment || {};
  const checkoutState = new URLSearchParams(window.location.search).get("checkout");
  const creditCost = Number(creditAmount || 0) * Number(pricing.credit_value_eur || 0.1);

  const startCheckout = async () => {
    setError(null);
    setCheckoutPending(true);
    try {
      const response = await apiService.post("/v1/billing/credit-checkout", { credits: Number(creditAmount) });
      if (!response?.success || !response.data?.checkout?.url) {
        setError(response?.error || "Unable to create secure checkout.");
        return;
      }
      window.location.assign(response.data.checkout.url);
    } catch {
      setError("Unable to create secure checkout.");
    } finally {
      setCheckoutPending(false);
    }
  };

  return <div className="min-h-screen bg-slate-950 text-white">
    <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <header className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-300">Transparent usage</p>
        <h1 className="mt-2 text-3xl font-black tracking-tight">Usage, balance and receipts</h1>
        <p className="mt-3 text-sm leading-relaxed text-slate-400">Changepreneurship charges only for attributable resource use. Your venture work is never locked behind a plan tier.</p>
      </header>

      {error && <div className="mt-6 flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200"><AlertTriangle className="h-4 w-4 shrink-0" />{error}</div>}
      {checkoutState === "success" && <div className="mt-6 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-100"><CheckCircle2 className="h-4 w-4 shrink-0" />Payment received. Your balance updates as soon as the signed payment confirmation is processed.</div>}
      {checkoutState === "cancelled" && <div className="mt-6 flex items-center gap-2 rounded-xl border border-slate-500/30 bg-slate-500/10 px-4 py-3 text-sm text-slate-300"><AlertTriangle className="h-4 w-4 shrink-0" />Checkout was cancelled; no credits were added.</div>}

      <section className="mt-8 grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/5 p-5"><WalletCards className="h-5 w-5 text-cyan-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Available balance</p><p className="mt-1 text-3xl font-black">{account.balance ?? 0} <span className="text-base text-slate-400">credits</span></p></div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"><Coins className="h-5 w-5 text-emerald-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Pricing rule</p><p className="mt-1 text-lg font-bold">Actual cost × {pricing.actual_cost_markup || 2.5}</p><p className="mt-1 text-xs text-slate-500">One credit represents {euros(pricing.credit_value_eur || 0.1)} of billed usage.</p></div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"><ReceiptText className="h-5 w-5 text-indigo-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">This cycle</p><p className="mt-1 text-3xl font-black">{account.monthly_spend ?? 0} <span className="text-base text-slate-400">credits used</span></p><p className="mt-1 text-xs text-slate-500">Cached and zero-cost actions are not charged.</p></div>
      </section>

      <section className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-5 sm:p-6">
        <div className="flex items-center gap-2"><CheckCircle2 className="h-5 w-5 text-emerald-300" /><h2 className="font-semibold">What you are paying for</h2></div>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">Every charge records the action, direct provider cost, billed credits and resulting balance. If a paid generation fails before value is delivered, its charge is refunded.</p>
      </section>

      <section className="mt-8 rounded-2xl border border-cyan-500/20 bg-cyan-500/[0.04] p-5 sm:p-6">
        <div className="flex items-start justify-between gap-4"><div><h2 className="font-semibold">Add prepaid credits</h2><p className="mt-2 text-sm leading-relaxed text-slate-400">One-time credit replenishment. This does not change your access or create a subscription.</p></div><Coins className="h-5 w-5 shrink-0 text-cyan-300" /></div>
        {replenishment.available ? <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end"><label className="block flex-1"><span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Credits</span><input type="number" min={replenishment.minimum_credits || 10} max={replenishment.maximum_credits || 10000} step="10" value={creditAmount} onChange={(event) => setCreditAmount(event.target.value)} className="mt-2 w-full rounded-lg border border-white/10 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-cyan-400" /></label><button type="button" onClick={startCheckout} disabled={checkoutPending} className="rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-bold text-slate-950 transition hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-60">{checkoutPending ? "Opening secure checkout…" : `Add credits · ${euros(creditCost)}`}</button></div> : <p className="mt-5 text-sm text-slate-500">Prepaid credit checkout is not configured yet. Existing credits and transparent receipts remain available.</p>}
      </section>

      <section className="mt-8 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03]">
        <div className="border-b border-white/10 px-5 py-4 sm:px-6"><h2 className="font-semibold">Recent receipts</h2></div>
        {usage.length === 0 ? <div className="px-5 py-12 text-center text-sm text-slate-500">No attributable usage has been charged yet.</div> : <div className="divide-y divide-white/8">{usage.map((entry) => <div key={entry.id} className="grid gap-2 px-5 py-4 text-sm sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center sm:px-6"><div><p className="font-medium text-slate-100">{entry.description || entry.action_type}</p><p className="mt-1 text-xs text-slate-500">{new Date(entry.created_at).toLocaleString()} · {entry.category.replaceAll("_", " ")}</p></div><p className="text-xs text-slate-400">Cost {euros(entry.actual_cost_eur)}</p><div className="text-left sm:text-right"><p className="font-semibold text-white">{entry.billed_credits} credits</p><p className={`mt-1 text-xs ${entry.status === "REFUNDED" ? "text-amber-300" : "text-emerald-300"}`}>{entry.status.toLowerCase()}</p></div></div>)}</div>}
      </section>
    </div>
  </div>;
}
