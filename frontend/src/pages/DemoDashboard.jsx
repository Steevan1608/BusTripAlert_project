import React, { useEffect, useState } from 'react';
import { demoApi, extractApiErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function DemoDashboard() {
  const { user } = useAuth();
  const [statusData, setStatusData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    demoApi
      .getStatus()
      .then((res) => setStatusData(res.data?.data || null))
      .catch((err) => setError(extractApiErrorMessage(err, 'Demo access denied.')));
  }, []);

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-info text-dark mb-2">Protected Internal Demo</span>
        <h1 className="h3 fw-bold mb-1">Demo Control Workspace</h1>
        <p className="mb-0 text-white-50">
          Signed in as {user?.email} ({user?.role})
        </p>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {statusData && (
        <div className="bta-card p-4">
          <h2 className="h5 fw-bold mb-2">Internal Demo Status Verified</h2>
          <pre className="bg-light p-3 rounded small mb-0">
            {JSON.stringify(statusData, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
