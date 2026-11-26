import React, { useState, useEffect, useCallback } from 'react';
import { getAlerts, generateAlerts, markAllAlertsRead } from '../services/api';

export default function AlertsBell() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState(null);
  const [scanning, setScanning] = useState(false);

  const loadAlerts = useCallback(async () => {
    try {
      const res = await getAlerts();
      setData(res);
    } catch {
      // Ignore transient errors
    }
  }, []);

  useEffect(() => {
    loadAlerts();
  }, [loadAlerts]);

  const handleScan = async () => {
    setScanning(true);
    try {
      await generateAlerts();
      await loadAlerts();
    } finally {
      setScanning(false);
    }
  };

  const handleMarkRead = async () => {
    await markAllAlertsRead();
    await loadAlerts();
  };

  const unread = data?.unread_count || 0;
  const alerts = data?.alerts || [];
  const digest = data?.daily_digest;

  return (
    <div style={{ position: 'relative' }}>
      <button
        onClick={() => setOpen((o) => !o)}
        title="Post-Market Alerts & Daily Digest"
        style={{
          position: 'relative',
          background: 'var(--bg-card-elevated)',
          border: '1px solid var(--border-card)',
          borderRadius: '8px',
          padding: '0.42rem 0.55rem',
          color: 'var(--text-primary)',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
        }}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {unread > 0 && (
          <span
            style={{
              position: 'absolute',
              top: '-5px',
              right: '-5px',
              background: 'var(--color-down)',
              color: '#fff',
              borderRadius: '999px',
              fontSize: '0.65rem',
              fontWeight: 700,
              padding: '0.05rem 0.35rem',
            }}
          >
            {unread}
          </span>
        )}
      </button>

      {open && (
        <div
          style={{
            position: 'absolute',
            right: 0,
            top: 'calc(100% + 8px)',
            width: '360px',
            maxHeight: '460px',
            overflowY: 'auto',
            background: 'var(--bg-card)',
            border: '1px solid var(--border-card-hover)',
            borderRadius: '12px',
            boxShadow: 'var(--shadow-card)',
            padding: '0.9rem',
            zIndex: 100,
          }}
        >
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginBottom: '0.65rem',
            }}
          >
            <strong style={{ fontSize: '0.88rem' }}>Alerts & Daily Digest</strong>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              <button
                onClick={handleScan}
                disabled={scanning}
                className="timeframe-btn"
                style={{ fontSize: '0.7rem', padding: '0.2rem 0.5rem' }}
              >
                {scanning ? 'Scanning...' : 'Scan Now'}
              </button>
              {unread > 0 && (
                <button
                  onClick={handleMarkRead}
                  className="timeframe-btn"
                  style={{ fontSize: '0.7rem', padding: '0.2rem 0.5rem' }}
                >
                  Mark Read
                </button>
              )}
            </div>
          </div>

          {digest && (
            <div
              style={{
                background: 'var(--bg-card-subtle)',
                border: '1px solid var(--border-card)',
                borderRadius: '8px',
                padding: '0.6rem',
                marginBottom: '0.75rem',
                fontSize: '0.75rem',
              }}
            >
              <div style={{ color: 'var(--text-secondary)', marginBottom: '0.35rem', fontWeight: 600 }}>
                NIFTY 50 Digest ({digest.total_up} UP / {digest.total_down} DOWN)
              </div>
              {digest.top_bullish?.length > 0 && (
                <div className="text-up">
                  Top Bullish:{' '}
                  {digest.top_bullish
                    .map((b) => `${b.ticker.replace('.NS', '')} (${(b.confidence * 100).toFixed(0)}%)`)
                    .join(', ')}
                </div>
              )}
              {digest.top_bearish?.length > 0 && (
                <div className="text-down" style={{ marginTop: '0.2rem' }}>
                  Top Bearish:{' '}
                  {digest.top_bearish
                    .map((b) => `${b.ticker.replace('.NS', '')} (${(b.confidence * 100).toFixed(0)}%)`)
                    .join(', ')}
                </div>
              )}
            </div>
          )}

          {alerts.length === 0 ? (
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              No alerts yet. Click "Scan Now" to check for signal flips or sentiment spikes.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {alerts.map((a) => (
                <div
                  key={a.id}
                  style={{
                    padding: '0.55rem',
                    borderRadius: '8px',
                    background: a.is_read ? 'transparent' : 'rgba(56, 189, 248, 0.08)',
                    border: '1px solid var(--border-subtle)',
                    fontSize: '0.78rem',
                  }}
                >
                  <div
                    className={
                      a.severity === 'bullish' ? 'text-up' : a.severity === 'bearish' ? 'text-down' : ''
                    }
                    style={{ fontWeight: 600 }}
                  >
                    {a.title}
                  </div>
                  <div style={{ color: 'var(--text-secondary)', marginTop: '0.15rem' }}>{a.message}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
