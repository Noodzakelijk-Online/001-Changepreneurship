import apiService from '../services/api';

/**
 * Privacy-safe daily aggregate funnel telemetry (zero PII).
 */
export function trackFunnelEvent(eventName, locale = 'en') {
  try {
    apiService
      .post('/v1/public/funnel-event', {
        event_name: eventName,
        locale: locale === 'nl' ? 'nl' : 'en',
      })
      .catch(() => null);
  } catch {
    // Telemetry is best-effort and never blocks user flows.
  }
}
