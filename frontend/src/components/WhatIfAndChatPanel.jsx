import React, { useState } from 'react';
import { runWhatIf, askAiChat } from '../services/api';

const QUICK_QUESTIONS = [
  'Why is the model giving this signal?',
  'What are the main risk factors right now?',
  'How much is news sentiment driving this call?',
];

export default function WhatIfAndChatPanel({ ticker }) {
  const [sentimentDelta, setSentimentDelta] = useState(0);
  const [returnDelta, setReturnDelta] = useState(0);
  const [simResult, setSimResult] = useState(null);
  const [simLoading, setSimLoading] = useState(false);

  const [question, setQuestion] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);

  const handleSimulate = async () => {
    setSimLoading(true);
    try {
      const res = await runWhatIf(ticker, {
        sentiment_delta: Number(sentimentDelta),
        return_delta_pct: Number(returnDelta),
      });
      setSimResult(res);
    } catch {
      setSimResult(null);
    } finally {
      setSimLoading(false);
    }
  };

  const handleAsk = async (qText) => {
    const q = (qText || question).trim();
    if (!q) return;
    setChatLoading(true);
    if (!qText) setQuestion('');
    try {
      const res = await askAiChat(ticker, q);
      setChatHistory((prev) => [...prev, { q, a: res.answer }]);
    } catch (err) {
      setChatHistory((prev) => [...prev, { q, a: `Error: ${err.message}` }]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <div
      className="two-col-grid"
      style={{
        marginTop: '1.25rem',
      }}
    >
      {/* What-If Simulator */}
      <section className="glass-card">
        <div className="section-title">
          <span className="section-title__dot" />
          What-If Scenario Simulator
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem', fontSize: '0.82rem' }}>
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <span>Sentiment Shift</span>
              <strong style={{ fontFamily: 'var(--font-mono)' }}>
                {sentimentDelta >= 0 ? '+' : ''}{Number(sentimentDelta).toFixed(2)}
              </strong>
            </div>
            <input
              type="range"
              min="-0.5"
              max="0.5"
              step="0.05"
              value={sentimentDelta}
              onChange={(e) => setSentimentDelta(Number(e.target.value))}
              style={{ width: '100%' }}
            />
          </div>

          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <span>Daily Return Shock</span>
              <strong style={{ fontFamily: 'var(--font-mono)' }}>
                {returnDelta >= 0 ? '+' : ''}{Number(returnDelta).toFixed(1)}%
              </strong>
            </div>
            <input
              type="range"
              min="-5"
              max="5"
              step="0.5"
              value={returnDelta}
              onChange={(e) => setReturnDelta(Number(e.target.value))}
              style={{ width: '100%' }}
            />
          </div>

          <button
            onClick={handleSimulate}
            disabled={simLoading}
            className="timeframe-btn timeframe-btn--active"
            style={{ padding: '0.45rem 0.9rem', alignSelf: 'flex-start' }}
          >
            {simLoading ? 'Simulating...' : 'Run What-If Simulation'}
          </button>

          {simResult && (
            <div
              style={{
                background: 'var(--bg-card-subtle)',
                border: '1px solid var(--border-card)',
                borderRadius: '8px',
                padding: '0.7rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Baseline:</span>
                <span>
                  <strong>{simResult.base_signal}</strong> ({(simResult.base_confidence * 100).toFixed(1)}%)
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Simulated:</span>
                <span>
                  <strong
                    className={
                      simResult.simulated_signal === 'UP'
                        ? 'text-up'
                        : simResult.simulated_signal === 'DOWN'
                        ? 'text-down'
                        : ''
                    }
                  >
                    {simResult.simulated_signal}
                  </strong>{' '}
                  ({(simResult.simulated_confidence * 100).toFixed(1)}%, P(UP) Δ{' '}
                  {simResult.prob_up_delta >= 0 ? '+' : ''}
                  {(simResult.prob_up_delta * 100).toFixed(1)}%)
                </span>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Ask AI Analyst Chat */}
      <section className="glass-card">
        <div className="section-title">
          <span className="section-title__dot" />
          Ask AI Analyst — {ticker}
        </div>

        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.7rem' }}>
          {QUICK_QUESTIONS.map((q) => (
            <button
              key={q}
              onClick={() => handleAsk(q)}
              disabled={chatLoading}
              className="timeframe-btn"
              style={{ fontSize: '0.72rem', padding: '0.25rem 0.55rem' }}
            >
              {q}
            </button>
          ))}
        </div>

        <div
          style={{
            maxHeight: '150px',
            overflowY: 'auto',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.5rem',
            marginBottom: '0.7rem',
            fontSize: '0.8rem',
          }}
        >
          {chatHistory.map((item, idx) => (
            <div
              key={idx}
              style={{
                background: 'var(--bg-card-subtle)',
                border: '1px solid var(--border-subtle)',
                borderRadius: '8px',
                padding: '0.5rem 0.65rem',
              }}
            >
              <div style={{ color: 'var(--color-cyan)', fontWeight: 600, marginBottom: '0.2rem' }}>
                Q: {item.q}
              </div>
              <div style={{ color: 'var(--text-primary)' }}>{item.a}</div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleAsk();
          }}
          style={{ display: 'flex', gap: '0.5rem' }}
        >
          <input
            type="text"
            placeholder={`Ask about ${ticker.replace('.NS', '')}...`}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            style={{
              flex: 1,
              background: 'var(--bg-card-elevated)',
              border: '1px solid var(--border-card)',
              borderRadius: '8px',
              padding: '0.42rem 0.7rem',
              color: 'var(--text-primary)',
              fontSize: '0.8rem',
            }}
          />
          <button
            type="submit"
            disabled={chatLoading}
            className="timeframe-btn timeframe-btn--active"
            style={{ padding: '0.42rem 0.85rem', fontSize: '0.8rem' }}
          >
            {chatLoading ? '...' : 'Ask'}
          </button>
        </form>
      </section>
    </div>
  );
}
