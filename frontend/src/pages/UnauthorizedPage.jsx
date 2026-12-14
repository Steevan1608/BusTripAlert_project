import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function UnauthorizedPage() {
  const { user, isAuthenticated, getDashboardPathForRole } = useAuth();

  return (
    <div className="container py-5">
      <div className="bta-card p-5 text-center mx-auto" style={{ maxWidth: '540px' }}>
        <span className="badge bg-danger mb-2">403 — Access Denied</span>
        <h1 className="h4 fw-bold mb-2">Unauthorized Route Access</h1>
        <p className="text-muted small mb-4">
          Your current role does not have permission to view this protected workspace.
        </p>
        {isAuthenticated && user ? (
          <Link to={getDashboardPathForRole(user.role)} className="btn btn-bta-primary">
            Return to My Dashboard
          </Link>
        ) : (
          <Link to="/login" className="btn btn-bta-primary">
            Go to Login
          </Link>
        )}
      </div>
    </div>
  );
}
