import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { extractApiErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function DemoLoginPage() {
  const { loginDemo } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [internalKey, setInternalKey] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await loginDemo(email, password, internalKey);
      navigate('/dashboard/demo', { replace: true });
    } catch (err) {
      setError(
        extractApiErrorMessage(err, 'Protected internal demo authentication failed.')
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-6 col-lg-5">
          <div className="bta-card p-4">
            <span className="badge bg-warning text-dark fw-semibold mb-2">
              Restricted Internal Access
            </span>
            <h1 className="h4 fw-bold mb-1">Protected Internal Demo Login</h1>
            <p className="small text-muted mb-4">
              Requires an internal DEMO or ADMIN account and a valid internal access key.
            </p>

            {error && <div className="alert alert-danger small">{error}</div>}

            <form onSubmit={handleSubmit}>
              <div className="mb-3">
                <label className="form-label fw-semibold">Internal Demo Email</label>
                <input
                  type="email"
                  className="form-control"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="demo@bustripalert.com"
                />
              </div>

              <div className="mb-3">
                <label className="form-label fw-semibold">Password</label>
                <input
                  type="password"
                  className="form-control"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>

              <div className="mb-4">
                <label className="form-label fw-semibold">Internal Demo Access Key</label>
                <input
                  type="password"
                  className="form-control"
                  value={internalKey}
                  onChange={(e) => setInternalKey(e.target.value)}
                  required
                  placeholder="X-Demo-Internal-Key"
                />
              </div>

              <button
                type="submit"
                className="btn btn-bta-primary w-100"
                disabled={submitting}
              >
                {submitting ? 'Verifying...' : 'Enter Internal Demo Workspace'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
