
import React, { useEffect, useState } from 'react';
import {
  ShieldCheck, FileUp, ScanSearch, History, Download, FileText,
  AlertTriangle, CheckCircle2, LockKeyhole, RefreshCw
} from 'lucide-react';

const API = 'http://127.0.0.1:5000/api';

function App() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [health, setHealth] = useState('checking');

  async function loadData() {
    try {
      const [h, r] = await Promise.all([fetch(`${API}/health`), fetch(`${API}/history`)]);
      setHealth(h.ok ? 'connected' : 'offline');
      if (r.ok) setHistory(await r.json());
    } catch {
      setHealth('offline');
    }
  }

  useEffect(() => { loadData(); }, []);

  async function handleScan(event) {
    event.preventDefault();
    if (!file) return setError('Please choose a PDF or TXT document first.');
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const data = new FormData();
      data.append('file', file);
      const response = await fetch(`${API}/scan`, { method: 'POST', body: data });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error || 'Scan failed.');
      setResult(body);
      await loadData();
    } catch (err) {
      setError(err.message || 'Could not connect to the backend.');
    } finally {
      setLoading(false);
    }
  }

  async function downloadRedacted() {
    if (!result) return;
    try {
      const response = await fetch(`${API}/scans/${result.id}/redacted`);
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.error || 'Download failed.');
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `redacted_${result.filename}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  }

  const scoreLabel = !result ? '' : result.risk_score >= 60 ? 'High risk' : result.risk_score >= 30 ? 'Medium risk' : result.risk_score > 0 ? 'Low risk' : 'No patterns found';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-icon"><ShieldCheck size={23}/></div><div><b>PrivacyShield</b><span>DOCUMENT SECURITY</span></div></div>
        <div className="nav-label">WORKSPACE</div>
        <a className="nav-item active"><ScanSearch size={18}/> Document scanner</a>
        <a className="nav-item" href="#history"><History size={18}/> Scan history</a>
        <div className="sidebar-note"><LockKeyhole size={19}/><b>Privacy-first demo</b><p>Find common personal-data patterns before sharing documents.</p></div>
        <div className="sidebar-footer"><span className={`status-dot ${health === 'connected' ? 'online' : ''}`}></span> API {health}</div>
      </aside>

      <main className="main-content">
        <header className="topbar"><div><span className="eyebrow">SECURITY WORKSPACE / SCANNER</span><h1>Document privacy scanner</h1><p>Discover sensitive information before it leaves your hands.</p></div><div className="top-chip"><ShieldCheck size={16}/> Privacy analysis</div></header>

        {error && <div className="alert"><AlertTriangle size={18}/>{error}<button onClick={() => setError('')}>Dismiss</button></div>}

        <section className="stats-grid">
          <div className="stat-card"><div className="stat-icon blue"><FileText/></div><span>Total scans</span><strong>{history.length}</strong><small>Recent scans shown</small></div>
          <div className="stat-card"><div className="stat-icon purple"><ScanSearch/></div><span>Latest findings</span><strong>{result?.finding_count ?? '—'}</strong><small>Patterns in latest scan</small></div>
          <div className="stat-card"><div className="stat-icon green"><ShieldCheck/></div><span>Scanner status</span><strong className="status-text">{health === 'connected' ? 'Online' : 'Offline'}</strong><small>Backend and database check</small></div>
        </section>

        <section className="content-grid">
          <div className="panel upload-panel">
            <div className="panel-heading"><div><span className="section-kicker">STEP 01</span><h2>Upload a document</h2><p>Choose a file to inspect for common PII patterns.</p></div><div className="heading-icon"><FileUp/></div></div>
            <form onSubmit={handleScan}>
              <label className="dropzone">
                <input type="file" accept=".pdf,.txt,application/pdf,text/plain" onChange={e => {setFile(e.target.files[0] || null); setResult(null);}}/>
                <div className="upload-icon"><FileUp size={27}/></div>
                <b>{file ? file.name : 'Choose a PDF or TXT file'}</b>
                <span>{file ? `${(file.size / 1024).toFixed(1)} KB · Ready to scan` : 'Click to browse · Maximum 10 MB'}</span>
              </label>
              <button className="primary-btn" type="submit" disabled={loading || !file}>{loading ? <><RefreshCw className="spin" size={17}/> Scanning...</> : <><ScanSearch size={17}/> Scan document</>}</button>
            </form>
            <div className="supported"><CheckCircle2 size={15}/> Supported: searchable PDF and plain text files</div>
            <div className="privacy-warning"><LockKeyhole size={17}/><span><b>Use sample data only.</b> This demo stores uploaded originals locally. Do not upload real identity, financial or confidential documents.</span></div>
          </div>

          <div className="panel result-panel">
            <div className="panel-heading"><div><span className="section-kicker">STEP 02</span><h2>Privacy analysis</h2><p>Review findings and risk estimate.</p></div><div className="heading-icon"><ShieldCheck/></div></div>
            {!result ? <div className="empty-state"><div className="empty-icon"><ScanSearch size={30}/></div><b>Your scan report will appear here</b><span>Upload a document and select Scan document to begin.</span></div> : <>
              <div className="risk-row"><div><span className="muted-label">DEMO RISK SCORE</span><div className="risk-number">{result.risk_score}<small>/100</small></div></div><div className={`risk-pill ${result.risk_score >= 60 ? 'high' : result.risk_score >= 30 ? 'medium' : 'low'}`}>{scoreLabel}</div></div>
              <div className="risk-track"><div style={{width: `${result.risk_score}%`}}/></div>
              <div className="result-meta"><span><FileText size={15}/>{result.filename}</span><span>{result.finding_count} finding(s)</span></div>
              <div className="findings-list">
                {result.findings.length === 0 ? <div className="no-findings"><CheckCircle2/> No supported patterns detected.</div> : result.findings.map((f, i) => <div className="finding" key={`${f.type}-${i}`}><div><b>{f.type}</b><span>{f.masked}</span></div><span className="detected-tag">Detected</span></div>)}
              </div>
              <button className="download-btn" onClick={downloadRedacted}><Download size={17}/> Download redacted document</button>
              <p className="fine-print">Risk score is a simple demo heuristic, not a formal security rating. Review the downloaded file manually.</p>
            </>}
          </div>
        </section>

        <section className="panel history-panel" id="history">
          <div className="history-heading"><div><span className="section-kicker">ACTIVITY</span><h2>Recent scan history</h2></div><button className="refresh-btn" onClick={loadData}><RefreshCw size={15}/> Refresh</button></div>
          {history.length === 0 ? <div className="history-empty">No saved scans yet. Your completed scans will appear here.</div> :
            <div className="table-wrap"><table><thead><tr><th>DOCUMENT</th><th>TYPE</th><th>FINDINGS</th><th>RISK SCORE</th><th>DATE</th></tr></thead><tbody>
              {history.map(item => <tr key={item.id}><td><FileText size={16}/>{item.original_filename}</td><td><span className="file-type">{item.file_type.toUpperCase()}</span></td><td>{item.finding_count}</td><td><span className={`score-badge ${item.risk_score >= 60 ? 'high' : item.risk_score >= 30 ? 'medium' : 'low'}`}>{item.risk_score}/100</span></td><td>{new Date(item.created_at).toLocaleString()}</td></tr>)}
            </tbody></table></div>}
        </section>
        <footer>PrivacyShield MVP · Pattern-based detection · Built with React, Flask & MySQL</footer>
      </main>
    </div>
  );
}

export default App;
