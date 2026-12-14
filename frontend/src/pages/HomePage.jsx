import React from 'react';
import { Link, Navigate } from 'react-router-dom';
import ApiConnectionPanel from '../components/ApiConnectionPanel';
import { useAuth } from '../context/AuthContext';

export default function HomePage() {
  const { isAuthenticated, user, getDashboardPathForRole } = useAuth();

  if (isAuthenticated && user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark fw-semibold mb-2">
          Smart Bus Boarding Alert System
        </span>
        <h1 className="h2 fw-bold mb-2">BusTripAlert — Never Miss Your Bus Again!</h1>
        <p className="text-white-50 mb-4">
          React + Vite client integrated with Django REST Framework, JWT Authentication, CORS, and MySQL.
        </p>
        <div className="d-flex flex-wrap gap-2">
          <Link to="/login" className="btn btn-bta-accent">
            Sign In
          </Link>
          <Link to="/register" className="btn btn-light">
            Passenger Registration
          </Link>
          <Link to="/register/operator" className="btn btn-outline-light">
            Operator Registration
          </Link>
          <Link to="/demo-login" className="btn btn-outline-warning">
            Protected Internal Demo
          </Link>
        </div>
      </div>

      <ApiConnectionPanel />
    </div>
  );
}
