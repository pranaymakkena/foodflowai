import React from 'react';
import { reportError } from '../utils/monitor';

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, info) {
    console.error('App error:', error, info);
    reportError(error?.message, `${error?.stack || ''}\n${info?.componentStack || ''}`, 'render');
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          minHeight: '100vh',
          background: '#f0ece6',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexDirection: 'column',
          gap: '16px',
          padding: '24px',
          fontFamily: 'Nunito, system-ui, sans-serif',
        }}>
          <span style={{ fontSize: '48px' }}>⚠️</span>
          <h2 style={{ color: '#f97316', margin: 0, fontWeight: 900, fontSize: '22px' }}>Something went wrong</h2>
          <pre style={{
            background: '#fff',
            border: '1px solid #e7e5e4',
            padding: '16px',
            borderRadius: '12px',
            color: '#ef4444',
            fontSize: '13px',
            maxWidth: '600px',
            overflowX: 'auto',
            whiteSpace: 'pre-wrap',
          }}>
            {this.state.error?.message}
          </pre>
          <button
            onClick={() => window.location.reload()}
            style={{
              background: '#f97316',
              color: 'white',
              border: 'none',
              padding: '10px 24px',
              borderRadius: '12px',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: 800,
              fontFamily: 'Nunito, system-ui, sans-serif',
            }}
          >
            Reload
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
