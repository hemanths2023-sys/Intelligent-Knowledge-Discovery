import React, { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, Loader2, Save, Sparkles, Wifi } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../components/ToastContext';

export default function SettingsPage({ onSettingsChanged }) {
  const [data, setData] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [model, setModel] = useState('gemini-2.5-flash');
  const [chunkSize, setChunkSize] = useState(750);
  const [chunkOverlap, setChunkOverlap] = useState(150);
  const [maxUploadMb, setMaxUploadMb] = useState(25);
  const [sparkEnabled, setSparkEnabled] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const { addToast } = useToast();

  const loadSettings = async () => {
    try {
      const res = await api.getSettings();
      setData(res);
      setModel(res.gemini_model || 'gemini-2.5-flash');
      setChunkSize(res.chunk_size || 750);
      setChunkOverlap(res.chunk_overlap || 150);
      setMaxUploadMb(res.max_upload_size_mb || 25);
      setSparkEnabled(Boolean(res.bigdata_pipeline?.spark_enabled));
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        gemini_model: model,
        chunk_size: Number(chunkSize),
        chunk_overlap: Number(chunkOverlap),
        max_upload_size_mb: Number(maxUploadMb),
        spark_enabled: sparkEnabled,
      };
      if (apiKey.trim()) payload.gemini_api_key = apiKey.trim();

      const res = await api.updateSettings(payload);
      setData(res.settings);
      setApiKey('');
      addToast('Settings saved securely to backend .env.', 'success');
      if (onSettingsChanged) onSettingsChanged();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleTestGemini = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testGeminiConnection();
      setTestResult(res);
      addToast(res.message, res.connected ? 'success' : 'error');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <form
        onSubmit={handleSave}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-indigo-500" /> Google Gemini &amp; Pipeline Settings
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              API keys are stored exclusively in the backend <code>.env</code> file and never exposed to frontend JavaScript.
            </p>
          </div>
          <button
            type="button"
            onClick={handleTestGemini}
            disabled={testing}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {testing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wifi className="w-3.5 h-3.5 text-cyan-500" />}
            Test Gemini Connection
          </button>
        </div>

        {testResult && (
          <div
            className={`rounded-xl p-3 text-xs border ${
              testResult.connected
                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-500'
                : 'bg-rose-500/10 border-rose-500/30 text-rose-400'
            }`}
          >
            <strong>{testResult.connected ? 'Connected:' : 'Not Connected:'}</strong> {testResult.message}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Google Gemini API Key{' '}
              {data?.gemini_api_key_configured ? (
                <span className="text-emerald-500">({data.gemini_api_key_masked} saved)</span>
              ) : (
                <span className="text-amber-500">(Not configured)</span>
              )}
            </label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="Enter new GEMINI_API_KEY to set/replace..."
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Preferred Gemini Model
            </label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
            >
              {(data?.available_models || ['gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-1.5-flash']).map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Chunk Size (characters)
            </label>
            <input
              type="number"
              min={200}
              max={3000}
              value={chunkSize}
              onChange={(e) => setChunkSize(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Chunk Overlap (characters)
            </label>
            <input
              type="number"
              min={0}
              max={800}
              value={chunkOverlap}
              onChange={(e) => setChunkOverlap(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Max Upload Size (MB)
            </label>
            <input
              type="number"
              min={1}
              max={200}
              value={maxUploadMb}
              onChange={(e) => setMaxUploadMb(e.target.value)}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
            />
          </div>

          <div className="flex items-center pt-5">
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={sparkEnabled}
                onChange={(e) => setSparkEnabled(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600"
              />
              Enable Apache Spark (PySpark) Extension{' '}
              <span className="text-slate-400">
                ({data?.bigdata_pipeline?.pyspark_installed ? 'PySpark installed' : 'optional extension'})
              </span>
            </label>
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-medium"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Configuration
          </button>
        </div>
      </form>

      {/* Diagnostics */}
      {data && (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-cyan-500" /> Active Backend Diagnostics
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3 border border-slate-200 dark:border-slate-800">
              <div className="text-slate-500">Vector Store</div>
              <div className="font-semibold mt-1 text-slate-900 dark:text-white">
                {data.vector_store?.engine}
              </div>
              <div className="text-slate-500 mt-0.5">
                {data.vector_store?.total_vectors} vectors · {data.vector_store?.dimension} dims
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3 border border-slate-200 dark:border-slate-800">
              <div className="text-slate-500">Knowledge Graph</div>
              <div className="font-semibold mt-1 text-slate-900 dark:text-white">
                {data.knowledge_graph?.engine}
              </div>
              <div className="text-slate-500 mt-0.5">
                {data.knowledge_graph?.total_nodes} nodes · {data.knowledge_graph?.total_edges} edges
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3 border border-slate-200 dark:border-slate-800">
              <div className="text-slate-500">Embedding Model</div>
              <div className="font-semibold mt-1 text-slate-900 dark:text-white">
                {data.embedding_model}
              </div>
              <div className="text-emerald-500 mt-0.5 inline-flex items-center gap-1">
                <CheckCircle2 className="w-3 h-3" /> Local CPU/GPU Ready
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
