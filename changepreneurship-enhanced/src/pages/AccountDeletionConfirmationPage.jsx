import { CheckCircle2 } from 'lucide-react'
import { useMemo } from 'react'
import { useLocation, useNavigate } from 'react-router'

import {
  ACCOUNT_DELETION_RECEIPT_TTL_MS,
  clearDeletionReceipt,
  readDeletionReceipt,
  sanitizeDeletionReceipt,
} from '../lib/accountDeletionState.js'

const RETAINED_RECEIPT_NOTE =
  'This random receipt ID and deletion time are non-identifying proof that the deletion completed.'

export default function AccountDeletionConfirmationPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const receipt = useMemo(() => {
    const currentTime = Date.now()
    const routeExpiry = Number(location.state?.receiptExpiresAt)
    const routeReceipt = Number.isFinite(routeExpiry)
      && routeExpiry > currentTime
      && routeExpiry <= currentTime + ACCOUNT_DELETION_RECEIPT_TTL_MS
      ? sanitizeDeletionReceipt(location.state?.receipt)
      : null
    return routeReceipt || readDeletionReceipt()
  }, [location.state])

  const finish = () => {
    clearDeletionReceipt()
    navigate('/', { replace: true })
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0a0a0f] px-4 py-12 text-white">
      <section
        aria-labelledby="account-deletion-result-title"
        className="w-full max-w-lg rounded-2xl border border-white/10 bg-white/[0.03] p-6 shadow-2xl shadow-black/30 sm:p-8"
        data-testid="account-deletion-confirmation"
      >
        {receipt ? (
          <>
            <CheckCircle2 aria-hidden="true" className="h-9 w-9 text-emerald-300" />
            <h1 id="account-deletion-result-title" className="mt-5 text-2xl font-bold">
              Account deleted
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              Your session has ended and personal account data is no longer available in this browser.
            </p>
            <dl className="mt-6 space-y-4 rounded-xl border border-white/10 bg-black/20 p-4 text-sm">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">Receipt ID</dt>
                <dd className="mt-1 break-all font-mono text-xs text-slate-200 sm:text-sm">{receipt.receipt_id}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">Deleted at</dt>
                <dd className="mt-1 text-slate-200">
                  <time dateTime={receipt.deleted_at}>{new Date(receipt.deleted_at).toLocaleString()}</time>
                </dd>
              </div>
            </dl>
            <p className="mt-4 text-xs leading-5 text-slate-500">{RETAINED_RECEIPT_NOTE}</p>
            <button
              type="button"
              onClick={finish}
              className="mt-7 min-h-11 w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
            >
              Finish and clear this receipt
            </button>
          </>
        ) : (
          <>
            <h1 id="account-deletion-result-title" className="text-2xl font-bold">
              Deletion confirmation unavailable
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              This page does not contain a valid deletion receipt. Contact support if you need confirmation.
            </p>
            <button
              type="button"
              onClick={finish}
              className="mt-7 min-h-11 w-full rounded-lg border border-white/15 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-white/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
            >
              Return home
            </button>
          </>
        )}
      </section>
    </main>
  )
}
