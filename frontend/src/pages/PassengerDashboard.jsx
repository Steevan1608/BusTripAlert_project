import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import ApiConnectionPanel from '../components/ApiConnectionPanel';
import { useAuth } from '../context/AuthContext';
import { notificationApi } from '../api/client';

export default function PassengerDashboard() {
  const { user } = useAuth();
  const [alerts, setAlerts] = useState([]);
  const [alertError, setAlertError] = useState('');

  useEffect(() => {
    notificationApi.listAlerts()
      .then((response) => setAlerts(response.data?.data?.alerts || []))
      .catch(() => setAlertError('Could not load trip alerts.'));
  }, []);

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

      <div className="bta-card p-3 mb-4">
        <h2 className="h5 fw-bold">Active Trip Alerts</h2>
        {alertError && <div className="text-danger small">{alertError}</div>}
        {alerts.map((alert) => (
          <div className="border-bottom py-2" key={alert.alert_id}>
            <span className="badge text-bg-warning me-2">{alert.alert_type}</span>
            <strong>{alert.route_name || 'Route alert'}</strong>
            {alert.stop_name && <> - {alert.stop_name}</>}
            <div>{alert.message}</div>
          </div>
        ))}
        {alerts.length === 0 && !alertError && (
          <p className="text-muted mb-0">No active trip alerts.</p>
        )}
      </div>

      <ApiConnectionPanel />
    </div>
  );
}
