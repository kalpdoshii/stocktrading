import React, { useState } from 'react';
import { useApi } from '../hooks/useApi';
import { compareTickers } from '../services/api';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';

const LINE_COLORS = ['#38bdf8', '#10b981', '#f59e0b', '#a855f7'];
const PRESETS = [
  { label: 'IT Giants', tickers: ['TCS.NS', 'INFY.NS', 'WIPRO.NS'] },
  { label: 'Banking', tickers: ['HDFCBANK.NS', 'ICICIBANK.NS', 'SBIN.NS'] },
  { label: 'Auto', tickers: ['TATAMOTORS.NS', 'MARUTI.NS', 'M&M.NS'] },
  { label: 'Blue Chips', tickers: ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS'] },
];

export default function StockComparisonCard({ tickers = [], onSelectTicker }) {
  const [selected, setSelected] = useState(['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS']);
  const [days, setDays] = useState(90);

  const { data, loading, error } = useApi(compareTickers, selected, days);

  const toggleTicker = (t) => {
    setSelected((prev) => {
      if (prev.includes(t)) {
        return prev.length > 2 ? prev.filter((item) => item !== t) : prev;
      }
      if (prev.length >= 4) {
        return [...prev.slice(1), t];
      }
      return [...prev, t];
    });
  };

  const chartData = data?.series || [];
  const summary = data?.summary || [];

  return (
    <div className="screen-content">
      <div className="glass-card" style={{ marginBottom: '1.25rem' }}>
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
            Side-by-Side Stock Comparison (Base = 100)
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {PRESETS.map((p) => (
              <button
                key={p.label}
                className="timeframe-btn"
                onClick={() => setSelected(p.tickers)}
                style={{ fontSize: '0.75rem', padding: '0.3rem 0.65rem' }}
              >
                {p.label}
              </button>
            ))}
            {[30, 90, 180, 365].map((d) => (
              <button
                key={d}
                className={`timeframe-btn ${days === d ? 'timeframe-btn--active' : ''}`}
                onClick={() => setDays(d)}
                style={{ fontSize: '0.75rem', padding: '0.3rem 0.65rem' }}
              >
                {d}D
              </button>
            ))}
          </div>
        </div>

        {/* Multi-ticker selector pills */}
        <div
          style={{
            display: 'flex',
            gap: '0.45rem',
            flexWrap: 'wrap',
            maxHeight: '105px',
            overflowY: 'auto',
            paddingBottom: '0.25rem',
          }}
        >
          {tickers.map((t) => {
            const isSelected = selected.includes(t.ticker);
            const colorIdx = selected.indexOf(t.ticker);
            return (
              <button
                key={t.ticker}
                onClick={() => toggleTicker(t.ticker)}
                style={{
                  padding: '0.28rem 0.6rem',
                  borderRadius: '999px',
                  fontSize: '0.74rem',
                  cursor: 'pointer',
                  border: isSelected
                    ? `1px solid ${LINE_COLORS[colorIdx]}`
                    : '1px solid var(--border-card)',
                  background: isSelected ? 'rgba(56, 189, 248, 0.12)' : 'var(--bg-card-subtle)',
                  color: isSelected ? 'var(--text-white)' : 'var(--text-secondary)',
                }}
              >
                {t.ticker.replace('.NS', '')}
              </button>
            );
          })}
        </div>
      </div>

      {/* Normalized Performance Chart */}
      <div className="glass-card" style={{ marginBottom: '1.25rem' }}>
        {loading ? (
          <div className="skeleton skeleton--chart" style={{ height: '300px' }} />
        ) : error ? (
          <div style={{ color: 'var(--color-down)', fontSize: '0.85rem' }}>
            Could not load comparison data: {error}
          </div>
        ) : (
          <div style={{ width: '100%', height: '320px' }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tickFormatter={(v) =>
                    new Date(v).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
                  }
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={['auto', 'auto']}
                  tickFormatter={(v) => v.toFixed(0)}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={{
                    background: 'var(--bg-card)',
                    border: '1px solid var(--border-card-hover)',
                    borderRadius: '8px',
                  }}
                  formatter={(value, name) => [`${Number(value).toFixed(2)}`, name.replace('.NS', '')]}
                />
                <Legend formatter={(val) => val.replace('.NS', '')} />
                {selected.map((t, idx) => (
                  <Line
                    key={t}
                    type="monotone"
                    dataKey={t}
                    stroke={LINE_COLORS[idx % LINE_COLORS.length]}
                    strokeWidth={2}
                    dot={false}
                    connectNulls
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Side-by-Side Metrics Table */}
      {summary.length > 0 && (
        <div className="glass-card">
          <div className="section-title">
            <span className="section-title__dot" />
            Side-by-Side Metrics
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border-card)', color: 'var(--text-muted)', textAlign: 'left' }}>
                  <th style={{ padding: '0.6rem 0.75rem' }}>Ticker</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>Sector</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>Latest Close</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>{days}D Return</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>AI Signal</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>Confidence</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>30D Sentiment</th>
                  <th style={{ padding: '0.6rem 0.75rem' }}>RSI (14)</th>
                </tr>
              </thead>
              <tbody>
                {summary.map((row) => (
                  <tr
                    key={row.ticker}
                    onClick={() => onSelectTicker?.(row.ticker)}
                    style={{
                      borderBottom: '1px solid var(--border-subtle)',
                      cursor: onSelectTicker ? 'pointer' : 'default',
                    }}
                  >
                    <td style={{ padding: '0.65rem 0.75rem', fontWeight: 600 }}>
                      {row.ticker.replace('.NS', '')}
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 400 }}>
                        {row.name}
                      </div>
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', color: 'var(--text-secondary)' }}>
                      {row.sector || '—'}
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', fontFamily: 'var(--font-mono)' }}>
                      {row.latest_close !== null ? `₹${row.latest_close.toFixed(2)}` : '—'}
                    </td>
                    <td
                      style={{ padding: '0.65rem 0.75rem', fontFamily: 'var(--font-mono)' }}
                      className={row.period_return_pct >= 0 ? 'text-up' : 'text-down'}
                    >
                      {row.period_return_pct !== null
                        ? `${row.period_return_pct >= 0 ? '+' : ''}${row.period_return_pct.toFixed(2)}%`
                        : '—'}
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem' }}>
                      <span
                        className={
                          row.signal === 'UP' ? 'text-up' : row.signal === 'DOWN' ? 'text-down' : ''
                        }
                        style={{ fontWeight: 600 }}
                      >
                        {row.signal || '—'}
                      </span>
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', fontFamily: 'var(--font-mono)' }}>
                      {row.confidence !== null ? `${(row.confidence * 100).toFixed(1)}%` : '—'}
                    </td>
                    <td
                      style={{ padding: '0.65rem 0.75rem', fontFamily: 'var(--font-mono)' }}
                      className={
                        row.avg_sentiment > 0 ? 'text-up' : row.avg_sentiment < 0 ? 'text-down' : ''
                      }
                    >
                      {row.avg_sentiment !== null ? row.avg_sentiment.toFixed(3) : '—'}
                    </td>
                    <td style={{ padding: '0.65rem 0.75rem', fontFamily: 'var(--font-mono)' }}>
                      {row.rsi_14 !== null ? row.rsi_14.toFixed(1) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
