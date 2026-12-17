import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, FileText, Loader2, Sparkles, Trash2, UploadCloud } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../components/ToastContext';

const ACCEPTED = ['.pdf', '.docx', '.txt'];

export default function UploadPage() {
  const [files, setFiles] = useState([]);
  const [dragOver, setDragOver] = useState(false);
  const [autoAnalyze, setAutoAnalyze] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState(null);
  const inputRef = useRef(null);
  const { addToast } = useToast();
  const navigate = useNavigate();

  const addFiles = (incoming) => {
    const valid = [];
    for (const f of Array.from(incoming)) {
      const ext = f.name.slice(f.name.lastIndexOf('.')).toLowerCase();
      if (!ACCEPTED.includes(ext)) {
        addToast(`Unsupported file "${f.name}". Allowed: PDF, DOCX, TXT.`, 'error');
        continue;
      }
      valid.push(f);
    }
    setFiles((prev) => [...prev, ...valid]);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    if (e.dataTransfer?.files?.length) addFiles(e.dataTransfer.files);
  };

  const handleUpload = async () => {
    if (!files.length) return;
    setUploading(true);
    setResult(null);
    try {
      const res = await api.uploadDocuments(files, autoAnalyze);
      setResult(res);
      setFiles([]);
      addToast(
        `Uploaded ${res.uploaded?.length || 0} file(s)${autoAnalyze ? ' and ran Agentic analysis' : ''}.`,
        'success'
      );
      if (res.errors?.length) {
        res.errors.forEach((er) => addToast(`${er.filename}: ${er.error}`, 'error'));
      }
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition ${
          dragOver
            ? 'border-indigo-500 bg-indigo-500/10'
            : 'border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:border-indigo-400'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt"
          className="hidden"
          onChange={(e) => {
            if (e.target.files?.length) addFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <div className="w-14 h-14 mx-auto rounded-2xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center mb-4">
          <UploadCloud className="w-7 h-7" />
        </div>
        <h2 className="text-base font-semibold text-slate-900 dark:text-white">
          Drag &amp; drop PDF, DOCX, or TXT files here
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Or click to browse multiple documents (max 25 MB per file)
        </p>
      </div>

      {files.length > 0 && (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
              Queued Files ({files.length})
            </h3>
            <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={autoAnalyze}
                onChange={(e) => setAutoAnalyze(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              Run full Agentic AI pipeline automatically after upload
            </label>
          </div>

          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {files.map((file, idx) => (
              <div key={idx} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                <div className="flex items-center gap-2.5 min-w-0">
                  <FileText className="w-4 h-4 text-indigo-500 shrink-0" />
                  <span className="truncate font-medium text-slate-800 dark:text-slate-200">
                    {file.name}
                  </span>
                  <span className="text-xs text-slate-400 shrink-0">
                    {(file.size / 1024).toFixed(1)} KB
                  </span>
                </div>
                <button
                  onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-3">
            <button
              onClick={() => setFiles([])}
              className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-sm text-slate-600 dark:text-slate-300"
            >
              Clear Queue
            </button>
            <button
              onClick={handleUpload}
              disabled={uploading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-medium shadow-md shadow-indigo-600/20"
            >
              {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {uploading ? 'Uploading & Processing...' : `Upload ${files.length} Document(s)`}
            </button>
          </div>
        </div>
      )}

      {result && (
        <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
              <CheckCircle2 className="w-5 h-5" />
              Upload Complete ({result.uploaded?.length || 0} document(s))
            </div>
            <button
              onClick={() => navigate('/library')}
              className="text-xs font-semibold text-indigo-500 hover:underline"
            >
              Open Document Library →
            </button>
          </div>

          {result.analysis?.runs?.map((run) => (
            <div
              key={run.run_id}
              className="rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-4 space-y-2"
            >
              <div className="flex items-center justify-between text-sm font-medium">
                <span>{run.document_name}</span>
                <span className="text-xs text-slate-500">{run.duration_ms} ms</span>
              </div>
              <div className="space-y-1.5">
                {run.steps?.map((st, idx) => (
                  <div key={idx} className="text-xs flex items-start gap-2 text-slate-600 dark:text-slate-300">
                    <span className="px-1.5 py-0.5 rounded bg-indigo-500/10 text-indigo-500 font-medium shrink-0">
                      {st.agent}
                    </span>
                    <span>{st.detail}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
