import React, { useCallback, useEffect, useState } from 'react';
import { extractApiErrorMessage, operatorApi } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function OperatorDashboard() {
  const { user, refreshProfile } = useAuth();
  const [profile, setProfile] = useState(user?.operator_profile || null);
  const [workspaceStatus, setWorkspaceStatus] = useState({
    checked: false,
    allowed: false,
    message: '',
  });
  const [companyName, setCompanyName] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [address, setAddress] = useState('');
  const [saveMsg, setSaveMsg] = useState('');
  const [saveErr, setSaveErr] = useState('');

  const loadOperatorState = useCallback(async () => {
    try {
      const profRes = await operatorApi.getMyProfile();
      const loaded = profRes.data?.data?.operator_profile || null;
      setProfile(loaded);
      if (loaded) {
        setCompanyName(loaded.company_name || '');
        setContactPhone(loaded.contact_phone || '');
        setAddress(loaded.headquarters_address || '');
      }
    } catch {
      setProfile(null);
    }

    try {
      const wsRes = await operatorApi.checkWorkspace();
      setWorkspaceStatus({
        checked: true,
        allowed: true,
        message: wsRes.data?.message || 'Approved operator workspace active.',
      });
    } catch (err) {
      setWorkspaceStatus({
        checked: true,
        allowed: false,
        message: extractApiErrorMessage(err, 'Pending administrator approval.'),
      });
    }
  }, []);

  useEffect(() => {
    loadOperatorState();
  }, [loadOperatorState]);

  const handleUpdate = async (e) => {
    e.preventDefault();
    setSaveMsg('');
    setSaveErr('');
    try {
      const res = await operatorApi.updateMyProfile({
        company_name: companyName,
        contact_phone: contactPhone,
        headquarters_address: address,
      });
      setProfile(res.data?.data?.operator_profile);
      await refreshProfile();
      setSaveMsg('Operator profile updated.');
    } catch (err) {
      setSaveErr(extractApiErrorMessage(err, 'Could not update operator profile.'));
    }
  };

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4 d-flex flex-wrap justify-content-between align-items-center gap-3">
        <div>
          <span className="badge bg-warning text-dark mb-2">Operator Portal</span>
          <h1 className="h3 fw-bold mb-1">
            {profile?.company_name || user?.name || user?.email}
          </h1>
          <p className="mb-0 text-white-50">
            Owner: {user?.email} | License: {profile?.license_number || 'Not set'}
          </p>
        </div>
        <div>
          {profile && (
            <span
              className={`badge rounded-pill px-3 py-2 ${
                profile.approval_status === 'APPROVED'
                  ? 'bg-success'
                  : profile.approval_status === 'PENDING'
                    ? 'bg-warning text-dark'
                    : 'bg-danger'
              }`}
            >
              {profile.approval_status_display || profile.approval_status}
            </span>
          )}
        </div>
      </div>

      {workspaceStatus.checked && (
        <div
          className={`alert ${
            workspaceStatus.allowed ? 'alert-success' : 'alert-warning'
          } mb-4`}
        >
          <strong>Operational Workspace Gate:</strong> {workspaceStatus.message}
        </div>
      )}

      {profile && (
        <div className="bta-card p-4">
          <h2 className="h5 fw-bold mb-3">Manage Your OperatorProfile</h2>
          {saveMsg && <div className="alert alert-success small">{saveMsg}</div>}
          {saveErr && <div className="alert alert-danger small">{saveErr}</div>}

          <form onSubmit={handleUpdate}>
            <div className="row g-3 mb-3">
              <div className="col-md-4">
                <label className="form-label fw-semibold">Company Name</label>
                <input
                  type="text"
                  className="form-control"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  required
                />
              </div>
              <div className="col-md-4">
                <label className="form-label fw-semibold">Support Phone</label>
                <input
                  type="text"
                  className="form-control"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                />
              </div>
              <div className="col-md-4">
                <label className="form-label fw-semibold">Headquarters Address</label>
                <input
                  type="text"
                  className="form-control"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                />
              </div>
            </div>
            <button type="submit" className="btn btn-bta-primary">
              Save Operator Profile
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
