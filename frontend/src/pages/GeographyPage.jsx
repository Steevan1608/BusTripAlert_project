import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { bookingApi, extractApiErrorMessage, geographyApi } from '../api/client';
import LocationSearch from '../components/LocationSearch';
import { useAuth } from '../context/AuthContext';

function LocationMapPreview({ location }) {
  const latitude = Number(location.latitude);
  const longitude = Number(location.longitude);
  if (!location.is_verified || !location.gps_provenance || !Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    return <p className="small text-warning mb-0">No independently verified GPS location is available.</p>;
  }
  const delta = 0.015;
  const bbox = [
    longitude - delta,
    latitude - delta,
    longitude + delta,
    latitude + delta,
  ].join('%2C');
  const mapUrl = `https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik&marker=${latitude}%2C${longitude}`;
  return (
    <div>
      <iframe
        title={`Map preview for ${location.name}`}
        src={mapUrl}
        className="w-100 border rounded mt-2"
        height="240"
        loading="lazy"
      />
      <a href={`https://www.openstreetmap.org/?mlat=${latitude}&mlon=${longitude}#map=16/${latitude}/${longitude}`} target="_blank" rel="noreferrer">
        Open map source
      </a>
      <div className="small text-muted">
        GPS source: {location.gps_source_name} · {location.gps_provenance}
      </div>
    </div>
  );
}

export default function GeographyPage() {
  const { isAuthenticated } = useAuth();
  const [source, setSource] = useState(null);
  const [destination, setDestination] = useState(null);
  const [states, setStates] = useState([]);
  const [cities, setCities] = useState([]);
  const [stops, setStops] = useState([]);
  const [demoData, setDemoData] = useState(null);
  const [error, setError] = useState('');
  const [pickupStopId, setPickupStopId] = useState('');
  const [destinationStopId, setDestinationStopId] = useState('');
  const [journeyRequests, setJourneyRequests] = useState([]);
  const [journeyLoading, setJourneyLoading] = useState(false);
  const [journeyError, setJourneyError] = useState('');
  const [journeyMessage, setJourneyMessage] = useState('');

  useEffect(() => {
    Promise.all([
      geographyApi.states(),
      geographyApi.cities(),
      geographyApi.pickupPoints(),
      geographyApi.demo(),
    ])
      .then(([statesResponse, citiesResponse, stopsResponse, demoResponse]) => {
        setStates(statesResponse.data?.data?.states || []);
        setCities(citiesResponse.data?.data?.cities || []);
        setStops(stopsResponse.data?.data?.pickup_points || []);
        setDemoData(demoResponse.data?.data || null);
        const csvStops = demoResponse.data?.data?.csv_stops || [];
        setPickupStopId((current) => current || String(
          csvStops.find((stop) => stop.name === 'Pandit Nehru Bus Station')?.id || '',
        ));
        setDestinationStopId((current) => current || String(
          csvStops.find((stop) => stop.name === 'MGBS Hyderabad')?.id || '',
        ));
      })
      .catch((err) => setError(extractApiErrorMessage(err, 'Could not load the geography database.')));
  }, []);

  useEffect(() => {
    if (!isAuthenticated) {
      setJourneyRequests([]);
      return;
    }
    bookingApi.listJourneyRequests()
      .then((response) => {
        setJourneyRequests(response.data?.data?.journey_requests || []);
      })
      .catch((err) => {
        setJourneyError(extractApiErrorMessage(err, 'Could not load saved journey requests.'));
      });
  }, [isAuthenticated]);

  const saveJourneyRequest = async (event) => {
    event.preventDefault();
    setJourneyError('');
    setJourneyMessage('');
    if (!pickupStopId || !destinationStopId) {
      setJourneyError('Select both a pickup and destination stop.');
      return;
    }
    setJourneyLoading(true);
    try {
      const response = await bookingApi.createJourneyRequest({
        pickup_stop: Number(pickupStopId),
        destination_stop: Number(destinationStopId),
      });
      setJourneyMessage(response.data?.message || 'Journey selection saved.');
      const listResponse = await bookingApi.listJourneyRequests();
      setJourneyRequests(listResponse.data?.data?.journey_requests || []);
    } catch (err) {
      setJourneyError(extractApiErrorMessage(err, 'Could not save this journey selection.'));
    } finally {
      setJourneyLoading(false);
    }
  };

  const csvStops = demoData?.csv_stops || [];
  const selectedPickup = csvStops.find((stop) => String(stop.id) === pickupStopId);
  const selectedDestination = csvStops.find((stop) => String(stop.id) === destinationStopId);
  const candidateDetails = (stop) => stop && (
    <div className="small text-muted mt-1">
      {stop.code} · {stop.locality_name || 'No locality'} · {stop.source_type} · {stop.verification_status}
      {' · GPS: '}
      {stop.latitude != null && stop.longitude != null
        ? `${stop.latitude}, ${stop.longitude}`
        : 'unavailable'}
    </div>
  );

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Shared Geography</span>
        <h1 className="h3 fw-bold mb-1">Location, Pickup & Map Preview</h1>
        <p className="mb-0 text-white-50">Database-backed locations shared by every dashboard.</p>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}

      <section className="bta-card p-4 mb-4" aria-labelledby="csv-journey-heading">
        <div className="mb-3">
          <span className="badge text-bg-warning mb-2">CSV DATA · UNVERIFIED</span>
          <h2 className="h5 fw-bold mb-1" id="csv-journey-heading">Select Pickup and Destination</h2>
          <p className="small text-muted mb-0">
            These imported CSV stops are candidates only. Saving creates a journey request in SQLite,
            not a booking; unverified stops cannot be used for passenger travel.
          </p>
        </div>
        <form className="row g-3" onSubmit={saveJourneyRequest}>
          <div className="col-md-5">
            <label className="form-label" htmlFor="csv-pickup-stop">Pickup stop</label>
            <select
              id="csv-pickup-stop"
              className="form-select"
              value={pickupStopId}
              onChange={(event) => setPickupStopId(event.target.value)}
              required
            >
              <option value="">Select a pickup stop</option>
              {csvStops.map((stop) => (
                <option value={stop.id} key={`pickup-${stop.id}`}>
                  {stop.name} ({stop.code}) — {stop.city_name}, {stop.state_name}
                </option>
              ))}
            </select>
            {candidateDetails(selectedPickup)}
          </div>
          <div className="col-md-5">
            <label className="form-label" htmlFor="csv-destination-stop">Destination stop</label>
            <select
              id="csv-destination-stop"
              className="form-select"
              value={destinationStopId}
              onChange={(event) => setDestinationStopId(event.target.value)}
              required
            >
              <option value="">Select a destination stop</option>
              {csvStops.map((stop) => (
                <option value={stop.id} key={`destination-${stop.id}`}>
                  {stop.name} ({stop.code}) — {stop.city_name}, {stop.state_name}
                </option>
              ))}
            </select>
            {candidateDetails(selectedDestination)}
          </div>
          <div className="col-md-2 d-flex align-items-end">
            <button
              className="btn btn-bta-primary w-100"
              type="submit"
              disabled={journeyLoading || !isAuthenticated || !demoData?.csv_stops?.length}
            >
              {journeyLoading ? 'Saving…' : 'Save selection'}
            </button>
          </div>
        </form>
        {!isAuthenticated && (
          <div className="small text-muted mt-2">
            <Link to="/login">Sign in</Link> to save this selection to your account.
          </div>
        )}
        {(!demoData?.csv_stops || demoData.csv_stops.length === 0) && (
          <div className="small text-warning mt-2">
            No CSV stops loaded. In the backend folder, run <code>python manage.py import_geography_csv_demo</code>.
          </div>
        )}
        {journeyError && <div className="alert alert-danger mt-3 mb-0">{journeyError}</div>}
        {journeyMessage && <div className="alert alert-success mt-3 mb-0">{journeyMessage}</div>}
        {journeyRequests.length > 0 && (
          <div className="mt-4">
            <h3 className="h6 fw-bold">Your saved journey requests</h3>
            {journeyRequests.map((item) => (
              <div className="border rounded p-2 mb-2" key={item.id}>
                <strong>{item.pickup_name}</strong> ({item.pickup_city}) to{' '}
                <strong>{item.destination_name}</strong> ({item.destination_city})
                {item.is_demo && <span className="badge text-bg-warning ms-2">Unverified demo · not a booking</span>}
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="row g-4 mb-4">
        <div className="col-md-6">
          <LocationSearch label="Source location" onChange={setSource} onQueryChange={() => setSource(null)} />
        </div>
        <div className="col-md-6">
          <LocationSearch
            label="Destination location"
            onChange={setDestination}
            onQueryChange={() => setDestination(null)}
            onlyPickupPoints
          />
        </div>
      </div>

      {(source || destination) && (
        <div className="bta-card p-4 mb-4">
          <h2 className="h5 fw-bold">Selected locations</h2>
          <div className="row g-3">
            <div className="col-md-6">
              <strong>Source:</strong> {source?.name || 'Not selected'}
              {source?.latitude != null && <div>GPS: {source.latitude}, {source.longitude}</div>}
              {source && <LocationMapPreview location={source} />}
            </div>
            <div className="col-md-6">
              <strong>Destination:</strong> {destination?.name || 'Not selected'}
              {destination?.latitude != null && <div>GPS: {destination.latitude}, {destination.longitude}</div>}
              {destination && <LocationMapPreview location={destination} />}
            </div>
          </div>


        </div>
      )}

      <div className="row g-4">
        <div className="col-md-4">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">States ({states.length})</h2>
            {states.map((item) => <div className="border-bottom py-1" key={item.id}>{item.name} ({item.code})</div>)}
          </div>
        </div>
        <div className="col-md-4">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">Cities ({cities.length})</h2>
            {cities.slice(0, 30).map((item) => <div className="border-bottom py-1" key={item.id}>{item.name}</div>)}
          </div>
        </div>
        <div className="col-md-4">
          <div className="bta-card p-4">
            <h2 className="h5 fw-bold">Approved Pickup Points ({stops.length})</h2>
            {stops.slice(0, 30).map((item) => <div className="border-bottom py-1" key={item.id}>{item.name}</div>)}
          </div>
        </div>
      </div>

    </div>
  );
}
