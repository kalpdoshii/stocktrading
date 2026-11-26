/**
 * App.jsx — StockTrading Desktop Executive Platform
 * ==================================================
 * Desktop layout featuring a top Header Navbar with screen tab navigation,
 * where each screen block is dedicated to 1 full screen.
 */

import React, { useState, useEffect } from 'react';
import { useApi } from './hooks/useApi';
import {
  getTickers,
  getWatchlist,
  addToWatchlist,
  removeFromWatchlist,
} from './services/api';
import Navbar from './components/Navbar';
import IndianMarketOverview from './components/IndianMarketOverview';
import MarketNewsCard from './components/MarketNewsCard';
import StockAnalysisCard from './components/StockAnalysisCard';
import StockComparisonCard from './components/StockComparisonCard';
import ScreenerCard from './components/ScreenerCard';
import PaperPortfolioCard from './components/PaperPortfolioCard';
import SentimentAnalysisCard from './components/SentimentAnalysisCard';
import BacktestResultsCard from './components/BacktestResultsCard';

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [selectedTicker, setSelectedTicker] = useState('RELIANCE.NS');
  const [watchlist, setWatchlist] = useState(['RELIANCE.NS', 'TCS.NS', 'INFY.NS']);

  const { data: tickersData } = useApi(getTickers);
  const tickers = tickersData?.tickers || [];

  useEffect(() => {
    let active = true;
    getWatchlist()
      .then((res) => {
        if (active && Array.isArray(res?.tickers)) {
          setWatchlist(res.tickers);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const toggleWatchlist = async (ticker) => {
    const exists = watchlist.includes(ticker);
    setWatchlist((prev) =>
      exists ? prev.filter((t) => t !== ticker) : [...prev, ticker]
    );
    try {
      const res = exists
        ? await removeFromWatchlist(ticker)
        : await addToWatchlist(ticker);
      if (Array.isArray(res?.tickers)) {
        setWatchlist(res.tickers);
      }
    } catch {
      // Keep optimistic state if backend call fails transiently
    }
  };

  const handleSelectTickerAndAnalyze = (ticker) => {
    setSelectedTicker(ticker);
    setActiveTab('analysis');
  };

  return (
    <div className="desktop-app-container">
      {/* Top Header Navbar */}
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
      />

      {/* Main Screen Block (1 screen block contains 1 screen) */}
      <main className="desktop-main-viewport">
        {activeTab === 'overview' && (
          <div className="screen-block fade-in" key="overview">
            <IndianMarketOverview
              onSelectTicker={handleSelectTickerAndAnalyze}
            />
          </div>
        )}

        {activeTab === 'screener' && (
          <div className="screen-block fade-in" key="screener">
            <ScreenerCard
              onSelectTicker={handleSelectTickerAndAnalyze}
            />
          </div>
        )}

        {activeTab === 'news' && (
          <div className="screen-block fade-in" key="news">
            <MarketNewsCard
              onSelectTicker={handleSelectTickerAndAnalyze}
            />
          </div>
        )}

        {activeTab === 'analysis' && (
          <div className="screen-block fade-in" key="analysis">
            <StockAnalysisCard
              ticker={selectedTicker}
              onSelectTicker={setSelectedTicker}
              watchlist={watchlist}
              onToggleWatchlist={toggleWatchlist}
            />
          </div>
        )}

        {activeTab === 'compare' && (
          <div className="screen-block fade-in" key="compare">
            <StockComparisonCard
              tickers={tickers}
              onSelectTicker={handleSelectTickerAndAnalyze}
            />
          </div>
        )}

        {activeTab === 'portfolio' && (
          <div className="screen-block fade-in" key="portfolio">
            <PaperPortfolioCard
              tickers={tickers}
              onSelectTicker={handleSelectTickerAndAnalyze}
            />
          </div>
        )}

        {activeTab === 'sentiment' && (
          <div className="screen-block fade-in" key="sentiment">
            <SentimentAnalysisCard
              ticker={selectedTicker}
              onSelectTicker={setSelectedTicker}
              tickers={tickers}
            />
          </div>
        )}

        {activeTab === 'backtest' && (
          <div className="screen-block fade-in" key="backtest">
            <BacktestResultsCard
              ticker={selectedTicker}
              onSelectTicker={setSelectedTicker}
              tickers={tickers}
            />
          </div>
        )}
      </main>
    </div>
  );
}
