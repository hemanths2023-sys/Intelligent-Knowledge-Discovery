import React, { useEffect, useState } from 'react';
import { Bot, CheckCircle2, Cpu, FileText, Loader2, Play, Search } from 'lucide-react';
import { api } from '../api/client';
import DocumentPreviewModal from '../components/DocumentPreviewModal';
import { useToast } from '../components/ToastContext';

const AGENTS_LIST = [
  'Document Ingestion Agent',
  'Fact Extraction Agent',
  'Entity Recognition Agent',
  'Knowledge Graph Agent',
  'Fact Verification Agent',
  'Research Assistant Agent',
  'Report Generation Agent',
];

export default function AnalysisPage() {
  const [docs, setDocs] = useState([]);
  const [facts, setFacts] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState('');
  const [search, setSearch] = useState('');
  const [running, setRunning] = useState(false);
  const [lastRuns, setLastRuns] = useState([]);
  const [preview, setPreview] = useState(null);
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const [dRes, fRes] = await Promise.all([
        api.listDocuments(),
        api.listFacts({ document_id: selectedDoc || undefined, search }),
      ]);
      setDocs(dRes.documents || []);
      setFacts(fRes.facts || []);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedDoc]);

  const handleRunAll = async () => {
    setRunning(true);
    try {
      const res = await api.analyzeDocuments({
        document_ids: selectedDoc ? [Number(selectedDoc)] : null,
        run_verification: true,
      });
      setLastRuns(res.runs || []);
      addToast(
        `Analysis completed: ${res.totals?.facts || 0} facts, ${res.totals?.entities || 0} entities extracted.`,
        'success'
      );
      await loadData();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Orchestration Controls */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <Cpu className="w-5 h-5 text-indigo-500" /> Agentic AI Document Analysis Pipeline
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Coordinates ingestion, chunking, FAISS embeddings, fact/entity extraction, NetworkX graph building, and verification.
            </p>
          </div>
          <button
            onClick={handleRunAll}
            disabled={running || docs.length === 0}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium shrink-0"
          >
            {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            {running ? 'Running Agents...' : selectedDoc ? 'Analyze Selected Doc' : 'Analyze All Documents'}
          </button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
          {AGENTS_LIST.map((agent) => (
            <div
              key={agent}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 p-2.5 text-xs flex items-center gap-2"
            >
              <Bot className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
              <span className="font-medium text-slate-700 dark:text-slate-300 leading-tight">{agent}</span>
            </div>
          ))}
        </div>

        {lastRuns.length > 0 && (
          <div className="space-y-2 pt-2">
            {lastRuns.map((r) => (
              <div
                key={r.run_id}
                className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-3 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between font-semibold text-emerald-600 dark:text-emerald-400">
                  <span className="flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4" /> {r.document_name}
                  </span>
                  <span>{r.duration_ms} ms</span>
                </div>
                {r.steps?.map((s, idx) => (
                  <div key={idx} className="text-slate-600 dark:text-slate-300">
                    <strong>{s.agent}:</strong> {s.detail}
                  </div>
                ))}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Extracted Facts Explorer */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
            Extracted Facts &amp; Source References ({facts.length})
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedDoc}
              onChange={(e) => setSelectedDoc(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
            >
              <option value="">All Documents</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.original_filename}
                </option>
              ))}
            </select>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && loadData()}
                placeholder="Filter facts..."
                className="pl-8 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
              />
            </div>
            <button
              onClick={loadData}
              className="px-3 py-2 rounded-xl bg-slate-800 text-white text-xs font-medium"
            >
              Filter
            </button>
          </div>
        </div>

        {facts.length === 0 ? (
          <div className="text-center py-12 text-sm text-slate-500">
            No extracted facts yet. Run analysis on uploaded documents above.
          </div>
        ) : (
          <div className="space-y-2.5">
            {facts.map((f) => (
              <div
                key={f.id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 hover:border-indigo-500/40 transition space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded-md bg-indigo-500/10 text-indigo-500 font-semibold">
                      {f.subject || 'Entity'}
                    </span>
                    <span className="text-slate-400">·</span>
                    <span className="text-slate-600 dark:text-slate-300 font-medium">{f.attribute}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setPreview({ docId: f.document_id, page: f.page_number })}
                      className="inline-flex items-center gap-1 text-cyan-600 dark:text-cyan-400 hover:underline font-medium"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      {f.document_name} (p.{f.page_number})
                    </button>
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                      {Math.round(f.confidence * 100)}% · {f.extraction_method}
                    </span>
                  </div>
                </div>
                <p className="text-sm text-slate-800 dark:text-slate-100">{f.statement}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <DocumentPreviewModal
        docId={preview?.docId}
        initialPage={preview?.page}
        onClose={() => setPreview(null)}
      />
    </div>
  );
}
