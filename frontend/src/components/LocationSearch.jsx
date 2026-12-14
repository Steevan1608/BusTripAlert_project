import React, { useEffect, useState } from 'react';
import { geographyApi } from '../api/client';

export default function LocationSearch({
  label = 'Location',
  value = '',
  onChange,
  onQueryChange,
  onlyPickupPoints = false,
}) {
  const [query, setQuery] = useState(value);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setQuery(value);
  }, [value]);

  useEffect(() => {
    let active = true;
    if (query.trim().length < 2) {
      setResults([]);
      setError('');
      setLoading(false);
      return () => { active = false; };
    }

    setLoading(true);
    setError('');
    const timeout = window.setTimeout(async () => {
      try {
        const response = onlyPickupPoints
          ? await geographyApi.pickupPoints()
          : await geographyApi.search(query);
        if (!active) return;
        if (onlyPickupPoints) {
          setResults((response.data?.data?.pickup_points || []).filter(
            (item) => item.name.toLowerCase().includes(query.toLowerCase()),
          ));
        } else {
          const data = response.data?.data || {};
          setResults([
            ...(data.cities || []).map((item) => ({ ...item, type: 'City' })),
            ...(data.locations || []).map((item) => ({ ...item, type: 'Locality' })),
            ...(data.stops || []).map((item) => ({ ...item, type: 'Stop' })),
          ]);
        }
      } catch {
        if (active) {
          setResults([]);
          setError('Could not search the geography database.');
        }
      } finally {
        if (active) setLoading(false);
      }
    }, 250);

    return () => {
      active = false;
      window.clearTimeout(timeout);
    };
  }, [query, onlyPickupPoints]);

  const selectResult = (item) => {
    setQuery(item.name);
    onChange?.(item);
  };

  return (
    <div className="position-relative">
      <label className="form-label fw-semibold">{label}</label>
      <input
        className="form-control"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          onQueryChange?.(event.target.value);
        }}
        placeholder="Search database locations..."
        autoComplete="off"
      />
      {loading && <div className="small text-muted mt-1">Searching geography database...</div>}
      {error && <div className="small text-danger mt-1">{error}</div>}
      {results.length > 0 && (
        <div className="list-group position-absolute w-100 shadow-sm z-3">
          {results.slice(0, 8).map((item) => (
            <button
              type="button"
              className="list-group-item list-group-item-action"
              key={`${item.type || 'stop'}-${item.id}`}
              onClick={() => selectResult(item)}
            >
              <strong>{item.name}</strong>
              {item.city_name && <span className="text-muted"> — {item.city_name}</span>}
              {item.type && <span className="badge text-bg-light float-end">{item.type}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
