import React, { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, parseApiError, BASE_URL } from '../api/api';
import { getMarket } from '../utils/market';
import { Upload, ChevronRight, ChevronLeft, Check, AlertCircle, Download } from 'lucide-react';

const IMPORT_TYPES = [
  {
    id: 'csv_item_sales',
    label: 'Item sales (recommended)',
    icon: '🧾',
    desc: 'Units sold per menu item per day, e.g. a POS product mix report. Powers the demand forecast.',
    requiredCols: ['date', 'menu_item', 'quantity'],
  },
  {
    id: 'csv_sales',
    label: 'Covers / guest counts',
    icon: '📊',
    desc: 'Import historical sales records (date, meal type, customer count)',
    requiredCols: ['date', 'meal_type', 'actual_count'],
  },
  {
    id: 'csv_inventory',
    label: 'Inventory',
    icon: '📦',
    desc: 'Import current ingredient stock levels',
    requiredCols: ['name', 'unit', 'current_stock', 'reorder_level', 'avg_daily_usage'],
  },
  {
    id: 'csv_menu',
    label: 'Menu Items',
    icon: '🍽️',
    desc: 'Import your menu with prices and categories',
    requiredCols: ['dish_name'],
  },
];

const STEPS = ['Choose type', 'Upload file', 'Map columns', 'Review', 'Done'];

function StepBar({ current }) {
  return (
    <div className="flex items-center gap-1 mb-8">
      {STEPS.map((s, i) => (
        <React.Fragment key={s}>
          <div className="flex flex-col items-center gap-1">
            <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold border-2 transition-all ${
              i < current ? 'bg-orange-500 border-orange-500 text-white' :
              i === current ? 'border-orange-500 text-orange-600 bg-orange-50' :
              'border-slate-200 text-slate-400 bg-white'
            }`}>
              {i < current ? <Check className="w-4 h-4" /> : i + 1}
            </div>
            <span className={`text-xs font-semibold hidden sm:block ${i === current ? 'text-orange-600' : 'text-slate-400'}`}>
              {s}
            </span>
          </div>
          {i < STEPS.length - 1 && (
            <div className={`flex-1 h-0.5 mb-5 ${i < current ? 'bg-orange-400' : 'bg-slate-200'}`} />
          )}
        </React.Fragment>
      ))}
    </div>
  );
}

export default function ImportWizard() {
  const navigate = useNavigate();
  const fileRef = useRef();

  const [step, setStep] = useState(0);
  const [importType, setImportType] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [mapping, setMapping] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  // ── Step 0: Choose import type ───────────────────────────────────────────
  const StepChooseType = () => (
    <div className="space-y-4">
      <h2 className="text-xl font-black text-slate-900">What are you importing?</h2>
      <p className="text-slate-500 text-sm">Select the type of data. Each type has a downloadable sample template.</p>
      <div className="grid gap-3">
        {IMPORT_TYPES.map(t => (
          <button
            key={t.id}
            onClick={() => { setImportType(t.id); setStep(1); }}
            className={`p-4 rounded-xl border-2 text-left transition-all flex items-start gap-4 hover:border-orange-400 hover:bg-orange-50 ${
              importType === t.id ? 'border-orange-500 bg-orange-50' : 'border-slate-200'
            }`}
          >
            <span className="text-3xl">{t.icon}</span>
            <div>
              <p className="font-bold text-slate-900">{t.label}</p>
              <p className="text-sm text-slate-500 mt-0.5">{t.desc}</p>
              <div className="flex flex-wrap gap-1 mt-2">
                {t.requiredCols.map(c => (
                  <span key={c} className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded font-mono">{c}</span>
                ))}
              </div>
            </div>
            <ChevronRight className="w-5 h-5 text-slate-300 ml-auto mt-1 flex-shrink-0" />
          </button>
        ))}
      </div>

      <div className="border-t border-slate-100 pt-4">
        <p className="text-sm text-slate-500 font-medium mb-2">📥 Download sample templates</p>
        <div className="flex flex-wrap gap-2">
          {(getMarket() === 'IN' ? ['item_sales_in', 'inventory_in', 'menu_in'] : ['item_sales', 'sales', 'inventory', 'menu']).map(name => (
            <a
              key={name}
              href={`${BASE_URL}/importer/templates/${name}`}
              download
              className="flex items-center gap-1.5 text-xs text-orange-600 hover:text-orange-700 font-semibold border border-orange-200 rounded-lg px-3 py-1.5 hover:bg-orange-50 transition-colors"
            >
              <Download className="w-3.5 h-3.5" />
              {name.replace(/_in$/, '').replace('_', ' ').replace(/^./, c => c.toUpperCase())}
            </a>
          ))}
        </div>
      </div>
    </div>
  );

  // ── Step 1: Upload file ──────────────────────────────────────────────────
  const handleFileUpload = async (f) => {
    setFile(f);
    setError('');
    setLoading(true);
    try {
      const form = new FormData();
      form.append('import_type', importType);
      form.append('file', f);
      const res = await api.post('/importer/preview', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setPreview(res.data);
      // Pre-fill mapping from suggestion
      setMapping(res.data.suggested_mapping || {});
      setStep(2);
    } catch (e) {
      setError(parseApiError(e, 'Failed to parse file. Check the format and try again.'));
    } finally {
      setLoading(false);
    }
  };

  const StepUpload = () => (
    <div className="space-y-4">
      <button onClick={() => setStep(0)} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700 font-semibold">
        <ChevronLeft className="w-4 h-4" /> Back
      </button>
      <h2 className="text-xl font-black text-slate-900">Upload your file</h2>
      <p className="text-slate-500 text-sm">
        Accepts CSV or XLSX. FoodFlow AI will auto-detect your columns in the next step.
      </p>

      {error && (
        <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          {error}
        </div>
      )}

      <div
        className="border-2 border-dashed border-slate-300 rounded-2xl p-10 text-center cursor-pointer hover:border-orange-400 hover:bg-orange-50 transition-all"
        onClick={() => fileRef.current?.click()}
        onDragOver={e => e.preventDefault()}
        onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files?.[0]; if (f) handleFileUpload(f); }}
      >
        {loading ? (
          <div className="flex flex-col items-center gap-3">
            <div className="w-8 h-8 border-4 border-orange-200 border-t-orange-500 rounded-full animate-spin" />
            <p className="text-sm font-semibold text-slate-600">Analyzing file…</p>
          </div>
        ) : (
          <>
            <Upload className="w-10 h-10 text-slate-300 mx-auto mb-3" />
            <p className="font-bold text-slate-700">Click to upload or drag and drop</p>
            <p className="text-sm text-slate-400 mt-1">CSV or XLSX, max 10 MB</p>
          </>
        )}
      </div>
      <input ref={fileRef} type="file" accept=".csv,.xlsx,.xls" className="hidden"
        onChange={e => { const f = e.target.files?.[0]; if (f) handleFileUpload(f); }} />
    </div>
  );

  // ── Step 2: Column mapping ───────────────────────────────────────────────
  const typeDef = IMPORT_TYPES.find(t => t.id === importType);
  const allCanonical = Object.keys(preview?.suggested_mapping || {});

  const StepMapping = () => (
    <div className="space-y-4">
      <button onClick={() => setStep(1)} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700 font-semibold">
        <ChevronLeft className="w-4 h-4" /> Back
      </button>
      <h2 className="text-xl font-black text-slate-900">Map columns</h2>
      <p className="text-slate-500 text-sm">
        FoodFlow AI detected <strong>{preview?.total_rows}</strong> rows in <span className="font-mono text-xs bg-slate-100 px-1 py-0.5 rounded">{preview?.filename}</span>.
        Review and adjust the column mapping below.
      </p>

      {/* Required columns */}
      <div className="space-y-2">
        {typeDef?.requiredCols.map(canonical => (
          <div key={canonical} className="flex items-center gap-3">
            <div className="w-40 flex-shrink-0">
              <span className="text-xs font-bold text-slate-700 uppercase tracking-widest">{canonical}</span>
              <span className="text-red-500 ml-0.5">*</span>
            </div>
            <select
              value={mapping[canonical] || ''}
              onChange={e => setMapping(m => ({ ...m, [canonical]: e.target.value }))}
              className={`flex-1 border rounded-lg px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-orange-200 ${
                mapping[canonical] ? 'border-green-300 bg-green-50' : 'border-red-300 bg-red-50'
              }`}
            >
              <option value="">— Select column —</option>
              {(preview?.detected_columns || []).map(col => (
                <option key={col} value={col}>{col}</option>
              ))}
            </select>
          </div>
        ))}
      </div>

      {/* Optional columns */}
      <details className="mt-2">
        <summary className="text-sm font-semibold text-slate-500 cursor-pointer hover:text-slate-700">
          Optional columns (expand to map)
        </summary>
        <div className="space-y-2 mt-3">
          {allCanonical.filter(c => !typeDef?.requiredCols.includes(c)).map(canonical => (
            <div key={canonical} className="flex items-center gap-3">
              <div className="w-40 flex-shrink-0">
                <span className="text-xs font-semibold text-slate-500">{canonical}</span>
              </div>
              <select
                value={mapping[canonical] || ''}
                onChange={e => setMapping(m => ({ ...m, [canonical]: e.target.value }))}
                className="flex-1 border border-slate-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-200"
              >
                <option value="">— Skip —</option>
                {(preview?.detected_columns || []).map(col => (
                  <option key={col} value={col}>{col}</option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </details>

      {/* Sample rows */}
      {preview?.sample_rows?.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Sample data</p>
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="text-xs w-full">
              <thead className="bg-slate-50">
                <tr>
                  {preview.detected_columns.map(col => (
                    <th key={col} className="px-3 py-2 text-left text-slate-600 font-semibold">{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.sample_rows.map((row, i) => (
                  <tr key={i} className="border-t border-slate-100">
                    {preview.detected_columns.map(col => (
                      <td key={col} className="px-3 py-2 text-slate-700">{String(row[col] ?? '')}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <button
        onClick={() => setStep(3)}
        disabled={typeDef?.requiredCols.some(c => !mapping[c])}
        className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold py-3 rounded-xl transition-colors flex items-center justify-center gap-2"
      >
        Review import <ChevronRight className="w-4 h-4" />
      </button>
    </div>
  );

  // ── Step 3: Review ───────────────────────────────────────────────────────
  const StepReview = () => (
    <div className="space-y-4">
      <button onClick={() => setStep(2)} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700 font-semibold">
        <ChevronLeft className="w-4 h-4" /> Back
      </button>
      <h2 className="text-xl font-black text-slate-900">Review before importing</h2>

      <div className="bg-slate-50 rounded-xl p-4 space-y-2 text-sm">
        <div className="flex justify-between">
          <span className="text-slate-500 font-medium">File</span>
          <span className="font-semibold text-slate-800">{preview?.filename}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-slate-500 font-medium">Type</span>
          <span className="font-semibold text-slate-800">{typeDef?.label}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-slate-500 font-medium">Rows to process</span>
          <span className="font-semibold text-slate-800">{preview?.total_rows}</span>
        </div>
      </div>

      <div>
        <p className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-2">Column mapping</p>
        {Object.entries(mapping).filter(([,v]) => v).map(([k, v]) => (
          <div key={k} className="flex items-center gap-2 text-sm py-1">
            <span className="font-mono text-xs bg-orange-50 text-orange-700 px-2 py-0.5 rounded">{k}</span>
            <span className="text-slate-400">←</span>
            <span className="font-semibold text-slate-700">{v}</span>
          </div>
        ))}
      </div>

      {error && (
        <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" /> {error}
        </div>
      )}

      <button
        onClick={runImport}
        disabled={loading}
        className="w-full bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-bold py-3 rounded-xl transition-colors flex items-center justify-center gap-2"
      >
        {loading ? (
          <><div className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" /> Importing…</>
        ) : (
          <>Import {preview?.total_rows} rows <ChevronRight className="w-4 h-4" /></>
        )}
      </button>
    </div>
  );

  const runImport = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.post('/importer/confirm', {
        upload_key: preview.upload_key,
        import_type: importType,
        mapping,
        skip_errors: true,
      });
      setResult(res.data);
      setStep(4);
    } catch (e) {
      setError(parseApiError(e, 'Import failed. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  // ── Step 4: Done ─────────────────────────────────────────────────────────
  const StepDone = () => (
    <div className="text-center space-y-4 py-4">
      <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto">
        <Check className="w-8 h-8 text-green-600" />
      </div>
      <h2 className="text-xl font-black text-slate-900">Import complete</h2>

      <div className="bg-slate-50 rounded-xl p-4 text-left space-y-2 text-sm max-w-sm mx-auto">
        <div className="flex justify-between">
          <span className="text-slate-500">Rows imported</span>
          <span className="font-bold text-green-700">{result?.rows_imported}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-slate-500">Skipped (duplicates)</span>
          <span className="font-semibold text-slate-600">{result?.rows_skipped}</span>
        </div>
        {result?.rows_failed > 0 && (
          <div className="flex justify-between">
            <span className="text-slate-500">Failed</span>
            <span className="font-semibold text-red-600">{result?.rows_failed}</span>
          </div>
        )}
      </div>

      {result?.errors?.length > 0 && (
        <details className="text-left max-w-sm mx-auto">
          <summary className="text-sm text-red-600 font-semibold cursor-pointer">
            {result.errors.length} row error(s) — click to view
          </summary>
          <ul className="mt-2 space-y-1">
            {result.errors.map((e, i) => (
              <li key={i} className="text-xs text-red-700 bg-red-50 px-3 py-1.5 rounded">{e}</li>
            ))}
          </ul>
        </details>
      )}

      {importType === 'csv_item_sales' && result?.rows_imported > 0 && (
        <p className="text-sm text-slate-600 bg-blue-50 border border-blue-100 rounded-xl p-3">
          Next: open <a href="/forecast" className="font-bold underline">Forecast</a> and click <strong>Update forecast</strong> to use these sales.
        </p>
      )}

      {importType === 'csv_sales' && result?.rows_imported >= 10 && (
        <p className="text-sm text-slate-500 bg-blue-50 border border-blue-100 rounded-xl p-3">
          💡 You have enough data to retrain your demand forecast model. Go to <strong>Predictions</strong> and click <strong>Retrain</strong>.
        </p>
      )}

      <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
        <button
          onClick={() => { setStep(0); setImportType(''); setFile(null); setPreview(null); setResult(null); setMapping({}); setError(''); }}
          className="px-6 py-2.5 border border-slate-200 text-slate-700 font-semibold rounded-xl hover:bg-slate-50 transition-colors text-sm"
        >
          Import another file
        </button>
        <button
          onClick={() => navigate('/store')}
          className="px-6 py-2.5 bg-orange-500 text-white font-bold rounded-xl hover:bg-orange-600 transition-colors text-sm"
        >
          Back to dashboard
        </button>
      </div>
    </div>
  );

  return (
    <div className="max-w-2xl mx-auto py-8 px-4">
      <div className="mb-6">
        <h1 className="text-2xl font-black text-slate-900">Import data</h1>
        <p className="text-slate-500 text-sm mt-1">Bring your existing restaurant data into FoodFlow AI in minutes.</p>
      </div>

      <StepBar current={step} />

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
        {step === 0 && <StepChooseType />}
        {step === 1 && <StepUpload />}
        {step === 2 && preview && <StepMapping />}
        {step === 3 && <StepReview />}
        {step === 4 && result && <StepDone />}
      </div>
    </div>
  );
}
