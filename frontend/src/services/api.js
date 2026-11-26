

const API_BASE = import.meta.env.VITE_API_BASE || '/api';

/**
 * Generic fetch wrapper with error handling.
 */
async function fetchApi(endpoint, options = {}) {
  try {
    const response = await fetch(`${API_BASE}${endpoint}`, options);
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `API error: ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    console.error(`API call failed: ${endpoint}`, error);
    throw error;
  }
}

/** Get list of available tickers */
export const getTickers = () => fetchApi('/tickers');

/** Dynamically add a custom NSE/BSE ticker */
export const addCustomTicker = (ticker, name = null, sector = null) =>
  fetchApi('/tickers/add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker, name, sector }),
  });

/** Get OHLCV price data with indicators for a ticker */
export const getPriceData = (ticker, limit = 365) =>
  fetchApi(`/price/${ticker}?limit=${limit}`);

/** Get latest prediction for a ticker */
export const getPrediction = (ticker) =>
  fetchApi(`/predict/${ticker}`);

/** Get sentiment data for a ticker */
export const getSentiment = (ticker, days = 30) =>
  fetchApi(`/sentiment/${ticker}?days=${days}`);

/** Get LLM explanation for a ticker */
export const getExplanation = (ticker) =>
  fetchApi(`/explain/${ticker}`);

/** Get backtest results for a ticker */
export const getBacktest = (ticker, model = 'sentiment_v1') =>
  fetchApi(`/backtest/${ticker}?model_version=${model}`);

/** Get model metrics comparison */
export const getMetricsComparison = () =>
  fetchApi('/metrics/compare');

/** Health check */
export const healthCheck = () => fetchApi('/health');

/** Get the Indian market overview and daily movers */
export const getMarketOverview = () => fetchApi('/market-overview');

/** Get the latest stored Indian market headlines */
export const getMarketNews = (limit = 12) => fetchApi(`/market-news?limit=${limit}`);

/** Get recent prediction confidence history for a ticker */
export const getPredictionHistory = (ticker, limit = 30) =>
  fetchApi(`/predict-history/${ticker}?limit=${limit}`);

/** Get live prediction scorecard (predicted vs actual) for a ticker */
export const getPredictionScorecard = (ticker, limit = 90) =>
  fetchApi(`/predict-scorecard/${ticker}?limit=${limit}`);

/** Compare 2-4 tickers side-by-side */
export const compareTickers = (tickers, days = 90) =>
  fetchApi(`/compare?tickers=${encodeURIComponent(tickers.join(','))}&days=${days}`);

/** Watchlist persistence endpoints */
export const getWatchlist = () => fetchApi('/watchlist');
export const addToWatchlist = (ticker) =>
  fetchApi(`/watchlist/${ticker}`, { method: 'POST' });
export const removeFromWatchlist = (ticker) =>
  fetchApi(`/watchlist/${ticker}`, { method: 'DELETE' });

/** Start and monitor the live data refresh */
export const startRefresh = () => fetchApi('/refresh', { method: 'POST' });
export const getRefreshStatus = () => fetchApi('/refresh/status');

/** NIFTY 50 Signal Screener & Sector Heatmap */
export const getScreener = (params = {}) => {
  const qs = new URLSearchParams();
  if (params.sector) qs.set('sector', params.sector);
  if (params.signal) qs.set('signal', params.signal);
  if (params.minConfidence) qs.set('min_confidence', params.minConfidence);
  const query = qs.toString();
  return fetchApi(`/screener${query ? `?${query}` : ''}`);
};

/** Paper Trading / Virtual Portfolio */
export const getPortfolio = () => fetchApi('/portfolio');
export const placePaperTrade = (ticker, side, quantity) =>
  fetchApi('/portfolio/trade', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker, side, quantity }),
  });
export const autoExecuteTrades = () =>
  fetchApi('/portfolio/auto-execute', { method: 'POST' });
export const resetPortfolio = () =>
  fetchApi('/portfolio/reset', { method: 'POST' });

/** Post-Market Alerts & Daily Digest */
export const getAlerts = () => fetchApi('/alerts');
export const generateAlerts = () => fetchApi('/alerts/generate', { method: 'POST' });
export const markAllAlertsRead = () => fetchApi('/alerts/read-all', { method: 'POST' });

/** What-If Simulator & AI Analyst Chat */
export const runWhatIf = (ticker, payload) =>
  fetchApi(`/predict/${ticker}/what-if`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

export const askAiChat = (ticker, question) =>
  fetchApi(`/explain/${ticker}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  });
