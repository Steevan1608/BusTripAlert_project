import React, { useCallback, useEffect, useState } from 'react';
import { API_BASE_URL, extractApiErrorMessage, healthApi } from '../api/client';

export default function ApiConnectionPanel() {
  const [state, setState] = useState({
    loading: true,
    ok: false,
    data: null,
    latencyMs: null,
    error: '',
  });

  const checkHealth = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: '' }));
    const start = performance.now();
    try {
      const resp = await healthApi.check();
      const elapsed = Math.round(performance.now() - start);
      setState({
        loading: false,
        ok: Boolean(resp.data?.success),
        data: resp.data?.data || null,
        latencyMs: elapsed,
        error: '',
      });
    } catch (err) {
      setState({
        loading: false,
        ok: false,
        data: null,
        latencyMs: null,
        error: extractApiErrorMessage(err, 'Unable to reach Django backend.'),
      });
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  return (
    <div className="bta-card p-4">
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div>
          <h2 className="h5 fw-bold mb-1">Backend API &amp; CORS Connection Test</h2>
          <p className="small text-muted mb-0">
            Live round-trip check to <code>{API_BASE_URL}/api/v1/health/</code>
          </p>
        </div>
        <button
          type="button"
          className="btn btn-sm btn-bta-primary"
          onClick={checkHealth}
          disabled={state.loading}
        >
          {state.loading ? 'Testing...' : 'Re-Test Connection'}
        </button>
      </div>

      {state.loading ? (
        <div className="text-muted small">Contacting backend health endpoint...</div>
      ) : state.ok && state.data ? (
        <div className="alert alert-success mb-0 small">
          <div className="fw-bold mb-1">
            Connected: {state.data.service} ({state.data.status.toUpperCase()})
          </div>
          <div>
            Database: <strong>{state.data.database}</strong> | CORS:{' '}
            <strong>{state.data.cors_enabled ? 'enabled' : 'disabled'}</strong> | Latency:{' '}
            <strong>{state.latencyMs} ms</strong>
          </div>
        </div>
      ) : (
        <div className="alert alert-danger mb-0 small">
          Connection failed: {state.error}
        </div>
      )}
    </div>
  );
}
