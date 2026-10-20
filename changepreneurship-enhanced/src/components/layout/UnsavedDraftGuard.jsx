import { useCallback, useEffect, useState } from 'react'
import { useBlocker } from 'react-router'
import apiService from '../../services/api.js'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '../ui/alert-dialog.jsx'

/** Internal links and browser Back get the same explicit draft-loss decision. */
export default function UnsavedDraftGuard({ when, busy = false }) {
  const { locale } = useI18n()
  const text = (nl, en) => locale === 'nl' ? nl : en
  const [signOutRequest, setSignOutRequest] = useState(null)
  useEffect(() => {
    const handleSignOut = event => {
      if (!(typeof when === 'function' ? when() : when) || typeof event.detail?.proceed !== 'function') return
      event.preventDefault()
      setSignOutRequest(() => event.detail.proceed)
    }
    window.addEventListener('cp:request-sign-out', handleSignOut)
    return () => window.removeEventListener('cp:request-sign-out', handleSignOut)
  }, [when])
  const shouldBlock = useCallback(({ currentLocation, nextLocation }) => {
    if (!apiService.isAuthenticated() || ['/login', '/account-deleted'].includes(nextLocation.pathname)) return false
    return currentLocation.pathname !== nextLocation.pathname && (typeof when === 'function' ? when() : when)
  }, [when])
  const blocker = useBlocker(shouldBlock)
  const stay = () => { setSignOutRequest(null); blocker.reset?.() }
  const leave = () => {
    if (busy) return
    if (signOutRequest) { setSignOutRequest(null); signOutRequest() }
    else blocker.proceed?.()
  }
  return <AlertDialog open={blocker.state === 'blocked' || Boolean(signOutRequest)}>
    <AlertDialogContent className="bg-card" onEscapeKeyDown={event => { event.preventDefault(); stay() }}>
      <AlertDialogHeader>
        <AlertDialogTitle>{busy ? text('Er wordt nog gewerkt', 'An operation is still running') : text('Je hebt een niet-opgeslagen concept', 'You have an unsaved draft')}</AlertDialogTitle>
        <AlertDialogDescription>{busy
          ? text('Blijf op deze pagina tot de bewerking is afgerond. Zo kun je het resultaat controleren.', 'Stay on this page until the operation finishes so you can check its result.')
          : text('Als je deze pagina verlaat, gaan je niet-opgeslagen wijzigingen verloren. Blijf om verder te werken of sla ze eerst op.', 'Leaving this page discards unsaved changes. Stay to keep working or save them first.')}</AlertDialogDescription>
      </AlertDialogHeader>
      <AlertDialogFooter>
        <AlertDialogCancel onClick={stay}>{text('Blijven', 'Stay here')}</AlertDialogCancel>
        {!busy && <AlertDialogAction onClick={leave}>{signOutRequest ? text('Concept verlaten en uitloggen', 'Discard draft and sign out') : text('Concept verlaten', 'Leave without saving')}</AlertDialogAction>}
      </AlertDialogFooter>
    </AlertDialogContent>
  </AlertDialog>
}
