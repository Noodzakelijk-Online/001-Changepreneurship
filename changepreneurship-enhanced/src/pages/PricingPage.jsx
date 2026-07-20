import React from "react";
import { ArrowRight, CheckCircle2, Coins, ReceiptText, Scale } from "lucide-react";
import { Link } from "react-router-dom";

const PRINCIPLES = [
  [Coins, "Pay for attributable usage", "A resource-consuming action is priced only when it has a direct provider cost."],
  [Scale, "Actual cost × 2.5", "The billed amount uses a clear 2.5× markup. There are no feature tiers or surprise debt."],
  [ReceiptText, "Receipts and refunds", "Every charge has a ledger receipt; failed paid work is reversed when no value is delivered."],
];

export default function PricingPage() {
  return <div className="min-h-screen bg-slate-950 text-white">
    <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6">
      <header className="mx-auto max-w-2xl text-center"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-300">Usage economics</p><h1 className="mt-3 text-4xl font-black tracking-tight sm:text-5xl">Clear pricing for real resource use.</h1><p className="mt-5 text-lg leading-relaxed text-slate-400">Changepreneurship does not sell access through subscription tiers. You can use the full venture-building system; metered actions show their attributable cost and receipt.</p></header>
      <section className="mt-12 grid gap-5 md:grid-cols-3">{PRINCIPLES.map(([Icon, title, body]) => <article key={title} className="rounded-2xl border border-white/10 bg-white/[0.03] p-6">{React.createElement(Icon, { className: "h-6 w-6 text-cyan-300" })}<h2 className="mt-5 text-lg font-bold">{title}</h2><p className="mt-2 text-sm leading-relaxed text-slate-400">{body}</p></article>)}</section>
      <section className="mx-auto mt-10 max-w-2xl rounded-2xl border border-cyan-500/25 bg-cyan-500/5 p-7 text-center"><CheckCircle2 className="mx-auto h-6 w-6 text-emerald-300" /><h2 className="mt-4 text-xl font-bold">See the full picture before spending.</h2><p className="mt-2 text-sm leading-relaxed text-slate-400">Your usage screen shows your balance, cost rule and every receipt. Cached or zero-cost work is free.</p><Link to="/billing" className="mt-6 inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-cyan-300">View usage and receipts <ArrowRight className="h-4 w-4" /></Link></section>
    </div>
  </div>;
}
