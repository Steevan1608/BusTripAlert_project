import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { extractApiErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function RegisterPage({ defaultMode = 'PASSENGER' }) {
  const { registerPassenger, registerOperator } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState(defaultMode);
  const [form, setForm] = useState({
    name: '',
    email: '',
    phone_number: '',
    password: '',
    confirm_password: '',
    company_name: '',
    license_number: '',
    contact_phone: '',
    headquarters_address: '',
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setMode(defaultMode);
  }, [defaultMode]);

  const handleChange = (field) => (e) => {
    setForm((prev) => ({ ...prev, [field]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setSubmitting(true);

    try {
      if (mode === 'OPERATOR') {
        await registerOperator({
          name: form.name,
          email: form.email,
          phone_number: form.phone_number,
          password: form.password,
          confirm_password: form.confirm_password,
          company_name: form.company_name,
          license_number: form.license_number,
          contact_phone: form.contact_phone || form.phone_number,
          headquarters_address: form.headquarters_address,
        });
        setSuccess(
          'Operator registration submitted with PENDING approval status. You may sign in to view your status.'
        );
      } else {
        await registerPassenger({
          name: form.name,
          email: form.email,
          phone_number: form.phone_number,
          password: form.password,
          confirm_password: form.confirm_password,
        });
        setSuccess('Passenger registration successful! Redirecting to sign in...');
        setTimeout(() => navigate('/login'), 1200);
      }
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Registration failed.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container py-5">
      <div className="row justify-content-center">
        <div className="col-lg-7">
          <div className="bta-card p-4 p-md-5">
            <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
              <div>
                <h1 className="h4 fw-bold mb-1">
                  {mode === 'OPERATOR' ? 'Bus Operator Registration' : 'Passenger Registration'}
                </h1>
                <p className="small text-muted mb-0">
                  {mode === 'OPERATOR'
                    ? 'Creates an OPERATOR account and OperatorProfile awaiting admin approval.'
                    : 'Creates a standard PASSENGER account.'}
                </p>
              </div>
              <div className="btn-group btn-group-sm" role="group">
                <button
                  type="button"
                  className={`btn ${mode === 'PASSENGER' ? 'btn-bta-primary' : 'btn-outline-secondary'}`}
                  onClick={() => setMode('PASSENGER')}
                >
                  Passenger
                </button>
                <button
                  type="button"
                  className={`btn ${mode === 'OPERATOR' ? 'btn-bta-primary' : 'btn-outline-secondary'}`}
                  onClick={() => setMode('OPERATOR')}
                >
                  Operator
                </button>
              </div>
            </div>

            {error && <div className="alert alert-danger small">{error}</div>}
            {success && <div className="alert alert-success small">{success}</div>}

            <form onSubmit={handleSubmit}>
              <div className="row g-3 mb-3">
                <div className="col-md-6">
                  <label className="form-label fw-semibold">Full Name</label>
                  <input
                    type="text"
                    className="form-control"
                    value={form.name}
                    onChange={handleChange('name')}
                    required
                  />
                </div>
                <div className="col-md-6">
                  <label className="form-label fw-semibold">Email Address</label>
                  <input
                    type="email"
                    className="form-control"
                    value={form.email}
                    onChange={handleChange('email')}
                    required
                  />
                </div>
              </div>

              <div className="mb-3">
                <label className="form-label fw-semibold">Phone Number</label>
                <input
                  type="text"
                  className="form-control"
                  value={form.phone_number}
                  onChange={handleChange('phone_number')}
                  placeholder="+91 9876543210"
                />
              </div>

              {mode === 'OPERATOR' && (
                <div className="p-3 rounded border bg-light mb-3">
                  <div className="fw-semibold small text-uppercase text-muted mb-2">
                    Operator Company Profile
                  </div>
                  <div className="row g-3 mb-2">
                    <div className="col-md-6">
                      <label className="form-label fw-semibold">Company Name</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.company_name}
                        onChange={handleChange('company_name')}
                        required
                      />
                    </div>
                    <div className="col-md-6">
                      <label className="form-label fw-semibold">Transport License Number</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.license_number}
                        onChange={handleChange('license_number')}
                        required
                      />
                    </div>
                  </div>
                  <div className="row g-3">
                    <div className="col-md-6">
                      <label className="form-label fw-semibold">Company Support Phone</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.contact_phone}
                        onChange={handleChange('contact_phone')}
                        placeholder="+91 9876543211"
                      />
                    </div>
                    <div className="col-md-6">
                      <label className="form-label fw-semibold">Headquarters Address</label>
                      <input
                        type="text"
                        className="form-control"
                        value={form.headquarters_address}
                        onChange={handleChange('headquarters_address')}
                      />
                    </div>
                  </div>
                </div>
              )}

              <div className="row g-3 mb-4">
                <div className="col-md-6">
                  <label className="form-label fw-semibold">Password</label>
                  <input
                    type="password"
                    className="form-control"
                    value={form.password}
                    onChange={handleChange('password')}
                    required
                  />
                </div>
                <div className="col-md-6">
                  <label className="form-label fw-semibold">Confirm Password</label>
                  <input
                    type="password"
                    className="form-control"
                    value={form.confirm_password}
                    onChange={handleChange('confirm_password')}
                    required
                  />
                </div>
              </div>

              <button
                type="submit"
                className="btn btn-bta-accent w-100"
                disabled={submitting}
              >
                {submitting
                  ? 'Creating Account...'
                  : mode === 'OPERATOR'
                    ? 'Submit Operator Application'
                    : 'Create Passenger Account'}
              </button>
            </form>

            <div className="text-center mt-3 small">
              Already registered? <Link to="/login">Sign In</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
