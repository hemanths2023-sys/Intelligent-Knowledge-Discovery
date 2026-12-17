import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileText,
  HelpCircle,
  Loader2,
  Play,
  Search,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../api/client';
import DocumentPreviewModal from '../components/DocumentPreviewModal';
import ExplainabilityPanel from '../components/ExplainabilityPanel';
import { useToast } from '../components/ToastContext';

const VERDICT_STYLE = {
  Supported: {
    badge: 'bg-emerald-500/10 text-emerald-500 border-emerald-500/30',
    icon: CheckCircle2,
  },
  Contradicting: {
    badge: 'bg-rose-500/10 text-rose-500 border-rose-500/30',
    icon: AlertTriangle,
  },
  'Insufficient Evidence': {
    badge: 'bg-amber-500/10 text-amber-500 border-amber-500/30',
    icon: HelpCircle,
  },
};

export default function VerificationPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [verdictFilter, setVerdictFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [customClaim, setCustomClaim] = useState('');
  const [checkingClaim, setCheckingClaim] = useState(false);
  const [expandedId, setExpandedId] = useState(null);
  const [preview, setPreview] = useState(null);
  const { addToast } = useToast();

  const fetchVerifications = async () => {
    setLoading(true);
    try {
      const res = await api.listVerifications({ verdict: verdictFilter, search });
      setItems(res.verifications || []);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchVerifications();
  }, [verdictFilter]);

  const handleRunVerification = async () => {
    setRunning(true);
    try {
      const res = await api.runVerification();
      setItems(res.verifications || []);
      addToast(
        `Verification complete: ${res.summary?.conflicts || 0} conflict(s), ${res.summary?.supported || 0} supported.`,
        'success'
      );
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleVerifyClaim = async (e) => {
    e.preventDefault();
    if (!customClaim.trim() || customClaim.trim().length < 5) {
      addToast('Enter a claim of at least 5 characters.', 'error');
      return;
    }
    setCheckingClaim(true);
    try {
      const res = await api.verifyCustomClaim(customClaim.trim());
      setCustomClaim('');
      if (res.verification) {
        setItems((prev) => [res.verification, ...prev]);
        setExpandedId(res.verification.id);
      }
      addToast(`Claim verdict: ${res.verification?.verdict}`, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setCheckingClaim(false);
    }
  };

  const counts = {
    Supported: items.filter((i) => i.verdict === 'Supported').length,
    Contradicting: items.filter((i) => i.verdict === 'Contradicting').length,
    'Insufficient Evidence': items.filter((i) => i.verdict === 'Insufficient Evidence').length,
  };

  return (
    <div className="space-y-6">
      {/* Custom Claim Verifier */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-indigo-500" /> Cross-Document Fact Verification Engine
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Compares claims across documents side-by-side without assuming either document is automatically right.
            </p>
          </div>
          <button
            onClick={handleRunVerification}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold"
          >
            {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            {running ? 'Comparing Claims...' : 'Run Cross-Document Verification'}
          </button>
        </div>

        <form onSubmit={handleVerifyClaim} className="flex flex-col sm:flex-row gap-2.5 pt-1">
          <input
            type="text"
            value={customClaim}
            onChange={(e) => setCustomClaim(e.target.value)}
            placeholder='Enter any claim to verify against uploaded documents (e.g., "Helios Solar Corp was founded in 2010")...'
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            type="submit"
            disabled={checkingClaim}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:opacity-60 text-white text-sm font-medium shrink-0"
          >
            {checkingClaim ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
            Verify Claim
          </button>
        </form>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {['ALL', 'Contradicting', 'Supported', 'Insufficient Evidence'].map((v) => (
            <button
              key={v}
              onClick={() => setVerdictFilter(v)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-medium border transition ${
                verdictFilter === v
                  ? 'bg-indigo-600 border-indigo-600 text-white'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
              }`}
            >
              {v} {v !== 'ALL' && verdictFilter === 'ALL' ? `(${counts[v] || 0})` : ''}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchVerifications()}
              placeholder="Search claims..."
              className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
            />
          </div>
          <button
            onClick={fetchVerifications}
            className="px-3 py-1.5 rounded-xl bg-slate-800 text-white text-xs font-medium"
          >
            Search
          </button>
        </div>
      </div>

      {/* Results List */}
      {loading ? (
        <div className="flex items-center justify-center py-16 text-slate-500 gap-2 text-sm">
          <Loader2 className="w-5 h-5 animate-spin" /> Loading verification results...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-12 text-center text-sm text-slate-500">
          No verification records found yet. Analyze multiple documents or verify a custom claim above.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const style = VERDICT_STYLE[item.verdict] || VERDICT_STYLE['Insufficient Evidence'];
            const VerdictIcon = style.icon;
            const isExpanded = expandedId === item.id;
            const pct = Math.round((item.confidence || 0) * 100);

            return (
              <div
                key={item.id}
                className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1.5 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${style.badge}`}
                      >
                        <VerdictIcon className="w-3.5 h-3.5" />
                        {item.verdict}
                      </span>
                      <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                        Confidence: {pct}%
                      </span>
                      {item.primary_document_name && (
                        <button
                          onClick={() =>
                            setPreview({ docId: item.primary_document_id, page: item.primary_page || 1 })
                          }
                          className="inline-flex items-center gap-1 text-xs text-cyan-600 dark:text-cyan-400 hover:underline"
                        >
                          <FileText className="w-3.5 h-3.5" />
                          {item.primary_document_name} (p.{item.primary_page || 1})
                        </button>
                      )}
                    </div>
                    <h3 className="text-sm sm:text-base font-semibold text-slate-900 dark:text-white">
                      {item.claim_text}
                    </h3>
                    <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300">
                      {item.explanation}
                    </p>
                  </div>

                  <button
                    onClick={() => setExpandedId(isExpanded ? null : item.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 shrink-0"
                  >
                    {isExpanded ? 'Hide XAI Trace' : 'Explain Result (XAI)'}
                    {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                </div>

                {/* Side-by-side comparison preview for Contradicting or multi-source claims */}
                {(item.supporting_evidence?.length > 0 || item.conflicting_evidence?.length > 0) && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-3 space-y-2">
                      <div className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                        Statement / Supporting Sources ({item.supporting_evidence?.length || 0})
                      </div>
                      {item.supporting_evidence?.length ? (
                        item.supporting_evidence.map((ev, i) => (
                          <div key={i} className="text-xs space-y-0.5">
                            <button
                              onClick={() => setPreview({ docId: ev.document_id, page: ev.page_number })}
                              className="font-semibold text-emerald-700 dark:text-emerald-300 hover:underline"
                            >
                              {ev.document_name} (p.{ev.page_number})
                            </button>
                            <p className="text-slate-700 dark:text-slate-300">{ev.statement}</p>
                          </div>
                        ))
                      ) : (
                        <div className="text-xs text-slate-500">No supporting passage recorded.</div>
                      )}
                    </div>

                    <div className="rounded-xl border border-rose-500/25 bg-rose-500/5 p-3 space-y-2">
                      <div className="text-xs font-semibold text-rose-600 dark:text-rose-400">
                        Conflicting Sources ({item.conflicting_evidence?.length || 0})
                      </div>
                      {item.conflicting_evidence?.length ? (
                        item.conflicting_evidence.map((ev, i) => (
                          <div key={i} className="text-xs space-y-0.5">
                            <button
                              onClick={() => setPreview({ docId: ev.document_id, page: ev.page_number })}
                              className="font-semibold text-rose-700 dark:text-rose-300 hover:underline"
                            >
                              {ev.document_name} (p.{ev.page_number})
                            </button>
                            <p className="text-slate-700 dark:text-slate-300">{ev.statement}</p>
                          </div>
                        ))
                      ) : (
                        <div className="text-xs text-slate-500">No conflicting statement detected.</div>
                      )}
                    </div>
                  </div>
                )}

                {isExpanded && (
                  <ExplainabilityPanel
                    methodology={item.methodology}
                    confidence={item.confidence}
                    explanation={item.explanation}
                    supporting={item.supporting_evidence}
                    conflicting={item.conflicting_evidence}
                    trace={item.trace}
                    onOpenDocument={(docId, page) => setPreview({ docId, page })}
                  />
                )}
              </div>
            );
          })}
        </div>
      )}

      <DocumentPreviewModal
        docId={preview?.docId}
        initialPage={preview?.page}
        onClose={() => setPreview(null)}
      />
    </div>
  );
}
