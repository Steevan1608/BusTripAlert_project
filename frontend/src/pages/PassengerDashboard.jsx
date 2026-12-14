import React from 'react';
import { Link } from 'react-router-dom';
import ApiConnectionPanel from '../components/ApiConnectionPanel';
import { useAuth } from '../context/AuthContext';

export default function PassengerDashboard() {
  const { user } = useAuth();

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Passenger Portal</span>
        <h1 className="h3 fw-bold mb-1">Welcome, {user?.name || user?.email}</h1>
        <p className="mb-0 text-white-50">
          Role-protected React passenger dashboard authenticated via JWT.
        </p>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-md-4">
          <div className="bta-card p-3 h-100">
            <div className="small text-muted">Role</div>
            <div className="h5 fw-bold">{user?.role}</div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="bta-card p-3 h-100">
            <div className="small text-muted">Email</div>
            <div className="fw-semibold text-break">{user?.email}</div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="bta-card p-3 h-100">
            <div className="small text-muted">Profile</div>
            <Link to="/profile" className="btn btn-sm btn-bta-primary mt-1">
              Manage Profile
            </Link>
          </div>
        </div>
      </div>

      <ApiConnectionPanel />
    </div>
  );
}
