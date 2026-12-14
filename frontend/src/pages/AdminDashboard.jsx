import React, { useCallback, useEffect, useState } from 'react';
import { authApi, extractApiErrorMessage, operatorApi } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function AdminDashboard() {
  const { user } = useAuth();
  const [users, setUsers] = useState([]);
  const [operators, setOperators] = useState([]);
  const [error, setError] = useState('');
  const [actionMsg, setActionMsg] = useState('');

  const loadData = useCallback(async () => {
    setError('');
    try {
      const [usersRes, opsRes] = await Promise.all([
        authApi.getAdminUsers(),
        operatorApi.listProfiles(),
      ]);
      setUsers(usersRes.data?.data?.users || []);
      setOperators(opsRes.data?.data?.operators || []);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load admin dashboard data.'));
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleApprove = async (id) => {
    setActionMsg('');
    try {
      const res = await operatorApi.approve(id);
      setActionMsg(res.data?.message || 'Operator approved.');
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to approve operator.'));
    }
  };

  const handleReject = async (id) => {
    setActionMsg('');
    try {
      const res = await operatorApi.reject(id, 'Rejected via Admin Dashboard');
      setActionMsg(res.data?.message || 'Operator rejected.');
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to reject operator.'));
    }
  };

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Platform Admin Control</span>
        <h1 className="h3 fw-bold mb-1">Welcome, {user?.name || user?.email}</h1>
        <p className="mb-0 text-white-50">
          Review OperatorProfile registrations, manage approvals, and inspect accounts.
        </p>
      </div>

      {error && <div className="alert alert-danger small">{error}</div>}
      {actionMsg && <div className="alert alert-success small">{actionMsg}</div>}

      <div className="bta-card p-4 mb-4">
        <h2 className="h5 fw-bold mb-3">Operator Verification Queue</h2>
        <div className="table-responsive">
          <table className="table table-sm align-middle mb-0">
            <thead>
              <tr>
                <th>Company</th>
                <th>Owner Email</th>
                <th>License</th>
                <th>Status</th>
                <th className="text-end">Actions</th>
              </tr>
            </thead>
            <tbody>
              {operators.map((op) => (
                <tr key={op.id}>
                  <td className="fw-semibold">{op.company_name}</td>
                  <td>{op.owner_email}</td>
                  <td>{op.license_number}</td>
                  <td>
                    <span
                      className={`badge ${
                        op.approval_status === 'APPROVED'
                          ? 'bg-success'
                          : op.approval_status === 'PENDING'
                            ? 'bg-warning text-dark'
                            : 'bg-danger'
                      }`}
                    >
                      {op.approval_status}
                    </span>
                  </td>
                  <td className="text-end">
                    <div className="btn-group btn-group-sm">
                      <button
                        type="button"
                        className="btn btn-outline-success"
                        onClick={() => handleApprove(op.id)}
                        disabled={op.approval_status === 'APPROVED'}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        className="btn btn-outline-danger"
                        onClick={() => handleReject(op.id)}
                        disabled={op.approval_status === 'REJECTED'}
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {operators.length === 0 && (
                <tr>
                  <td colSpan="5" className="text-center text-muted py-3">
                    No operator profiles registered yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bta-card p-4">
        <h2 className="h5 fw-bold mb-3">Registered Users ({users.length})</h2>
        <div className="table-responsive">
          <table className="table table-sm align-middle mb-0">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {users.map((item) => (
                <tr key={item.id}>
                  <td>{item.name || '—'}</td>
                  <td>{item.email}</td>
                  <td>
                    <span className="badge text-bg-secondary">{item.role}</span>
                  </td>
                  <td>{item.is_active ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
