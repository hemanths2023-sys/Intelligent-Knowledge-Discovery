import React, { useEffect, useState } from 'react';
import { Eye, FileText, Loader2, Play, Search, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import DocumentPreviewModal from '../components/DocumentPreviewModal';
import { useToast } from '../components/ToastContext';

export default function LibraryPage() {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [fileType, setFileType] = useState('ALL');
  const [previewDocId, setPreviewDocId] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const { addToast } = useToast();

  const loadDocs = async () => {
    setLoading(true);
    try {
      const res = await api.listDocuments({ search, file_type: fileType });
      setDocs(res.documents || []);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocs();
  }, [fileType]);

  const handleAnalyzeOne = async (docId) => {
    setBusyId(docId);
    try {
      await api.analyzeDocuments({ document_ids: [docId], run_verification: true });
      addToast('Document analyzed and Knowledge Graph updated.', 'success');
      await loadDocs();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (doc) => {
    if (!window.confirm(`Delete "${doc.original_filename}" and its extracted facts & vectors?`)) return;
    setBusyId(doc.id);
    try {
      await api.deleteDocument(doc.id);
      addToast(`Deleted "${doc.original_filename}".`, 'success');
      await loadDocs();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 flex-1 min-w-[240px] max-w-md">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadDocs()}
              placeholder="Search filenames or extracted text..."
              className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <button
            onClick={loadDocs}
            className="px-3.5 py-2 rounded-xl bg-slate-800 dark:bg-slate-700 text-white text-sm font-medium"
          >
            Search
          </button>
        </div>

        <div className="flex items-center gap-2">
          {['ALL', 'pdf', 'docx', 'txt'].map((t) => (
            <button
              key={t}
              onClick={() => setFileType(t)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium uppercase transition ${
                fileType === t
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-16 text-slate-500 gap-2 text-sm">
            <Loader2 className="w-5 h-5 animate-spin" /> Loading document library...
          </div>
        ) : docs.length === 0 ? (
          <div className="text-center py-16 text-sm text-slate-500">
            No documents found. Upload files or load the sample dataset from the Dashboard.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-950/60 border-b border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="py-3 px-4">Document</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Pages</th>
                  <th className="py-3 px-4">Chunks</th>
                  <th className="py-3 px-4">Facts</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2.5">
                        <FileText className="w-4 h-4 text-indigo-500 shrink-0" />
                        <div>
                          <div className="font-medium text-slate-900 dark:text-white">
                            {doc.original_filename}
                          </div>
                          <div className="text-xs text-slate-500">
                            {(doc.file_size / 1024).toFixed(1)} KB · {doc.char_count.toLocaleString()} chars
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 uppercase text-xs font-semibold">{doc.file_type}</td>
                    <td className="py-3 px-4 text-xs">{doc.page_count}</td>
                    <td className="py-3 px-4 text-xs">{doc.chunk_count}</td>
                    <td className="py-3 px-4 text-xs font-medium">{doc.fact_count}</td>
                    <td className="py-3 px-4">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                          doc.status === 'completed'
                            ? 'bg-emerald-500/10 text-emerald-500'
                            : doc.status === 'failed'
                            ? 'bg-rose-500/10 text-rose-500'
                            : 'bg-amber-500/10 text-amber-500'
                        }`}
                      >
                        {doc.status}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => setPreviewDocId(doc.id)}
                          className="p-2 rounded-lg text-slate-500 hover:text-indigo-500 hover:bg-indigo-500/10"
                          title="Preview Extracted Text"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleAnalyzeOne(doc.id)}
                          disabled={busyId === doc.id}
                          className="p-2 rounded-lg text-slate-500 hover:text-emerald-500 hover:bg-emerald-500/10 disabled:opacity-50"
                          title="Run / Re-run Agentic Analysis"
                        >
                          {busyId === doc.id ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <Play className="w-4 h-4" />
                          )}
                        </button>
                        <button
                          onClick={() => handleDelete(doc)}
                          disabled={busyId === doc.id}
                          className="p-2 rounded-lg text-slate-500 hover:text-rose-500 hover:bg-rose-500/10 disabled:opacity-50"
                          title="Delete Document"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <DocumentPreviewModal docId={previewDocId} onClose={() => setPreviewDocId(null)} />
    </div>
  );
}
