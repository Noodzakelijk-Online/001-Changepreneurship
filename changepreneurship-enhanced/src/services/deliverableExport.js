const EXPORT_FORMATS = Object.freeze({
  pdf: 'application/pdf',
  html: 'text/html',
});

export async function downloadDeliverableExport({
  apiService,
  backendKey,
  format,
  queryParams = {},
  fetcher = globalThis.fetch,
  documentRef = globalThis.document,
  urlApi = globalThis.URL,
  schedule = globalThis.setTimeout,
}) {
  const expectedType = EXPORT_FORMATS[format];
  if (!expectedType) return { success: false, error: 'Unsupported export format.' };

  const requestSession = apiService.captureSession();
  const searchParams = new URLSearchParams({ format });
  for (const [k, v] of Object.entries(queryParams)) {
    if (v !== undefined && v !== null && v !== '') {
      searchParams.set(k, String(v));
    }
  }

  const isAudience = String(backendKey).startsWith('audience/');
  const path = isAudience
    ? `audience/${encodeURIComponent(String(backendKey).slice(9))}`
    : encodeURIComponent(backendKey);

  const response = await fetcher(
    `${apiService.getApiBaseUrl()}/v1/export/${path}?${searchParams.toString()}`,
    { headers: apiService.getHeaders(requestSession) },
  );
  if (!apiService.isSessionCurrent(requestSession)) {
    return { success: false, stale: true };
  }
  if (!response.ok) {
    return apiService.handleResponse(response, requestSession);
  }
  if (!(response.headers?.get?.('content-type') || '').startsWith(expectedType)) {
    return {
      success: false,
      error: 'The server returned an unexpected export format. Please retry or use the other format.',
    };
  }

  const blob = await response.blob();
  if (!apiService.isSessionCurrent(requestSession)) {
    return { success: false, stale: true };
  }

  const objectUrl = urlApi.createObjectURL(blob);
  const downloadLink = documentRef.createElement('a');
  const safeKey = String(backendKey).replace(/[^a-zA-Z0-9_-]/g, '_');
  downloadLink.href = objectUrl;
  downloadLink.download = `${safeKey}_changepreneurship.${format}`;
  downloadLink.click();
  downloadLink.remove?.();
  schedule(() => urlApi.revokeObjectURL(objectUrl), 0);
  return { success: true };
}
