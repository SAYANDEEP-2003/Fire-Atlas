import { Component, StrictMode, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';

/** An error in one page shows a message there, and never an empty screen. */
class Safe extends Component<{ children: ReactNode }, { error: string }> {
  state = { error: '' };
  static getDerivedStateFromError(error: Error) { return { error: error?.message || 'unknown' }; }
  render() {
    return this.state.error ? <div className="crash" role="alert"><h1>Fire Atlas stopped</h1><p>Something went wrong while this page was drawn. Open it again to carry on.</p>
      <button className="button" onClick={() => { window.location.hash = 'overview'; this.setState({ error: '' }); }}>Open the Overview</button><small>What the browser said: {this.state.error}</small></div> : this.props.children;
  }
}
// The words "Fire Atlas" and the turning ring are drawn first. Then the page starts.
let begun = false;
const begin = () => { if (begun) return; begun = true; createRoot(document.getElementById('root')!).render(<StrictMode><Safe><App /></Safe></StrictMode>); };
requestAnimationFrame(() => setTimeout(begin)); setTimeout(begin, 400);
