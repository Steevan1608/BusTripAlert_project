import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Navbar() {
  const { user, isAuthenticated, logout, getDashboardPathForRole } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <nav className="navbar navbar-expand-lg navbar-dark bta-navbar sticky-top">
      <div className="container">
        <Link className="navbar-brand d-flex align-items-center gap-2" to="/">
          <span className="bta-brand-badge">
            <i className="bi bi-bus-front-fill" />
          </span>
          <span className="d-flex flex-column lh-sm">
            <span className="fw-bold fs-5">BusTripAlert</span>
            <span className="small text-white-50" style={{ fontSize: '0.72rem' }}>
              Never Miss Your Bus Again!
            </span>
          </span>
        </Link>

        <div className="d-flex align-items-center gap-2 flex-wrap">
          {isAuthenticated && user ? (
            <>
              <Link
                className="btn btn-sm btn-outline-light"
                to={getDashboardPathForRole(user.role)}
              >
                Dashboard
              </Link>
              {(user.role === 'OPERATOR' || user.role === 'ADMIN') && (
                <Link className="btn btn-sm btn-outline-light" to="/fleet-routes">
                  Fleet & Routes
                </Link>
              )}
              <Link className="btn btn-sm btn-outline-light" to="/profile">
                Profile
              </Link>
              <Link className="btn btn-sm btn-outline-light" to="/geography">
                Geography
              </Link>
              <Link className="btn btn-sm btn-outline-light" to="/routes">
                Routes
              </Link>
              {user.role === 'ADMIN' && (
                <Link className="btn btn-sm btn-outline-light" to="/admin/geography">
                  Manage Geography
                </Link>
              )}
              <span className="badge text-bg-light px-2 py-2">
                {user.name || user.email} ({user.role})
              </span>
              <button
                type="button"
                className="btn btn-sm btn-bta-accent"
                onClick={handleLogout}
              >
                Logout
              </button>
            </>
          ) : (
            <>
              <Link className="btn btn-sm btn-outline-light" to="/geography">
                Geography
              </Link>
              <Link className="btn btn-sm btn-outline-light" to="/routes">
                Routes
              </Link>
              <Link className="btn btn-sm btn-outline-light" to="/login">
                Login
              </Link>
              <Link className="btn btn-sm btn-bta-accent" to="/register">
                Register
              </Link>
              <Link className="btn btn-sm btn-outline-warning" to="/demo-login">
                Internal Demo
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
