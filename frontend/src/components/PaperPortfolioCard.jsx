import React, { useState, useEffect, useCallback } from 'react';
import {
  getPortfolio,
  placePaperTrade,
  autoExecuteTrades,
  resetPortfolio,
} from '../services/api';

export default function PaperPortfolioCard({ tickers = [], onSelectTicker }) {
  const [portfolio, setPortfolio] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [tradeTicker, setTradeTicker] = useState('RELIANCE.NS');
  const [tradeSide, setTradeSide] = useState('BUY');
  const [quantity, setQuantity] = useState(10);
  const [feedback, setFeedback] = useState(null);

  const loadPortfolio = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getPortfolio();
      setPortfolio(data);
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadPortfolio();
  }, [loadPortfolio]);

  const handleOrder = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback(null);
    try {
      const updated = await placePaperTrade(tradeTicker, tradeSide, Number(quantity));
      setPortfolio(updated);
      setFeedback({
        type: 'success',
        text: `${tradeSide} ${quantity} ${tradeTicker.replace('.NS', '')} executed.`,
      });
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setSubmitting(false);
    }
  };

  const handleAutoTrade = async () => {
    setSubmitting(true);
    setFeedback(null);
    try {
      const updated = await autoExecuteTrades();
      setPortfolio(updated);
      const count = updated.executed_orders?.length || 0;
      setFeedback({
        type: 'success',
        text: count > 0
          ? `Executed ${count} AI-signal order${count > 1 ? 's' : ''} on your watchlist.`
          : 'No high-conviction watchlist signals eligible right now.',
      });
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async () => {
    setSubmitting(true);
    setFeedback(null);
    try {
      const updated = await resetPortfolio();
      setPortfolio(updated);
      setFeedback({ type: 'success', text: 'Paper portfolio reset to ₹10,00,000.' });
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !portfolio) {
    return (
      <div className="screen-content">
        <div className="glass-card">
          <div className="skeleton skeleton--chart" style={{ height: '240px' }} />
        </div>
      </div>
    );
  }

  const holdings = portfolio?.holdings || [];
  const trades = portfolio?.trades || [];

  return (
    <div className="screen-content">
      {/* KPI Summary */}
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
            Virtual Paper Portfolio
          </div>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button
              className="timeframe-btn timeframe-btn--active"
              onClick={handleAutoTrade}
              disabled={submitting}
              style={{ fontSize: '0.78rem', padding: '0.4rem 0.8rem' }}
            >
              Auto-Trade AI Signals
            </button>
            <button
              className="timeframe-btn"
              onClick={handleReset}
              disabled={submitting}
              style={{ fontSize: '0.78rem', padding: '0.4rem 0.8rem' }}
            >
              Reset ₹10L
            </button>
          </div>
        </div>

        <div className="stock-stats-grid">
          <div className="stock-stat-box">
            <div className="stat-box-title">Total Portfolio Value</div>
            <div className="stat-box-value">
              ₹{(portfolio?.total_value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="stock-stat-box">
            <div className="stat-box-title">Available Cash</div>
            <div className="stat-box-value">
              ₹{(portfolio?.cash_balance || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="stock-stat-box">
            <div className="stat-box-title">Invested Value</div>
            <div className="stat-box-value">
              ₹{(portfolio?.invested_value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="stock-stat-box">
            <div className="stat-box-title">Total P&L</div>
            <div
              className={`stat-box-value ${
                (portfolio?.total_pnl || 0) >= 0 ? 'text-up' : 'text-down'
              }`}
            >
              {(portfolio?.total_pnl || 0) >= 0 ? '+' : ''}
              ₹{(portfolio?.total_pnl || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })} (
              {(portfolio?.total_return_pct || 0).toFixed(2)}%)
            </div>
          </div>
        </div>

        {/* Order Ticket */}
        <form
          onSubmit={handleOrder}
          style={{
            display: 'flex',
            gap: '0.6rem',
            flexWrap: 'wrap',
            alignItems: 'center',
            marginTop: '1rem',
            paddingTop: '1rem',
            borderTop: '1px solid var(--border-subtle)',
          }}
        >
          <select
            value={tradeTicker}
            onChange={(e) => setTradeTicker(e.target.value)}
            style={{
              background: 'var(--bg-card-elevated)',
              border: '1px solid var(--border-card)',
              borderRadius: '8px',
              padding: '0.45rem 0.75rem',
              color: 'var(--text-primary)',
              fontSize: '0.82rem',
            }}
          >
            {(tickers.length ? tickers : [{ ticker: 'RELIANCE.NS' }, { ticker: 'TCS.NS' }, { ticker: 'INFY.NS' }]).map((t) => (
              <option key={t.ticker} value={t.ticker}>
                {t.ticker}
              </option>
            ))}
          </select>

          <select
            value={tradeSide}
            onChange={(e) => setTradeSide(e.target.value)}
            style={{
              background: 'var(--bg-card-elevated)',
              border: '1px solid var(--border-card)',
              borderRadius: '8px',
              padding: '0.45rem 0.75rem',
              color: 'var(--text-primary)',
              fontSize: '0.82rem',
            }}
          >
            <option value="BUY">BUY</option>
            <option value="SELL">SELL</option>
          </select>

          <input
            type="number"
            min="1"
            max="10000"
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            style={{
              width: '90px',
              background: 'var(--bg-card-elevated)',
              border: '1px solid var(--border-card)',
              borderRadius: '8px',
              padding: '0.45rem 0.65rem',
              color: 'var(--text-primary)',
              fontSize: '0.82rem',
            }}
          />

          <button
            type="submit"
            disabled={submitting}
            className="timeframe-btn timeframe-btn--active"
            style={{ padding: '0.45rem 1rem', fontSize: '0.82rem' }}
          >
            {submitting ? 'Executing...' : 'Place Simulated Order'}
          </button>

          {feedback && (
            <span
              style={{
                fontSize: '0.8rem',
                color: feedback.type === 'error' ? 'var(--color-down)' : 'var(--color-up)',
              }}
            >
              {feedback.text}
            </span>
          )}
        </form>
      </div>

      {/* Holdings & Trade History */}
      <div className="two-col-grid">
        <div className="glass-card">
          <div className="section-title">
            <span className="section-title__dot" />
            Open Positions ({holdings.length})
          </div>
          {holdings.length === 0 ? (
            <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
              No open positions yet. Place a simulated BUY order above.
            </div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border-card)', color: 'var(--text-muted)', textAlign: 'left' }}>
                  <th style={{ padding: '0.45rem' }}>Ticker</th>
                  <th style={{ padding: '0.45rem' }}>Qty</th>
                  <th style={{ padding: '0.45rem' }}>Avg Price</th>
                  <th style={{ padding: '0.45rem' }}>LTP</th>
                  <th style={{ padding: '0.45rem' }}>P&L</th>
                </tr>
              </thead>
              <tbody>
                {holdings.map((h) => (
                  <tr
                    key={h.ticker}
                    onClick={() => onSelectTicker?.(h.ticker)}
                    style={{ borderBottom: '1px solid var(--border-subtle)', cursor: 'pointer' }}
                  >
                    <td style={{ padding: '0.5rem 0.45rem', fontWeight: 600 }}>{h.ticker.replace('.NS', '')}</td>
                    <td style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}>{h.quantity}</td>
                    <td style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}>₹{h.avg_price.toFixed(2)}</td>
                    <td style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}>₹{h.current_price.toFixed(2)}</td>
                    <td
                      style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}
                      className={h.unrealized_pnl >= 0 ? 'text-up' : 'text-down'}
                    >
                      {h.unrealized_pnl >= 0 ? '+' : ''}₹{h.unrealized_pnl.toFixed(2)} ({h.unrealized_pnl_pct.toFixed(1)}%)
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="glass-card">
          <div className="section-title">
            <span className="section-title__dot" />
            Recent Simulated Trades
          </div>
          {trades.length === 0 ? (
            <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
              No simulated trades executed yet.
            </div>
          ) : (
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border-card)', color: 'var(--text-muted)', textAlign: 'left' }}>
                  <th style={{ padding: '0.45rem' }}>Ticker</th>
                  <th style={{ padding: '0.45rem' }}>Side</th>
                  <th style={{ padding: '0.45rem' }}>Qty</th>
                  <th style={{ padding: '0.45rem' }}>Price</th>
                  <th style={{ padding: '0.45rem' }}>Signal</th>
                </tr>
              </thead>
              <tbody>
                {trades.slice(0, 10).map((t) => (
                  <tr key={t.id} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                    <td style={{ padding: '0.5rem 0.45rem', fontWeight: 600 }}>{t.ticker.replace('.NS', '')}</td>
                    <td
                      style={{ padding: '0.5rem 0.45rem', fontWeight: 600 }}
                      className={t.side === 'BUY' ? 'text-up' : 'text-down'}
                    >
                      {t.side}
                    </td>
                    <td style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}>{t.quantity}</td>
                    <td style={{ padding: '0.5rem 0.45rem', fontFamily: 'var(--font-mono)' }}>₹{t.price.toFixed(2)}</td>
                    <td style={{ padding: '0.5rem 0.45rem', color: 'var(--text-muted)' }}>{t.signal_at_trade || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
