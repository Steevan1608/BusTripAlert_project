import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { extractApiErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const { login, getDashboardPathForRole } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const loggedInUser = await login(email, password);
      const fromPath = location.state?.from?.pathname;
      navigate(fromPath || getDashboardPathForRole(loggedInUser.role), {
        replace: true,
      });
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Invalid email or password.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container py-5">
      <div className="row justify-content:center justify-content-center">
        <div className="col-md-6 col-lg-5">
          <div className="bta-card p-4">
            <h1 className="h4 fw-bold mb-1">Sign In to BusTripAlert</h1>
            <p className="small text-muted mb-4">
              Authenticate via JWT access and rotating refresh tokens.
            </p>

            {error && <div className="alert alert-danger small">{error}</div>}

            <form onSubmit={handleSubmit}>
              <div className="mb-3">
                <label className="form-label fw-semibold">Email Address</label>
                <input
                  type="email"
                  className="form-control"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="you@example.com"
                />
              </div>

              <div className="mb-4">
                <label className="form-label fw-semibold">Password</label>
                <input
                  type="password"
                  className="form-control"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  placeholder="Enter your password"
                />
              </div>

              <button
                type="submit"
                className="btn btn-bta-primary w-100"
                disabled={submitting}
              >
                {submitting ? 'Signing In...' : 'Sign In'}
              </button>
            </form>

            <hr className="my-4" />
            <div className="d-flex justify-content-between small">
              <Link to="/register">Register as Passenger</Link>
              <Link to="/register/operator">Register as Operator</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
