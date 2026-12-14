import React, { useEffect, useState } from 'react';
import { fleetApi, routeApi } from '../api/client';
import { extractApiErrorMessage } from '../api/client';
import LocationSearch from '../components/LocationSearch';
import { useAuth } from '../context/AuthContext';

export default function FleetRoutesPage() {
  const { user } = useAuth();
  const [buses, setBuses] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [loading, setLoading] = useState(true);

  const [bus, setBus] = useState({
    registration_number: '',
    name: '',
    bus_type: 'NON_AC',
    total_seats: 40,
  });
  const [route, setRoute] = useState({
    name: '',
    distance_km: '',
    estimated_duration_minutes: '',
  });
  const [schedule, setSchedule] = useState({
    route: '',
    bus: '',
    departure_at: '',
    arrival_at: '',
    fare: '',
  });
  const [originLocation, setOriginLocation] = useState(null);
  const [destinationLocation, setDestinationLocation] = useState(null);
  const [routeEndpointVersion, setRouteEndpointVersion] = useState(0);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const [busResponse, routeResponse, scheduleResponse] = await Promise.all([
        fleetApi.list(),
        routeApi.list(),
        routeApi.listSchedules(),
      ]);
      setBuses(busResponse.data?.data?.buses || []);
      setRoutes(routeResponse.data?.data?.routes || []);
      setSchedules(scheduleResponse.data?.data?.schedules || []);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load fleet and route data.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const createBus = async (event) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await fleetApi.create({ ...bus, total_seats: Number(bus.total_seats), seat_layout: {}, amenities: [] });
      setMessage('Bus created successfully.');
      setBus({ registration_number: '', name: '', bus_type: 'NON_AC', total_seats: 40 });
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not create bus.'));
    }
  };

  const createRoute = async (event) => {
    event.preventDefault();
    setError('');
    setMessage('');
    if (!originLocation || !destinationLocation) {
      setError('Choose both route endpoints from the verified geography database.');
      return;
    }
    try {
      await routeApi.create({
        ...route,
        origin: originLocation.name,
        destination: destinationLocation.name,
        distance_km: route.distance_km === '' ? null : Number(route.distance_km),
        estimated_duration_minutes: route.estimated_duration_minutes === ''
          ? null
          : Number(route.estimated_duration_minutes),
      });
      setMessage('Route created successfully.');
      setRoute({ name: '', distance_km: '', estimated_duration_minutes: '' });
      setOriginLocation(null);
      setDestinationLocation(null);
      setRouteEndpointVersion((version) => version + 1);
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not create route.'));
    }
  };

  const createSchedule = async (event) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await routeApi.createSchedule({
        route: Number(schedule.route),
        bus: Number(schedule.bus),
        departure_at: schedule.departure_at,
        arrival_at: schedule.arrival_at,
        fare: schedule.fare,
      });
      setMessage('Trip schedule created successfully.');
      setSchedule({ route: '', bus: '', departure_at: '', arrival_at: '', fare: '' });
      await load();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not create trip schedule.'));
    }
  };

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Stage 3 & 4 Operations</span>
        <h1 className="h3 fw-bold mb-1">Fleet, Routes & Trip Schedules</h1>
        <p className="mb-0 text-white-50">{user?.email}</p>
      </div>
      {loading && <div className="alert alert-info">Loading operator operations...</div>}
      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      {user?.role === 'OPERATOR' && (
        <div className="row g-4 mb-4">
          <div className="col-lg-6">
            <div className="bta-card p-4">
              <h2 className="h5 fw-bold">Add Bus</h2>
              <form onSubmit={createBus} className="row g-3">
                <div className="col-md-6"><input className="form-control" placeholder="Registration number" value={bus.registration_number} onChange={(e) => setBus({ ...bus, registration_number: e.target.value })} required /></div>
                <div className="col-md-6"><input className="form-control" placeholder="Bus name" value={bus.name} onChange={(e) => setBus({ ...bus, name: e.target.value })} required /></div>
                <div className="col-md-6"><select className="form-select" value={bus.bus_type} onChange={(e) => setBus({ ...bus, bus_type: e.target.value })}><option value="NON_AC">Non AC</option><option value="AC">AC</option><option value="SLEEPER">Sleeper</option><option value="SEMI_SLEEPER">Semi-Sleeper</option><option value="MINI">Mini Bus</option></select></div>
                <div className="col-md-6"><input className="form-control" type="number" min="1" value={bus.total_seats} onChange={(e) => setBus({ ...bus, total_seats: e.target.value })} required /></div>
                <div className="col-12"><button className="btn btn-bta-primary" type="submit">Create Bus</button></div>
              </form>
            </div>
          </div>
          <div className="col-lg-6">
            <div className="bta-card p-4">
              <h2 className="h5 fw-bold">Add Route</h2>
              <form onSubmit={createRoute} className="row g-3">
                <div className="col-md-12"><input className="form-control" placeholder="Route name" value={route.name} onChange={(e) => setRoute({ ...route, name: e.target.value })} required /></div>
                <div className="col-md-6">
                  <LocationSearch
                    key={`origin-${routeEndpointVersion}`}
                    label="Origin (verified geography)"
                    onChange={setOriginLocation}
                    onQueryChange={() => setOriginLocation(null)}
                  />
                </div>
                <div className="col-md-6">
                  <LocationSearch
                    key={`destination-${routeEndpointVersion}`}
                    label="Destination (verified geography)"
                    onChange={setDestinationLocation}
                    onQueryChange={() => setDestinationLocation(null)}
                  />
                </div>
                <div className="col-md-6"><label className="form-label">Distance km (optional if unknown)</label><input className="form-control" type="number" min="0" step="0.1" value={route.distance_km} onChange={(e) => setRoute({ ...route, distance_km: e.target.value })} /></div>
                <div className="col-md-6"><label className="form-label">Estimated duration minutes (optional if unknown)</label><input className="form-control" type="number" min="1" value={route.estimated_duration_minutes} onChange={(e) => setRoute({ ...route, estimated_duration_minutes: e.target.value })} /></div>
                <div className="col-12"><button className="btn btn-bta-primary" type="submit">Create Route</button></div>
              </form>
            </div>
          </div>
        </div>
      )}

      {user?.role === 'OPERATOR' && (
        <div className="bta-card p-4 mb-4">
          <h2 className="h5 fw-bold">Create Trip Schedule</h2>
          <form onSubmit={createSchedule} className="row g-3">
            <div className="col-md-3">
              <select className="form-select" value={schedule.route} onChange={(e) => setSchedule({ ...schedule, route: e.target.value })} required>
                <option value="">Select route</option>
                {routes.filter((item) => item.approval_status === 'APPROVED' && item.eligibility?.eligible).map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
              </select>
            </div>
            <div className="col-md-3">
              <select className="form-select" value={schedule.bus} onChange={(e) => setSchedule({ ...schedule, bus: e.target.value })} required>
                <option value="">Select bus</option>
                {buses.map((item) => <option value={item.id} key={item.id}>{item.registration_number}</option>)}
              </select>
            </div>
            <div className="col-md-2"><input className="form-control" type="datetime-local" value={schedule.departure_at} onChange={(e) => setSchedule({ ...schedule, departure_at: e.target.value })} required /></div>
            <div className="col-md-2"><input className="form-control" type="datetime-local" value={schedule.arrival_at} onChange={(e) => setSchedule({ ...schedule, arrival_at: e.target.value })} required /></div>
            <div className="col-md-1"><input className="form-control" type="number" min="0" step="0.01" placeholder="Fare" value={schedule.fare} onChange={(e) => setSchedule({ ...schedule, fare: e.target.value })} required /></div>
            <div className="col-md-1"><button className="btn btn-bta-primary w-100" type="submit">Create</button></div>
          </form>
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-6">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">Buses ({buses.length})</h2>
            {buses.map((item) => <div className="border-bottom py-2" key={item.id}><strong>{item.registration_number}</strong> - {item.name} ({item.total_seats} seats) <span className="badge text-bg-secondary">{item.status}</span></div>)}
            {buses.length === 0 && <p className="text-muted mb-0">No buses registered.</p>}
          </div>
        </div>
        <div className="col-lg-6">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">Routes ({routes.length})</h2>
            {routes.map((item) => <div className="border-bottom py-2" key={item.id}><strong>{item.name}</strong>: {item.origin} - {item.destination} ({item.distance_km} km)</div>)}
            {routes.length === 0 && <p className="text-muted mb-0">No routes registered.</p>}
          </div>
        </div>
        <div className="col-12">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">Trip Schedules ({schedules.length})</h2>
            {schedules.map((item) => <div className="border-bottom py-2" key={item.id}><strong>{item.route_name}</strong> on {item.bus_name}: {new Date(item.departure_at).toLocaleString()} - {new Date(item.arrival_at).toLocaleString()} <span className="badge text-bg-secondary">{item.status}</span></div>)}
            {schedules.length === 0 && <p className="text-muted mb-0">No trip schedules registered.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}
