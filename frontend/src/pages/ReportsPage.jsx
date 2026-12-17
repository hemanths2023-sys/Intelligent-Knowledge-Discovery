import React, { useEffect, useState } from 'react';
import { Download, FileBarChart2, Loader2, Plus, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../components/ToastContext';

export default function ReportsPage() {
  const [reports, setReports] = useState([]);
  const [docs, setDocs] = useState([]);
  const [title, setTitle] = useState('Intelligent Knowledge Discovery & Fact Verification Report');
  const [includeAiSummary, setIncludeAiSummary] = useState(true);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();

  const loadData = async () => {
    setLoading(true);
    try {
      const [rRes, dRes] = await Promise.all([api.listReports(), api.listDocuments()]);
      setReports(rRes.reports || []);
      setDocs(dRes.documents || []);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const toggleDoc = (id) => {
    setSelectedDocIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    try {
      await api.generateReport({
        title: title.trim() || 'IKD Verification Report',
        document_ids: selectedDocIds.length ? selectedDocIds : null,
        include_ai_summary: includeAiSummary,
      });
      addToast('PDF report generated successfully.', 'success');
      await loadData();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.deleteReport(id);
      addToast('Report deleted.', 'success');
      await loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <form
        onSubmit={handleGenerate}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
      >
        <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
          <FileBarChart2 className="w-5 h-5 text-indigo-500" /> Generate Downloadable PDF Report
        </h2>

        <div className="space-y-2">
          <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Report Title</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm"
          />
        </div>

        {docs.length > 0 && (
          <div className="space-y-2">
            <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Filter Documents (leave all unchecked to include entire library)
            </label>
            <div className="flex flex-wrap gap-2">
              {docs.map((d) => (
                <button
                  type="button"
                  key={d.id}
                  onClick={() => toggleDoc(d.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs border transition ${
                    selectedDocIds.includes(d.id)
                      ? 'bg-indigo-600 border-indigo-600 text-white'
                      : 'bg-slate-50 dark:bg-slate-950 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {d.original_filename}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={includeAiSummary}
              onChange={(e) => setIncludeAiSummary(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Include AI-generated executive analysis summary (when Gemini key is active)
          </label>

          <button
            type="submit"
            disabled={generating}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-medium"
          >
            {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            {generating ? 'Generating PDF...' : 'Generate PDF Report'}
          </button>
        </div>
      </form>

      {/* Saved Reports */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
          Generated PDF Reports ({reports.length})
        </h3>

        {loading ? (
          <div className="flex items-center justify-center py-12 text-slate-500 gap-2 text-sm">
            <Loader2 className="w-5 h-5 animate-spin" /> Loading reports...
          </div>
        ) : reports.length === 0 ? (
          <div className="text-center py-10 text-sm text-slate-500">
            No PDF reports generated yet. Click <strong>Generate PDF Report</strong> above.
          </div>
        ) : (
          <div className="space-y-3">
            {reports.map((r) => (
              <div
                key={r.id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="font-semibold text-sm text-slate-900 dark:text-white">{r.title}</div>
                  <div className="text-xs text-slate-500">
                    File: {r.filename} · {r.document_ids?.length || 0} document(s)
                  </div>
                  {r.summary_text && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2 pt-1">
                      {r.summary_text}
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <a
                    href={api.reportDownloadUrl(r.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
                  >
                    <Download className="w-3.5 h-3.5" /> Download PDF
                  </a>
                  <button
                    onClick={() => handleDelete(r.id)}
                    className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-500 hover:text-rose-500"
                    title="Delete Report"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
