import React, { useState } from 'react';
import { authApi, extractApiErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function ProfilePage() {
  const { user, refreshProfile } = useAuth();
  const [name, setName] = useState(user?.name || '');
  const [phone, setPhone] = useState(user?.phone_number || '');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const [passwords, setPasswords] = useState({
    current_password: '',
    new_password: '',
    confirm_password: '',
  });
  const [pwMsg, setPwMsg] = useState('');
  const [pwErr, setPwErr] = useState('');

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      await authApi.updateProfile({ name, phone_number: phone });
      await refreshProfile();
      setMsg('Profile updated successfully.');
    } catch (error) {
      setErr(extractApiErrorMessage(error, 'Failed to update profile.'));
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPwMsg('');
    setPwErr('');
    try {
      await authApi.changePassword(passwords);
      setPasswords({ current_password: '', new_password: '', confirm_password: '' });
      setPwMsg('Password changed successfully.');
    } catch (error) {
      setPwErr(extractApiErrorMessage(error, 'Failed to change password.'));
    }
  };

  return (
    <div className="container py-4">
      <div className="row g-4">
        <div className="col-lg-6">
          <div className="bta-card p-4">
            <h1 className="h5 fw-bold mb-3">Profile Settings</h1>
            {msg && <div className="alert alert-success small">{msg}</div>}
            {err && <div className="alert alert-danger small">{err}</div>}
            <form onSubmit={handleProfileSave}>
              <div className="mb-3">
                <label className="form-label fw-semibold">Email (Read-Only)</label>
                <input type="email" className="form-control" value={user?.email || ''} disabled />
              </div>
              <div className="mb-3">
                <label className="form-label fw-semibold">Full Name</label>
                <input
                  type="text"
                  className="form-control"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>
              <div className="mb-3">
                <label className="form-label fw-semibold">Phone Number</label>
                <input
                  type="text"
                  className="form-control"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-bta-primary">
                Save Profile
              </button>
            </form>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold mb-3">Change Password</h2>
            {pwMsg && <div className="alert alert-success small">{pwMsg}</div>}
            {pwErr && <div className="alert alert-danger small">{pwErr}</div>}
            <form onSubmit={handlePasswordChange}>
              <div className="mb-3">
                <label className="form-label fw-semibold">Current Password</label>
                <input
                  type="password"
                  className="form-control"
                  value={passwords.current_password}
                  onChange={(e) =>
                    setPasswords((p) => ({ ...p, current_password: e.target.value }))
                  }
                  required
                />
              </div>
              <div className="mb-3">
                <label className="form-label fw-semibold">New Password</label>
                <input
                  type="password"
                  className="form-control"
                  value={passwords.new_password}
                  onChange={(e) =>
                    setPasswords((p) => ({ ...p, new_password: e.target.value }))
                  }
                  required
                />
              </div>
              <div className="mb-3">
                <label className="form-label fw-semibold">Confirm New Password</label>
                <input
                  type="password"
                  className="form-control"
                  value={passwords.confirm_password}
                  onChange={(e) =>
                    setPasswords((p) => ({ ...p, confirm_password: e.target.value }))
                  }
                  required
                />
              </div>
              <button type="submit" className="btn btn-bta-accent">
                Update Password
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
