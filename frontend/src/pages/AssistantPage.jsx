import React, { useEffect, useRef, useState } from 'react';
import {
  Bot,
  ChevronDown,
  ChevronUp,
  FileText,
  Loader2,
  Send,
  Trash2,
  User,
} from 'lucide-react';
import { api } from '../api/client';
import DocumentPreviewModal from '../components/DocumentPreviewModal';
import ExplainabilityPanel from '../components/ExplainabilityPanel';
import { useToast } from '../components/ToastContext';

const SUGGESTED_QUESTIONS = [
  'When was Helios Solar Corp established and where is it headquartered?',
  'Are there any conflicting statistics or dates across the uploaded documents?',
  'What battery efficiency or storage capacity figures are reported?',
];

export default function AssistantPage() {
  const [messages, setMessages] = useState([]);
  const [docs, setDocs] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState('');
  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);
  const [openXaiId, setOpenXaiId] = useState(null);
  const [preview, setPreview] = useState(null);
  const bottomRef = useRef(null);
  const { addToast } = useToast();

  const loadInitial = async () => {
    try {
      const [hRes, dRes] = await Promise.all([api.getChatHistory(), api.listDocuments()]);
      setMessages(hRes.messages || []);
      setDocs(dRes.documents || []);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadInitial();
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const handleAsk = async (qText) => {
    const q = (qText ?? question).trim();
    if (!q || sending) return;
    setQuestion('');
    setSending(true);

    const optimisticUser = {
      id: `temp_${Date.now()}`,
      role: 'user',
      content: q,
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await api.askAssistant(q, selectedDocId ? [Number(selectedDocId)] : null);
      if (res.reply) {
        setMessages((prev) => [...prev, res.reply]);
        setOpenXaiId(res.reply.id);
      }
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSending(false);
    }
  };

  const handleClear = async () => {
    try {
      await api.clearChatHistory();
      setMessages([]);
      addToast('Chat history cleared.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="max-w-5xl mx-auto flex flex-col h-[calc(100vh-8.5rem)] rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
      {/* Header Bar */}
      <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 bg-slate-50/70 dark:bg-slate-950/60">
        <div className="flex items-center gap-2">
          <Bot className="w-5 h-5 text-indigo-500" />
          <div>
            <div className="text-sm font-semibold text-slate-900 dark:text-white">
              Grounded RAG AI Research Assistant
            </div>
            <div className="text-[11px] text-slate-500">
              Answers strictly from uploaded documents with clickable page citations &amp; conflict awareness.
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={selectedDocId}
            onChange={(e) => setSelectedDocId(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
          >
            <option value="">Scope: All Documents</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.original_filename}
              </option>
            ))}
          </select>
          <button
            onClick={handleClear}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <Trash2 className="w-3.5 h-3.5" /> Clear
          </button>
        </div>
      </div>

      {/* Chat Stream */}
      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        {messages.length === 0 && (
          <div className="py-10 text-center space-y-4">
            <div className="w-12 h-12 mx-auto rounded-2xl bg-indigo-500/10 text-indigo-500 flex items-center justify-center">
              <Bot className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-white">
                Ask Research Questions Across Your Documents
              </h3>
              <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
                Every response includes retrieved evidence passages, source page citations, conflicting claim checks,
                and an Explainable AI reasoning trace.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2 pt-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  onClick={() => handleAsk(q)}
                  className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 hover:border-indigo-500 text-xs text-slate-700 dark:text-slate-200 text-left max-w-xs transition"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          const isXaiOpen = openXaiId === msg.id;

          return (
            <div key={msg.id} className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
              {!isUser && (
                <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div className={`max-w-3xl space-y-2 ${isUser ? 'items-end' : 'w-full'}`}>
                <div
                  className={`rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                    isUser
                      ? 'bg-indigo-600 text-white'
                      : 'bg-slate-100 dark:bg-slate-800/80 text-slate-900 dark:text-slate-100 border border-slate-200 dark:border-slate-700'
                  }`}
                >
                  {msg.content}
                </div>

                {!isUser && (
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {msg.verdict_status && (
                        <span
                          className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                            msg.verdict_status === 'grounded'
                              ? 'bg-emerald-500/10 text-emerald-500'
                              : msg.verdict_status === 'insufficient_evidence'
                              ? 'bg-amber-500/10 text-amber-500'
                              : 'bg-slate-500/10 text-slate-400'
                          }`}
                        >
                          {msg.verdict_status.replaceAll('_', ' ')}
                        </span>
                      )}

                      {msg.citations?.map((c, idx) => (
                        <button
                          key={idx}
                          onClick={() => setPreview({ docId: c.document_id, page: c.page_number })}
                          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 text-[11px] font-medium hover:bg-cyan-500/20"
                        >
                          <FileText className="w-3 h-3" />
                          {c.document_name}, p.{c.page_number}
                        </button>
                      ))}

                      <button
                        onClick={() => setOpenXaiId(isXaiOpen ? null : msg.id)}
                        className="ml-auto inline-flex items-center gap-1 text-xs text-indigo-500 hover:underline font-medium"
                      >
                        {isXaiOpen ? 'Hide XAI Trace' : 'Show XAI & Evidence'}
                        {isXaiOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>
                    </div>

                    {isXaiOpen && (
                      <ExplainabilityPanel
                        confidence={msg.confidence}
                        supporting={msg.supporting_evidence || []}
                        conflicting={msg.conflicting_evidence || []}
                        trace={msg.xai_trace || {}}
                        onOpenDocument={(docId, page) => setPreview({ docId, page })}
                      />
                    )}
                  </div>
                )}
              </div>

              {isUser && (
                <div className="w-8 h-8 rounded-xl bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          );
        })}

        {sending && (
          <div className="flex items-center gap-3 text-xs text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin text-indigo-500" />
            Retrieving passages, checking cross-document conflicts, and synthesizing grounded answer...
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleAsk();
        }}
        className="p-4 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2.5 bg-slate-50/70 dark:bg-slate-950/60"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question grounded in your uploaded documents..."
          className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <button
          type="submit"
          disabled={sending || !question.trim()}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium"
        >
          <Send className="w-4 h-4" />
          Ask
        </button>
      </form>

      <DocumentPreviewModal
        docId={preview?.docId}
        initialPage={preview?.page}
        onClose={() => setPreview(null)}
      />
    </div>
  );
}
