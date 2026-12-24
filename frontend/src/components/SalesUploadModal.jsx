import React, { useState, useRef } from 'react';
import { uploadSalesFile, parseApiError } from '../api/api';

const TEMPLATE_ROWS = [
  '2026-10-01,lunch,150,Grilled Chicken,FALSE,FALSE,clear,82.5,39,22.5,4.0,1.8,1.2',
  '2026-10-02,dinner,120,Beef Brisket,FALSE,TRUE,cloudy,72,36,24,3.5,1.6,1.0',
  '2026-10-03,breakfast,80,Pancakes,FALSE,FALSE,clear,28,12,20,1.2,0.5,0.8',
];

const TEMPLATE_HEADER =
  'date,meal_type,actual_count,menu_item,is_holiday,has_event,weather,' +
  'main_prepared_lbs,side_prepared_lbs,starch_prepared_lbs,' +
  'main_wasted_lbs,side_wasted_lbs,starch_wasted_lbs';

function downloadTemplate() {
  const csv = [TEMPLATE_HEADER, ...TEMPLATE_ROWS].join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'foodsavo_sales_template.csv';
  a.click();
  URL.revokeObjectURL(url);
}

export default function SalesUploadModal({ onClose, onSuccess }) {
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const fileRef = useRef();

  const handleFile = (f) => {
    if (!f) return;
    const ext = f.name.split('.').pop().toLowerCase();
    if (!['csv', 'xlsx', 'xls'].includes(ext)) {
      setError('Only .csv or .xlsx files are supported.');
      return;
    }
    setFile(f);
    setError('');
    setResult(null);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    handleFile(f);
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const res = await uploadSalesFile(file);
      setResult(res.data);
      if (res.data.rows_saved > 0 && onSuccess) onSuccess(res.data);
    } catch (err) {
      setError(parseApiError(err, 'Upload failed. Please check your file and try again.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-5 border-b border-stone-100">
          <div className="flex items-center gap-3">
            <span className="text-2xl">📂</span>
            <div>
              <h2 className="font-black text-stone-900 text-lg">Upload Sales Data</h2>
              <p className="text-stone-400 text-sm">Import historical meal records to improve predictions</p>
            </div>
          </div>
          <button onClick={onClose} className="text-stone-400 hover:text-stone-700 text-2xl leading-none">×</button>
        </div>

        <div className="px-6 py-5 space-y-5">

          {/* Required fields info */}
          <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
            <p className="text-sm font-black text-blue-800 mb-2">📋 Required Columns</p>
            <div className="flex flex-wrap gap-2 mb-3">
              {[
                { col: 'date', note: 'YYYY-MM-DD' },
                { col: 'meal_type', note: 'breakfast / lunch / dinner' },
                { col: 'actual_count', note: 'meals served (integer)' },
              ].map(({ col, note }) => (
                <div key={col} className="bg-white border border-blue-200 rounded-lg px-3 py-1.5">
                  <span className="font-black text-blue-700 text-xs">{col}</span>
                  <span className="text-blue-400 text-xs ml-1">— {note}</span>
                </div>
              ))}
            </div>
            <p className="text-xs font-black text-blue-700 mb-1.5">Optional Columns</p>
            <p className="text-xs text-blue-600 leading-relaxed">
              <span className="font-semibold">menu_item</span> · <span className="font-semibold">is_holiday</span> (TRUE/FALSE) · <span className="font-semibold">has_event</span> (TRUE/FALSE) · <span className="font-semibold">weather</span> (clear/cloudy/rainy) · <span className="font-semibold">main_prepared_lbs</span> · <span className="font-semibold">side_prepared_lbs</span> · <span className="font-semibold">starch_prepared_lbs</span> · <span className="font-semibold">main_wasted_lbs</span> · <span className="font-semibold">side_wasted_lbs</span> · <span className="font-semibold">starch_wasted_lbs</span> · <span className="font-semibold">location_id</span>
            </p>
          </div>

          {/* Template download */}
          <button
            onClick={downloadTemplate}
            className="w-full flex items-center justify-center gap-2 border-2 border-dashed border-stone-300 hover:border-brand-400 text-stone-600 hover:text-brand-600 font-semibold py-3 rounded-xl transition-colors text-sm"
          >
            ⬇️ Download CSV Template
          </button>

          {/* Drop zone */}
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileRef.current?.click()}
            className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
              dragging
                ? 'border-brand-400 bg-brand-50'
                : file
                ? 'border-green-400 bg-green-50'
                : 'border-stone-300 hover:border-brand-300 hover:bg-stone-50'
            }`}
          >
            <input
              ref={fileRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => handleFile(e.target.files[0])}
            />
            {file ? (
              <div>
                <span className="text-3xl block mb-2">✅</span>
                <p className="font-bold text-green-700 text-sm">{file.name}</p>
                <p className="text-green-500 text-xs mt-1">{(file.size / 1024).toFixed(1)} KB · Click to change</p>
              </div>
            ) : (
              <div>
                <span className="text-4xl block mb-3 text-stone-300">📁</span>
                <p className="font-semibold text-stone-500 text-sm">Drop your CSV or Excel file here</p>
                <p className="text-stone-400 text-xs mt-1">or click to browse</p>
              </div>
            )}
          </div>

          {/* Error */}
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-sm text-red-700">
              ⚠️ {error}
            </div>
          )}

          {/* Result */}
          {result && (
            <div className={`rounded-xl p-4 border ${result.rows_saved > 0 ? 'bg-green-50 border-green-200' : 'bg-yellow-50 border-yellow-200'}`}>
              <p className={`font-black text-sm mb-2 ${result.rows_saved > 0 ? 'text-green-800' : 'text-yellow-800'}`}>
                {result.rows_saved > 0 ? '✅ Import Complete' : '⚠️ Import Finished'}
              </p>
              <div className="flex gap-4 mb-2">
                <div className="text-center">
                  <p className="text-xl font-black text-green-700">{result.rows_saved}</p>
                  <p className="text-xs text-stone-500">Saved</p>
                </div>
                <div className="text-center">
                  <p className="text-xl font-black text-stone-500">{result.rows_skipped}</p>
                  <p className="text-xs text-stone-500">Skipped</p>
                </div>
                <div className="text-center">
                  <p className="text-xl font-black text-stone-400">{result.rows_parsed}</p>
                  <p className="text-xs text-stone-500">Total rows</p>
                </div>
              </div>
              <p className="text-xs text-stone-600">{result.message}</p>
              {result.errors && result.errors.length > 0 && (
                <details className="mt-2">
                  <summary className="text-xs text-red-600 cursor-pointer font-semibold">
                    {result.errors.length} row error(s)
                  </summary>
                  <ul className="mt-1 space-y-0.5">
                    {result.errors.map((e, i) => (
                      <li key={i} className="text-xs text-red-500">{e}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          )}

          {/* Actions */}
          <div className="flex gap-3">
            <button
              onClick={onClose}
              className="flex-1 border-2 border-stone-200 text-stone-700 font-semibold py-3 rounded-xl hover:bg-stone-50 transition-colors text-sm"
            >
              {result ? 'Close' : 'Cancel'}
            </button>
            {!result && (
              <button
                onClick={handleUpload}
                disabled={!file || loading}
                className="flex-1 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-black py-3 rounded-xl transition-colors text-sm"
              >
                {loading ? '⏳ Uploading…' : '🚀 Import Data'}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
