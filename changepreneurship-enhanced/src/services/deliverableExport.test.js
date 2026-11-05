import assert from 'node:assert/strict';
import test from 'node:test';

import { downloadDeliverableExport } from './deliverableExport.js';

function setup({ contentType = 'application/pdf', ok = true, body = new Blob(['pdf']) } = {}) {
  const calls = { fetch: [], downloads: [], revoked: [], handled: 0 };
  let current = true;
  const session = { token: 'session-token', generation: 4 };
  const apiService = {
    captureSession: () => session,
    getApiBaseUrl: () => '/api',
    getHeaders: value => ({ Authorization: `Bearer ${value.token}` }),
    isSessionCurrent: () => current,
    handleResponse: async () => {
      calls.handled += 1;
      return { success: false, error: 'PDF renderer unavailable' };
    },
  };
  const result = {
    calls,
    apiService,
    makeStale: () => { current = false; },
    fetcher: async (...args) => {
      calls.fetch.push(args);
      return {
        ok,
        headers: { get: name => name === 'content-type' ? contentType : null },
        blob: async () => body,
      };
    },
    documentRef: {
      createElement: tag => {
        assert.equal(tag, 'a');
        const link = {
          click: () => calls.downloads.push({ href: link.href, filename: link.download }),
          remove: () => { calls.removed = true; },
        };
        return link;
      },
    },
    urlApi: {
      createObjectURL: value => {
        assert.equal(value, body);
        return 'blob:export';
      },
      revokeObjectURL: value => calls.revoked.push(value),
    },
    schedule: callback => callback(),
  };
  return result;
}

test('PDF and HTML downloads use the owner session and matching response type', async () => {
  for (const [format, contentType] of [['pdf', 'application/pdf'], ['html', 'text/html; charset=utf-8']]) {
    const state = setup({ contentType });
    const result = await downloadDeliverableExport({
      ...state,
      backendKey: 'phase_2',
      format,
    });

    assert.equal(result.success, true);
    assert.equal(state.calls.fetch[0][0], `/api/v1/export/phase_2?format=${format}`);
    assert.equal(state.calls.fetch[0][1].headers.Authorization, 'Bearer session-token');
    assert.equal(state.calls.downloads[0].filename, `phase_2_changepreneurship.${format}`);
    assert.deepEqual(state.calls.revoked, ['blob:export']);
  }
});

test('audience exports route through /v1/export/audience/ and preserve branding query parameters', async () => {
  const state = setup({ contentType: 'application/pdf' });
  const result = await downloadDeliverableExport({
    ...state,
    backendKey: 'audience/mentor_brief',
    format: 'pdf',
    queryParams: {
      branding: 'CO_BRANDED',
      brand_name: 'TechStars',
    },
  });

  assert.equal(result.success, true);
  assert.equal(
    state.calls.fetch[0][0],
    '/api/v1/export/audience/mentor_brief?format=pdf&branding=CO_BRANDED&brand_name=TechStars',
  );
  assert.equal(state.calls.downloads[0].filename, 'audience_mentor_brief_changepreneurship.pdf');
});

test('stale session results are discarded before download', async () => {
  const state = setup();
  state.apiService.isSessionCurrent = () => false;

  const result = await downloadDeliverableExport({
    ...state,
    backendKey: 'phase_2',
    format: 'pdf',
  });

  assert.equal(result.stale, true);
  assert.equal(state.calls.downloads.length, 0);
  assert.equal(state.calls.handled, 0);
});

test('unexpected content type fails closed without creating a download', async () => {
  const state = setup({ contentType: 'text/html' });

  const result = await downloadDeliverableExport({
    ...state,
    backendKey: 'phase_2',
    format: 'pdf',
  });

  assert.equal(result.success, false);
  assert.match(result.error, /unexpected export format/);
  assert.equal(state.calls.downloads.length, 0);
});

test('server errors are delegated to session-aware API handling', async () => {
  const state = setup({ ok: false });

  const result = await downloadDeliverableExport({
    ...state,
    backendKey: 'phase_2',
    format: 'pdf',
  });

  assert.equal(result.error, 'PDF renderer unavailable');
  assert.equal(state.calls.handled, 1);
  assert.equal(state.calls.downloads.length, 0);
});

test('unsupported output formats do not contact the API', async () => {
  const state = setup();

  const result = await downloadDeliverableExport({
    ...state,
    backendKey: 'phase_2',
    format: 'docx',
  });

  assert.equal(result.success, false);
  assert.equal(state.calls.fetch.length, 0);
});
