import React, { useEffect, useState } from 'react';
import { FileText, Loader2, X } from 'lucide-react';
import { api } from '../api/client';

export default function DocumentPreviewModal({ docId, initialPage = 1, onClose }) {
  const [doc, setDoc] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activePage, setActivePage] = useState(initialPage || 1);

  useEffect(() => {
    if (!docId) return;
    setLoading(true);
    setError('');
    api
      .getDocumentDetail(docId)
      .then((res) => {
        setDoc(res);
        setActivePage(initialPage || 1);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [docId, initialPage]);

  if (!docId) return null;

  const pageObj = doc?.pages?.find((p) => p.page_number === activePage) || doc?.pages?.[0];

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-4xl max-h-[88vh] bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileText className="w-5 h-5 text-indigo-500 shrink-0" />
            <div className="min-w-0">
              <h3 className="font-semibold text-slate-900 dark:text-white truncate">
                {doc ? doc.original_filename : 'Loading document...'}
              </h3>
              {doc && (
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {doc.file_type.toUpperCase()} · {doc.page_count} page(s) · {doc.fact_count} extracted facts
                </p>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {loading ? (
            <div className="flex items-center justify-center py-16 text-slate-500 gap-2">
              <Loader2 className="w-5 h-5 animate-spin" /> Loading document content...
            </div>
          ) : error ? (
            <div className="text-rose-500 text-sm">{error}</div>
          ) : (
            <>
              {doc.summary && (
                <div className="rounded-xl bg-indigo-500/5 border border-indigo-500/20 p-3.5 text-sm text-slate-700 dark:text-slate-200">
                  <div className="text-xs font-semibold uppercase tracking-wider text-indigo-500 mb-1">
                    Document Summary
                  </div>
                  {doc.summary}
                </div>
              )}

              {doc.pages?.length > 1 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs text-slate-500 mr-1">Pages:</span>
                  {doc.pages.map((p) => (
                    <button
                      key={p.page_number}
                      onClick={() => setActivePage(p.page_number)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-medium transition ${
                        activePage === p.page_number
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                      }`}
                    >
                      Page {p.page_number}
                    </button>
                  ))}
                </div>
              )}

              <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-4 text-sm text-slate-800 dark:text-slate-200 whitespace-pre-wrap leading-relaxed font-mono">
                {pageObj?.text || doc.extracted_text || 'No extracted text available.'}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
