import React, { useEffect, useState } from 'react';
import { geographyApi } from '../api/client';
import LocationSearch from '../components/LocationSearch';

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
  const [source, setSource] = useState(null);
  const [destination, setDestination] = useState(null);
  const [states, setStates] = useState([]);
  const [cities, setCities] = useState([]);
  const [stops, setStops] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([geographyApi.states(), geographyApi.cities(), geographyApi.pickupPoints()])
      .then(([statesResponse, citiesResponse, stopsResponse]) => {
        setStates(statesResponse.data?.data?.states || []);
        setCities(citiesResponse.data?.data?.cities || []);
        setStops(stopsResponse.data?.data?.pickup_points || []);
      })
      .catch(() => setError('Could not load the geography database.'));
  }, []);

  return (
    <div className="container py-4">
      <div className="bta-hero-banner mb-4">
        <span className="badge bg-warning text-dark mb-2">Shared Geography</span>
        <h1 className="h3 fw-bold mb-1">Location, Pickup & Map Preview</h1>
        <p className="mb-0 text-white-50">Database-backed locations shared by every dashboard.</p>
      </div>
      {error && <div className="alert alert-danger">{error}</div>}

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
