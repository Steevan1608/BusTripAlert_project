import React, { useEffect, useMemo, useState } from 'react';
import { geographyApi } from '../api/client';
import { extractApiErrorMessage } from '../api/client';

const RESOURCES = [
  ['countries', 'Country'],
  ['states', 'State'],
  ['districts', 'District'],
  ['cities', 'City / Town / Village'],
  ['locations', 'Area / Locality / Colony'],
  ['stops', 'Bus Stop / Pickup Point'],
];

const EMPTY = {
  name: '',
  code: '',
  country: '',
  state: '',
  district: '',
  city: '',
  locality: '',
  kind: 'CITY',
  source_type: '',
  latitude: '',
  longitude: '',
  is_pickup: false,
};

export default function GeographyAdminPage() {
  const [data, setData] = useState({
    countries: [], states: [], districts: [], cities: [], locations: [], stops: [],
  });
  const [resource, setResource] = useState('states');
  const [record, setRecord] = useState(EMPTY);
  const [editing, setEditing] = useState(null);
  const [verifyRecord, setVerifyRecord] = useState(null);
  const [provenanceName, setProvenanceName] = useState('');
  const [provenance, setProvenance] = useState('');
  const [verificationNotes, setVerificationNotes] = useState('');
  const [gpsSourceName, setGpsSourceName] = useState('');
  const [gpsProvenance, setGpsProvenance] = useState('');
  const [approvePickup, setApprovePickup] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await geographyApi.adminList();
      setData(response.data?.data || data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load geography administration data.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const records = data[resource] || [];
  const hasCoordinates = ['cities', 'locations', 'stops'].includes(resource);
  const labels = useMemo(() => Object.fromEntries(RESOURCES), []);
  const statesForCountry = data.states.filter(
    (item) => !record.country || String(item.country || '') === String(record.country),
  );
  const districtsForState = data.districts.filter(
    (item) => !record.state || String(item.state) === String(record.state),
  );
  const citiesForDistrict = data.cities.filter(
    (item) => !record.district || String(item.district) === String(record.district),
  );
  const locationsForCity = data.locations.filter(
    (item) => !record.city || String(item.city) === String(record.city),
  );

  const beginEdit = (item) => {
    setEditing(item.id);
    setRecord({
      name: item.name || '',
      code: item.code || '',
      country: item.country || '',
      state: item.state || '',
      district: item.district || '',
      city: item.city || '',
      locality: item.locality || '',
      kind: item.kind || (resource === 'locations' ? 'LOCALITY' : 'CITY'),
      source_type: item.source_type || '',
      latitude: item.latitude || '',
      longitude: item.longitude || '',
      is_pickup: Boolean(item.is_pickup),
    });
    setError('');
    setMessage('');
  };

  const submitRecord = async (event) => {
    event.preventDefault();
    setError('');
    setMessage('');
    const payload = { ...record };
    for (const key of ['country', 'state', 'district', 'city', 'locality']) {
      if (payload[key]) payload[key] = Number(payload[key]);
      else delete payload[key];
    }
    if (hasCoordinates) {
      payload.latitude = payload.latitude === '' ? null : Number(payload.latitude);
      payload.longitude = payload.longitude === '' ? null : Number(payload.longitude);
    }
    try {
      const response = editing
        ? await geographyApi.adminUpdate(resource, editing, payload)
        : await geographyApi.adminCreate(resource, payload);
      setMessage(response.data?.message || 'Geography record saved.');
      setEditing(null);
      setRecord(EMPTY);
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not save this geography record.'));
    }
  };

  const verify = async (event) => {
    event.preventDefault();
    if (!verifyRecord) return;
    setError('');
    setMessage('');
    try {
      const payload = {
        provenance_name: provenanceName,
        provenance,
        verification_notes: verificationNotes,
      };
      if (hasCoordinates) {
        payload.gps_source_name = gpsSourceName;
        payload.gps_provenance = gpsProvenance;
      }
      if (resource === 'stops') {
        payload.is_pickup = Boolean(verifyRecord.is_pickup);
        payload.approve_pickup = approvePickup;
      }
      const response = await geographyApi.adminVerify(resource, verifyRecord.id, payload);
      setMessage(response.data?.message || 'Verification recorded.');
      setVerifyRecord(null);
      setProvenanceName('');
      setProvenance('');
      setVerificationNotes('');
      setGpsSourceName('');
      setGpsProvenance('');
      setApprovePickup(false);
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not verify this record.'));
    }
  };

  const rejectRecord = async (item) => {
    const reason = window.prompt('Enter the administrative rejection reason');
    if (!reason?.trim()) return;
    setError('');
    setMessage('');
    try {
      const response = await geographyApi.adminReject(resource, item.id, {
        rejection_reason: reason.trim(),
      });
      setMessage(response.data?.message || 'Geography record rejected.');
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not reject this geography record.'));
    }
  };

  const relationField = (field, title, list, labelFn, required = true) => (
    <div className="col-md-6" key={field}>
      <label className="form-label">{title}</label>
      <select
        className="form-select"
        required={required}
        value={record[field]}
        onChange={(event) => {
          const value = event.target.value;
          const next = { ...record, [field]: value };
          const descendants = {
            country: ['state', 'district', 'city', 'locality'],
            state: ['district', 'city', 'locality'],
            district: ['city', 'locality'],
            city: ['locality'],
          }[field] || [];
          descendants.forEach((key) => { next[key] = ''; });
          setRecord(next);
        }}
      >
        <option value="">Select {title.toLowerCase()}</option>
        {list.map((item) => (
          <option value={item.id} key={item.id}>{labelFn(item)}</option>
        ))}
      </select>
    </div>
  );

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Administrator</span>
        <h1 className="h3 fw-bold mb-1">Geography Master Management</h1>
        <p className="mb-0 text-white-50">Curate records with explicit source and GPS evidence.</p>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      <div className="bta-card p-4 mb-4">
        <div className="row g-3">
          <div className="col-md-5">
            <label className="form-label fw-semibold">Geography type</label>
            <select className="form-select" value={resource} onChange={(event) => {
              setResource(event.target.value);
              setEditing(null);
              setVerifyRecord(null);
              setRecord(EMPTY);
            }}>
              {RESOURCES.map(([key, title]) => <option value={key} key={key}>{title}</option>)}
            </select>
          </div>
          <div className="col-md-7 d-flex align-items-end">
            <button type="button" className="btn btn-outline-primary" onClick={() => {
              setEditing(null);
              setRecord(EMPTY);
            }}>
              Add {labels[resource]}
            </button>
          </div>
        </div>
      </div>

      <div className="row g-4">
        <div className="col-lg-7">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">{labels[resource]} records ({records.length})</h2>
            {loading && <p className="text-muted">Loading database records...</p>}
            <div className="table-responsive">
              <table className="table table-sm align-middle">
                <thead><tr><th>Name</th><th>Parent</th><th>Verification</th><th>Actions</th></tr></thead>
                <tbody>
                  {records.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <strong>{item.name}</strong>
                        {item.latitude && item.longitude && (
                          <a
                            className="small d-block"
                            href={`https://www.openstreetmap.org/?mlat=${item.latitude}&mlon=${item.longitude}#map=16/${item.latitude}/${item.longitude}`}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Preview coordinates
                          </a>
                        )}
                      </td>
                      <td>{item.city_name || item.district_name || item.state_name || item.code || '—'}</td>
                      <td>
                        {item.verification_status || (item.is_verified ? 'VERIFIED' : 'UNVERIFIED')}
                        {item.verified_by ? ` by #${item.verified_by}` : ''}
                        {item.source_type && <span className="small text-muted d-block">Source type: {item.source_type}</span>}
                      </td>
                      <td className="text-nowrap">
                        <button className="btn btn-sm btn-outline-primary me-1" type="button" onClick={() => beginEdit(item)}>Edit</button>
                        <button className="btn btn-sm btn-outline-success" type="button" onClick={() => {
                          setVerifyRecord(item);
                          setProvenanceName(item.provenance_name || '');
                          setProvenance(item.provenance || '');
                          setVerificationNotes(item.verification_notes || '');
                          setGpsSourceName(item.gps_source_name || '');
                          setGpsProvenance(item.gps_provenance || '');
                          setApprovePickup(Boolean(item.is_approved_pickup));
                        }}>Verify</button>
                        <button className="btn btn-sm btn-outline-danger ms-1" type="button" onClick={() => rejectRecord(item)}>
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!records.length && !loading && <p className="text-muted mb-0">No records found.</p>}
            </div>
          </div>
        </div>

        <div className="col-lg-5">
          {(editing !== null || !verifyRecord) && (
            <div className="bta-card p-4 mb-4">
              <h2 className="h5 fw-bold">{editing ? 'Edit' : 'Create'} {labels[resource]}</h2>
              <form className="row g-3" onSubmit={submitRecord}>
                {resource === 'states' && relationField('country', 'Country', data.countries, (item) => item.name, false)}
                {resource === 'districts' && relationField('state', 'State', statesForCountry, (item) => item.name)}
                {resource === 'cities' && relationField('district', 'District', districtsForState, (item) => `${item.name}, ${item.state_name}`)}
                {resource === 'locations' && relationField('city', 'City', citiesForDistrict, (item) => item.name)}
                {resource === 'stops' && (
                  <>
                    {relationField('city', 'City', citiesForDistrict, (item) => item.name)}
                    {relationField('locality', 'Locality (optional)', locationsForCity, (item) => `${item.name}, ${item.city_name}`, false)}
                  </>
                )}
                {resource === 'states' && (
                  <div className="col-md-4">
                    <label className="form-label">ISO Code</label>
                    <input className="form-control" value={record.code} onChange={(e) => setRecord({ ...record, code: e.target.value })} required />
                  </div>
                )}
                <div className="col-md-8">
                  <label className="form-label">Name</label>
                  <input className="form-control" value={record.name} onChange={(e) => setRecord({ ...record, name: e.target.value })} required />
                </div>
                {['cities', 'locations'].includes(resource) && (
                  <div className="col-md-4">
                    <label className="form-label">Kind</label>
                    <select className="form-select" value={record.kind} onChange={(e) => setRecord({ ...record, kind: e.target.value })}>
                      {(resource === 'cities'
                        ? [['CITY', 'City'], ['TOWN', 'Town'], ['VILLAGE', 'Village']]
                        : [['LOCALITY', 'Locality'], ['AREA', 'Area'], ['COLONY', 'Colony'], ['NEIGHBORHOOD', 'Neighborhood']]
                      ).map(([value, name]) => <option value={value} key={value}>{name}</option>)}
                    </select>
                  </div>
                )}
                {resource === 'stops' && (
                  <>
                    <div className="col-md-6"><label className="form-label">Stop code</label><input className="form-control" value={record.code} onChange={(e) => setRecord({ ...record, code: e.target.value })} /></div>
                    <div className="col-md-6 form-check mt-5"><input className="form-check-input" type="checkbox" checked={record.is_pickup} onChange={(e) => setRecord({ ...record, is_pickup: e.target.checked })} /><label className="form-check-label">Pickup point candidate</label></div>
                    <div className="col-md-6"><label className="form-label">Source type</label><input className="form-control" value={record.source_type} onChange={(e) => setRecord({ ...record, source_type: e.target.value })} placeholder="Agency, CSV, or other source label" /></div>
                  </>
                )}
                {hasCoordinates && (
                  <>
                    <div className="col-md-6"><label className="form-label">Latitude</label><input className="form-control" type="number" step="0.000001" min="-90" max="90" value={record.latitude} onChange={(e) => setRecord({ ...record, latitude: e.target.value })} /></div>
                    <div className="col-md-6"><label className="form-label">Longitude</label><input className="form-control" type="number" step="0.000001" min="-180" max="180" value={record.longitude} onChange={(e) => setRecord({ ...record, longitude: e.target.value })} /></div>
                  </>
                )}
                <div className="col-12"><label className="form-label">Data provenance</label><input className="form-control" value={record.provenance || ''} onChange={(e) => setRecord({ ...record, provenance: e.target.value })} placeholder="Source URL or evidence reference" /></div>
                <div className="col-12 d-flex gap-2">
                  <button className="btn btn-bta-primary" type="submit">{editing ? 'Save changes' : 'Create record'}</button>
                  {editing && <button className="btn btn-outline-secondary" type="button" onClick={() => { setEditing(null); setRecord(EMPTY); }}>Cancel</button>}
                </div>
              </form>
            </div>
          )}

          {verifyRecord && (
            <div className="bta-card p-4">
              <h2 className="h5 fw-bold">Verify {verifyRecord.name}</h2>
              <form onSubmit={verify}>
                <label className="form-label">Authoritative source name</label>
                <input className="form-control mb-3" required maxLength="150" value={provenanceName} onChange={(e) => setProvenanceName(e.target.value)} placeholder="Official registry or verified dataset" />
                <label className="form-label">Authoritative source URL/reference</label>
                <input className="form-control mb-3" type="url" required value={provenance} onChange={(e) => setProvenance(e.target.value)} placeholder="https://..." />
                <label className="form-label">Verification notes/evidence</label>
                <textarea className="form-control mb-3" required maxLength="4000" rows="3" value={verificationNotes} onChange={(e) => setVerificationNotes(e.target.value)} />
                {hasCoordinates && (
                  <>
                    <label className="form-label">GPS source name</label>
                    <input className="form-control mb-3" required={Boolean(verifyRecord.latitude || verifyRecord.longitude)} maxLength="150" value={gpsSourceName} onChange={(e) => setGpsSourceName(e.target.value)} />
                    <label className="form-label">GPS source URL/reference</label>
                    <input className="form-control mb-3" type="url" required={Boolean(verifyRecord.latitude || verifyRecord.longitude)} value={gpsProvenance} onChange={(e) => setGpsProvenance(e.target.value)} placeholder="https://..." />
                  </>
                )}
                {resource === 'stops' && (
                  <div className="form-check mb-3">
                    <input className="form-check-input" type="checkbox" checked={approvePickup} onChange={(e) => setApprovePickup(e.target.checked)} />
                    <label className="form-check-label">Approve as customer pickup point</label>
                  </div>
                )}
                <div className="d-flex gap-2">
                  <button className="btn btn-outline-success" type="submit">Record verification</button>
                  <button className="btn btn-outline-secondary" type="button" onClick={() => setVerifyRecord(null)}>Cancel</button>
                </div>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
