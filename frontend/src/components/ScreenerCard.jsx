import React, { useState, useMemo } from 'react';
import { useApi } from '../hooks/useApi';
import { getScreener } from '../services/api';

export default function ScreenerCard({ onSelectTicker }) {
  const { data, loading, error } = useApi(getScreener);
  const [selectedSector, setSelectedSector] = useState('ALL');
  const [selectedSignal, setSelectedSignal] = useState('ALL');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('confidence');

  const sectors = data?.sector_heatmap || [];
  const allStocks = data?.stocks || [];

  const filtered = useMemo(() => {
    return allStocks
      .filter((s) => {
        if (selectedSector !== 'ALL' && s.sector !== selectedSector) return false;
        if (selectedSignal !== 'ALL' && s.signal !== selectedSignal) return false;
        if (search.trim()) {
          const q = search.trim().toLowerCase();
          return (
            s.ticker.toLowerCase().includes(q) ||
            (s.name || '').toLowerCase().includes(q)
          );
        }
        return true;
      })
      .sort((a, b) => {
        if (sortBy === 'confidence') return (b.confidence || 0) - (a.confidence || 0);
        if (sortBy === 'return') return (b.daily_change_pct ?? -999) - (a.daily_change_pct ?? -999);
        if (sortBy === 'sentiment') return (b.sentiment ?? -999) - (a.sentiment ?? -999);
        return a.ticker.localeCompare(b.ticker);
      });
  }, [allStocks, selectedSector, selectedSignal, search, sortBy]);

  return (
    <div className="screen-content">
      {/* Sector Heatmap */}
      <div className="glass-card" style={{ marginBottom: '1.25rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '0.9rem',
          }}
        >
          <div className="section-title" style={{ marginBottom: 0 }}>
            <span className="section-title__dot" />
            NIFTY 50 Sector Heatmap
          </div>
          {selectedSector !== 'ALL' && (
            <button
              className="timeframe-btn"
              onClick={() => setSelectedSector('ALL')}
              style={{ fontSize: '0.75rem', padding: '0.3rem 0.7rem' }}
            >
              Clear Sector Filter ({selectedSector})
            </button>
          )}
        </div>

        {loading ? (
          <div className="skeleton skeleton--chart" style={{ height: '120px' }} />
        ) : (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(175px, 1fr))',
              gap: '0.65rem',
            }}
          >
            {sectors.map((sec) => {
              const isSelected = selectedSector === sec.sector;
              const ret = sec.avg_return_pct;
              const bgTint =
                ret !== null && ret > 0
                  ? 'rgba(16, 185, 129, 0.10)'
                  : ret !== null && ret < 0
                  ? 'rgba(239, 68, 68, 0.10)'
                  : 'var(--bg-card-subtle)';

              return (
                <button
                  key={sec.sector}
                  onClick={() =>
                    setSelectedSector(isSelected ? 'ALL' : sec.sector)
                  }
                  style={{
                    textAlign: 'left',
                    padding: '0.7rem 0.85rem',
                    borderRadius: '10px',
                    background: bgTint,
                    border: isSelected
                      ? '1px solid var(--color-cyan)'
                      : '1px solid var(--border-card)',
                    color: 'var(--text-primary)',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ fontSize: '0.76rem', fontWeight: 600, marginBottom: '0.25rem' }}>
                    {sec.sector}
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                    <span
                      className={ret > 0 ? 'text-up' : ret < 0 ? 'text-down' : ''}
                      style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.92rem' }}
                    >
                      {ret !== null ? `${ret >= 0 ? '+' : ''}${ret.toFixed(2)}%` : '—'}
                    </span>
                    <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                      {sec.up_count}↑ {sec.down_count}↓
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Screener Table */}
      <div className="glass-card">
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.75rem',
            marginBottom: '1rem',
          }}
        >
          <div className="section-title" style={{ marginBottom: 0 }}>
            <span className="section-title__dot" />
            NSE Signal Screener ({filtered.length})
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="text"
              placeholder="Search ticker or name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                background: 'var(--bg-card-elevated)',
                border: '1px solid var(--border-card)',
                borderRadius: '8px',
                padding: '0.38rem 0.7rem',
                color: 'var(--text-primary)',
                fontSize: '0.8rem',
              }}
            />
            {['ALL', 'UP', 'DOWN', 'HOLD'].map((sig) => (
              <button
                key={sig}
                className={`timeframe-btn ${selectedSignal === sig ? 'timeframe-btn--active' : ''}`}
                onClick={() => setSelectedSignal(sig)}
                style={{ fontSize: '0.75rem', padding: '0.35rem 0.7rem' }}
              >
                {sig}
              </button>
            ))}
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              style={{
                background: 'var(--bg-card-elevated)',
                border: '1px solid var(--border-card)',
                borderRadius: '8px',
                padding: '0.38rem 0.6rem',
                color: 'var(--text-primary)',
                fontSize: '0.78rem',
              }}
            >
              <option value="confidence">Sort: Confidence</option>
              <option value="return">Sort: Daily Return</option>
              <option value="sentiment">Sort: Sentiment</option>
              <option value="ticker">Sort: Ticker</option>
            </select>
          </div>
        </div>

        {error && (
          <div style={{ color: 'var(--color-down)', fontSize: '0.85rem' }}>
            Failed to load screener: {error}
          </div>
        )}

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-card)', color: 'var(--text-muted)', textAlign: 'left' }}>
                <th style={{ padding: '0.55rem 0.65rem' }}>Ticker</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>Sector</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>Close</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>Daily %</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>AI Signal</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>Confidence</th>
                <th style={{ padding: '0.55rem 0.65rem' }}>Sentiment</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((s) => (
                <tr
                  key={s.ticker}
                  onClick={() => onSelectTicker?.(s.ticker)}
                  style={{
                    borderBottom: '1px solid var(--border-subtle)',
                    cursor: 'pointer',
                  }}
                >
                  <td style={{ padding: '0.6rem 0.65rem', fontWeight: 600 }}>
                    {s.ticker.replace('.NS', '')}
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                      {s.name}
                    </div>
                  </td>
                  <td style={{ padding: '0.6rem 0.65rem', color: 'var(--text-secondary)' }}>{s.sector}</td>
                  <td style={{ padding: '0.6rem 0.65rem', fontFamily: 'var(--font-mono)' }}>
                    {s.close !== null ? `₹${s.close.toFixed(2)}` : '—'}
                  </td>
                  <td
                    style={{ padding: '0.6rem 0.65rem', fontFamily: 'var(--font-mono)' }}
                    className={
                      s.daily_change_pct > 0 ? 'text-up' : s.daily_change_pct < 0 ? 'text-down' : ''
                    }
                  >
                    {s.daily_change_pct !== null
                      ? `${s.daily_change_pct >= 0 ? '+' : ''}${s.daily_change_pct.toFixed(2)}%`
                      : '—'}
                  </td>
                  <td style={{ padding: '0.6rem 0.65rem' }}>
                    <span
                      className={
                        s.signal === 'UP' ? 'text-up' : s.signal === 'DOWN' ? 'text-down' : ''
                      }
                      style={{ fontWeight: 600 }}
                    >
                      {s.signal}
                    </span>
                  </td>
                  <td style={{ padding: '0.6rem 0.65rem', fontFamily: 'var(--font-mono)' }}>
                    {s.confidence !== null ? `${(s.confidence * 100).toFixed(1)}%` : '—'}
                  </td>
                  <td
                    style={{ padding: '0.6rem 0.65rem', fontFamily: 'var(--font-mono)' }}
                    className={s.sentiment > 0 ? 'text-up' : s.sentiment < 0 ? 'text-down' : ''}
                  >
                    {s.sentiment !== null ? s.sentiment.toFixed(3) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
