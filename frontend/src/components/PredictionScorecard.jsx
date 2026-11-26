import React from 'react';
import { useApi } from '../hooks/useApi';
import { getPredictionScorecard } from '../services/api';

export default function PredictionScorecard({ ticker }) {
  const { data, loading, error } = useApi(getPredictionScorecard, ticker, 90);

  if (loading) {
    return (
      <div className="glass-card" style={{ marginTop: '1.25rem' }}>
        <div className="section-title">
          <span className="section-title__dot" />
          Live Prediction Scorecard
        </div>
        <div className="skeleton skeleton--chart" style={{ height: '140px' }} />
      </div>
    );
  }

  if (error || !data) {
    return null;
  }

  const {
    directional_predictions = 0,
    correct_predictions = 0,
    abstained_count = 0,
    hit_rate = null,
    up_accuracy = null,
    down_accuracy = null,
    current_streak = 0,
    confidence_buckets = [],
    recent_outcomes = [],
  } = data;

  const streakLabel =
    current_streak > 0
      ? `+${current_streak} Hit${current_streak > 1 ? 's' : ''}`
      : current_streak < 0
      ? `${current_streak} Miss${current_streak < -1 ? 'es' : ''}`
      : '—';

  return (
    <section className="glass-card fade-in" style={{ marginTop: '1.25rem' }}>
      <div
        className="section-title"
        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span className="section-title__dot" />
          Live Prediction Scorecard — {ticker}
        </div>
        <span className="market-overview__as-of">{data.model_version}</span>
      </div>

      {/* Summary KPI Row */}
      <div className="stock-stats-grid" style={{ marginTop: '0.75rem', marginBottom: '1rem' }}>
        <div className="stock-stat-box">
          <div className="stat-box-title">Directional Hit Rate</div>
          <div
            className={`stat-box-value ${
              hit_rate !== null ? (hit_rate >= 50 ? 'text-up' : 'text-down') : ''
            }`}
          >
            {hit_rate !== null ? `${hit_rate.toFixed(1)}%` : 'N/A'}
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
            {correct_predictions}/{directional_predictions} graded
          </div>
        </div>

        <div className="stock-stat-box">
          <div className="stat-box-title text-up">UP Accuracy</div>
          <div className="stat-box-value">
            {up_accuracy !== null ? `${up_accuracy.toFixed(1)}%` : 'N/A'}
          </div>
        </div>

        <div className="stock-stat-box">
          <div className="stat-box-title text-down">DOWN Accuracy</div>
          <div className="stat-box-value">
            {down_accuracy !== null ? `${down_accuracy.toFixed(1)}%` : 'N/A'}
          </div>
        </div>

        <div className="stock-stat-box">
          <div className="stat-box-title">Current Streak</div>
          <div
            className={`stat-box-value ${
              current_streak > 0 ? 'text-up' : current_streak < 0 ? 'text-down' : ''
            }`}
          >
            {streakLabel}
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
            {abstained_count} HOLD abstained
          </div>
        </div>
      </div>

      {/* Confidence Buckets */}
      {confidence_buckets.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <div
            style={{
              fontSize: '0.78rem',
              color: 'var(--text-secondary)',
              marginBottom: '0.45rem',
              fontWeight: 600,
            }}
          >
            Precision by Confidence Bucket
          </div>
          <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
            {confidence_buckets.map((b) => (
              <div
                key={b.bucket}
                style={{
                  background: 'var(--bg-card-subtle)',
                  border: '1px solid var(--border-card)',
                  borderRadius: '8px',
                  padding: '0.45rem 0.75rem',
                  fontSize: '0.78rem',
                }}
              >
                <span style={{ color: 'var(--text-secondary)', marginRight: '0.5rem' }}>
                  {b.bucket}:
                </span>
                <strong className={b.hit_rate !== null && b.hit_rate >= 50 ? 'text-up' : ''}>
                  {b.hit_rate !== null ? `${b.hit_rate.toFixed(1)}%` : '—'}
                </strong>
                <span style={{ color: 'var(--text-muted)', marginLeft: '0.35rem' }}>
                  ({b.count})
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent Graded Outcomes Table */}
      {recent_outcomes.length > 0 ? (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-card)', color: 'var(--text-muted)', textAlign: 'left' }}>
                <th style={{ padding: '0.45rem 0.5rem' }}>Pred Date</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Next Close Date</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Predicted</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Confidence</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Actual</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Next-Day Return</th>
                <th style={{ padding: '0.45rem 0.5rem' }}>Result</th>
              </tr>
            </thead>
            <tbody>
              {recent_outcomes.map((row) => (
                <tr key={row.date} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                  <td style={{ padding: '0.45rem 0.5rem', fontFamily: 'var(--font-mono)' }}>{row.date}</td>
                  <td style={{ padding: '0.45rem 0.5rem', fontFamily: 'var(--font-mono)' }}>{row.next_date}</td>
                  <td style={{ padding: '0.45rem 0.5rem' }}>
                    <span className={row.signal === 'UP' ? 'text-up' : row.signal === 'DOWN' ? 'text-down' : ''}>
                      {row.signal}
                    </span>
                  </td>
                  <td style={{ padding: '0.45rem 0.5rem', fontFamily: 'var(--font-mono)' }}>
                    {(row.confidence * 100).toFixed(1)}%
                  </td>
                  <td style={{ padding: '0.45rem 0.5rem' }}>
                    <span className={row.actual_dir === 'UP' ? 'text-up' : 'text-down'}>
                      {row.actual_dir}
                    </span>
                  </td>
                  <td
                    style={{ padding: '0.45rem 0.5rem', fontFamily: 'var(--font-mono)' }}
                    className={row.actual_return_pct >= 0 ? 'text-up' : 'text-down'}
                  >
                    {row.actual_return_pct >= 0 ? '+' : ''}
                    {row.actual_return_pct.toFixed(2)}%
                  </td>
                  <td style={{ padding: '0.45rem 0.5rem' }}>
                    {row.signal === 'HOLD' ? (
                      <span style={{ color: 'var(--text-muted)' }}>ABSTAIN</span>
                    ) : row.is_correct ? (
                      <span className="text-up" style={{ fontWeight: 600 }}>HIT</span>
                    ) : (
                      <span className="text-down" style={{ fontWeight: 600 }}>MISS</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', padding: '0.5rem 0' }}>
          No graded predictions with next-day price outcomes available yet for {ticker}.
        </div>
      )}
    </section>
  );
}
