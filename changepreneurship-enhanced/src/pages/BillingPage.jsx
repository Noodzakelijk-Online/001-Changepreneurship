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

  return <div className="min-h-screen bg-slate-950 text-white">
    <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <header className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-300">Transparent usage</p>
        <h1 className="mt-2 text-3xl font-black tracking-tight">Usage, balance and receipts</h1>
        <p className="mt-3 text-sm leading-relaxed text-slate-400">Changepreneurship charges only for attributable resource use. Your venture work is never locked behind a plan tier.</p>
      </header>

      {error && <div className="mt-6 flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200"><AlertTriangle className="h-4 w-4 shrink-0" />{error}</div>}

      <section className="mt-8 grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-cyan-500/20 bg-cyan-500/5 p-5"><WalletCards className="h-5 w-5 text-cyan-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Available balance</p><p className="mt-1 text-3xl font-black">{account.balance ?? 0} <span className="text-base text-slate-400">credits</span></p></div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"><Coins className="h-5 w-5 text-emerald-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">Pricing rule</p><p className="mt-1 text-lg font-bold">Actual cost × {pricing.actual_cost_markup || 2.5}</p><p className="mt-1 text-xs text-slate-500">One credit represents {euros(pricing.credit_value_eur || 0.1)} of billed usage.</p></div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5"><ReceiptText className="h-5 w-5 text-indigo-300" /><p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">This cycle</p><p className="mt-1 text-3xl font-black">{account.monthly_spend ?? 0} <span className="text-base text-slate-400">credits used</span></p><p className="mt-1 text-xs text-slate-500">Cached and zero-cost actions are not charged.</p></div>
      </section>

      <section className="mt-8 rounded-2xl border border-white/10 bg-white/[0.03] p-5 sm:p-6">
        <div className="flex items-center gap-2"><CheckCircle2 className="h-5 w-5 text-emerald-300" /><h2 className="font-semibold">What you are paying for</h2></div>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">Every charge records the action, direct provider cost, billed credits and resulting balance. If a paid generation fails before value is delivered, its charge is refunded.</p>
      </section>

      <section className="mt-8 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.03]">
        <div className="border-b border-white/10 px-5 py-4 sm:px-6"><h2 className="font-semibold">Recent receipts</h2></div>
        {usage.length === 0 ? <div className="px-5 py-12 text-center text-sm text-slate-500">No attributable usage has been charged yet.</div> : <div className="divide-y divide-white/8">{usage.map((entry) => <div key={entry.id} className="grid gap-2 px-5 py-4 text-sm sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-center sm:px-6"><div><p className="font-medium text-slate-100">{entry.description || entry.action_type}</p><p className="mt-1 text-xs text-slate-500">{new Date(entry.created_at).toLocaleString()} · {entry.category.replaceAll("_", " ")}</p></div><p className="text-xs text-slate-400">Cost {euros(entry.actual_cost_eur)}</p><div className="text-left sm:text-right"><p className="font-semibold text-white">{entry.billed_credits} credits</p><p className={`mt-1 text-xs ${entry.status === "REFUNDED" ? "text-amber-300" : "text-emerald-300"}`}>{entry.status.toLowerCase()}</p></div></div>)}</div>}
      </section>
    </div>
  </div>;
}
