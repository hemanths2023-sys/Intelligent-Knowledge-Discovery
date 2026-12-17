import React from 'react';
import { AlertTriangle, CheckCircle2, FileText, Info, ShieldCheck } from 'lucide-react';

export default function ExplainabilityPanel({
  title = 'Explainable AI (XAI) Evidence Trace',
  methodology,
  confidence,
  explanation,
  supporting = [],
  conflicting = [],
  trace = {},
  onOpenDocument,
}) {
  const pct = Math.round((confidence || 0) * 100);

  return (
    <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/70 p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
          <ShieldCheck className="w-4 h-4 text-indigo-500" />
          {title}
        </div>
        {confidence !== undefined && (
          <div className="flex items-center gap-2 text-xs">
            <span className="text-slate-500 dark:text-slate-400">Confidence:</span>
            <div className="w-24 h-2 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden">
              <div
                className={`h-full rounded-full ${
                  pct >= 75 ? 'bg-emerald-500' : pct >= 45 ? 'bg-amber-500' : 'bg-rose-500'
                }`}
                style={{ width: `${pct}%` }}
              />
            </div>
            <span className="font-semibold text-slate-700 dark:text-slate-200">{pct}%</span>
          </div>
        )}
      </div>

      {methodology && (
        <div className="text-xs text-slate-600 dark:text-slate-400">
          <span className="font-semibold text-slate-700 dark:text-slate-300">Methodology:</span> {methodology}
        </div>
      )}

      {explanation && (
        <div className="text-sm text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 rounded-lg p-3">
          {explanation}
        </div>
      )}

      {trace?.reasoning_summary && (
        <div className="text-xs text-slate-600 dark:text-slate-300 bg-indigo-500/5 border border-indigo-500/20 rounded-lg p-2.5">
          <span className="font-semibold text-indigo-600 dark:text-indigo-400">Evidence Summary: </span>
          {trace.reasoning_summary}
        </div>
      )}

      {Array.isArray(trace?.steps) && trace.steps.length > 0 && (
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5 flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5" /> Verification &amp; Retrieval Steps
          </div>
          <ol className="space-y-1 text-xs text-slate-600 dark:text-slate-300 list-decimal list-inside">
            {trace.steps.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>
        </div>
      )}

      {supporting.length > 0 && (
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 mb-2 flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5" /> Supporting / Retrieved Evidence ({supporting.length})
          </div>
          <div className="space-y-2">
            {supporting.map((item, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5 text-xs space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenDocument && item.document_id && onOpenDocument(item.document_id, item.page_number)}
                    className="inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-300 hover:underline"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    {item.document_name} · Page {item.page_number}
                  </button>
                  {(item.similarity !== undefined || item.score !== undefined) && (
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">
                      Similarity: {item.similarity ?? item.score}
                    </span>
                  )}
                </div>
                <p className="text-slate-700 dark:text-slate-300 leading-relaxed">
                  {item.statement || item.excerpt}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {conflicting.length > 0 && (
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400 mb-2 flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" /> Conflicting Evidence ({conflicting.length})
          </div>
          <div className="space-y-2">
            {conflicting.map((item, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-rose-500/30 bg-rose-500/5 p-2.5 text-xs space-y-1"
              >
                {item.claim ? (
                  <>
                    <div className="font-semibold text-rose-700 dark:text-rose-300">{item.claim}</div>
                    <p className="text-slate-700 dark:text-slate-300">{item.explanation}</p>
                  </>
                ) : (
                  <>
                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenDocument && item.document_id && onOpenDocument(item.document_id, item.page_number)}
                        className="inline-flex items-center gap-1 font-semibold text-rose-700 dark:text-rose-300 hover:underline"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        {item.document_name} · Page {item.page_number}
                      </button>
                      {item.similarity !== undefined && (
                        <span className="text-[11px] text-slate-500">Similarity: {item.similarity}</span>
                      )}
                    </div>
                    <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{item.statement}</p>
                  </>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
