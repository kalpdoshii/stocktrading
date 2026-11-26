import { useEffect, useState } from 'react';
import { getRefreshStatus, startRefresh } from '../services/api';

export default function RefreshControl() {
  const [status, setStatus] = useState('idle');
  const [startedAt, setStartedAt] = useState(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [message, setMessage] = useState('');

  const loadStatus = async () => {
    try {
      const result = await getRefreshStatus();
      setStatus(result.status);
      setStartedAt(result.started_at);
    } catch {
      setStatus('unavailable');
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  useEffect(() => {
    if (status !== 'running') return undefined;
    const timer = setInterval(() => {
      loadStatus();
      if (startedAt) {
        setElapsedSeconds(Math.max(0, Math.round((Date.now() - new Date(startedAt).getTime()) / 1000)));
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [status, startedAt]);

  const refresh = async () => {
    setMessage('');
    try {
      await startRefresh();
      setStatus('running');
      setElapsedSeconds(0);
    } catch (error) {
      setMessage(error.message || 'Refresh could not start');
    }
  };

  const isRunning = status === 'running';

  return (
    <div className="refresh-control-container">
      <button
        type="button"
        className={`refresh-btn ${isRunning ? 'refresh-btn--loading' : ''}`}
        onClick={refresh}
        disabled={isRunning}
        title="Sync latest stock prices, news, and market data"
      >
        <svg
          className={`refresh-btn__icon ${isRunning ? 'spin' : ''}`}
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67" />
        </svg>
        <span>{isRunning ? `Syncing (${elapsedSeconds}s)` : 'Update Data'}</span>
      </button>

      <div className={`refresh-status-badge refresh-status-badge--${status}`}>
        <span className="refresh-status-dot" />
        <span className="refresh-status-text">
          {status === 'completed'
            ? 'Up to date'
            : isRunning
              ? 'Updating'
              : status === 'failed'
                ? 'Update error'
                : 'Auto-sync active'}
        </span>
      </div>

      {message && <div className="refresh-control__error">{message}</div>}
    </div>
  );
}
