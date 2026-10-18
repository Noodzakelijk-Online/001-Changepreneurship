import React from "react";
import { ArrowRight, CheckCircle2, Coins, ReceiptText, Scale } from "lucide-react";
import { Link } from "react-router";

const PRINCIPLES = [
  [Coins, "Pay for attributable usage", "A resource-consuming action is priced only when it has a direct provider cost."],
  [Scale, "Actual cost × 2.5", "The billed amount uses a clear 2.5× markup. There are no feature tiers or surprise debt."],
  [ReceiptText, "Receipts and refunds", "Every charge has a ledger receipt; failed paid work is reversed when no value is delivered."],
];

export default function PricingPage() {
  return <div className="min-h-screen bg-background text-foreground">
    <div className="mx-auto max-w-5xl px-4 py-16 sm:px-6">
      <header className="mx-auto max-w-2xl text-center"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">Usage economics</p><h1 className="mt-3 text-4xl font-black tracking-tight sm:text-5xl">Clear pricing for real resource use.</h1><p className="mt-5 text-lg leading-relaxed text-muted-foreground">Changepreneurship does not sell access through subscription tiers. You can use the full venture-building system; metered actions show their attributable cost and receipt.</p></header>
      <section className="mt-12 grid gap-5 md:grid-cols-3">{PRINCIPLES.map(([Icon, title, body]) => <article key={title} className="rounded-2xl border border-border bg-muted p-6">{React.createElement(Icon, { className: "h-6 w-6 text-primary" })}<h2 className="mt-5 text-lg font-bold">{title}</h2><p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p></article>)}</section>
      <section className="mx-auto mt-10 max-w-2xl rounded-2xl border border-primary/25 bg-primary/5 p-7 text-center"><CheckCircle2 className="mx-auto h-6 w-6 text-emerald-700" /><h2 className="mt-4 text-xl font-bold">See the full picture before spending.</h2><p className="mt-2 text-sm leading-relaxed text-muted-foreground">Your usage screen shows your balance, cost rule and every receipt. Cached or zero-cost work is free.</p><Link to="/billing" className="mt-6 inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-muted-foreground transition-colors hover:bg-primary">View usage and receipts <ArrowRight className="h-4 w-4" /></Link></section>
    </div>
  </div>;
}
