import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  FileCheck2,
  FileText,
  GitFork,
  Loader2,
  Network,
  RefreshCw,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { useToast } from '../components/ToastContext';

const PIE_COLORS = ['#6366f1', '#06b6d4', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6', '#64748b'];

function StatCard({ label, value, icon: Icon, accent }) {
  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-sm hover:border-indigo-500/40 transition">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
        <div className={`p-2 rounded-xl ${accent}`}>
          <Icon className="w-4 h-4" />
        </div>
      </div>
      <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{value}</div>
    </div>
  );
}

export default function DashboardPage({ onStatusRefresh }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadingSample, setLoadingSample] = useState(false);
  const { addToast } = useToast();

  const fetchSummary = async () => {
    setLoading(true);
    try {
      const res = await api.getDashboardSummary();
      setData(res);
      if (onStatusRefresh) onStatusRefresh();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  const handleLoadSample = async () => {
    setLoadingSample(true);
    try {
      const res = await api.loadSampleDataset(true);
      addToast(
        `Loaded ${res.loaded_documents?.length || 0} sample document(s) and completed multi-agent analysis.`,
        'success'
      );
      await fetchSummary();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoadingSample(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center py-24 text-slate-500 gap-2">
        <Loader2 className="w-5 h-5 animate-spin" /> Loading dashboard metrics...
      </div>
    );
  }

  const m = data?.metrics || {};
  const charts = data?.charts || {};
  const sys = data?.system_status || {};
  const activities = data?.recent_activities || [];

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-2xl border border-indigo-500/20 bg-gradient-to-r from-indigo-600/15 via-cyan-600/10 to-slate-900/5 dark:to-slate-900 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            Intelligent Knowledge Discovery &amp; Fact Verification
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1 max-w-2xl">
            Upload PDF, DOCX, or TXT collections to extract structured facts, map entity relationships into a
            Knowledge Graph, detect cross-document contradictions, and query with grounded citations.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            onClick={handleLoadSample}
            disabled={loadingSample}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-medium shadow-md shadow-indigo-600/20 transition"
          >
            {loadingSample ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {loadingSample ? 'Analyzing Sample Docs...' : 'Load & Analyze Sample Dataset'}
          </button>
          <Link
            to="/upload"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 hover:bg-slate-50 dark:hover:bg-slate-700 text-sm font-medium text-slate-700 dark:text-slate-200 transition"
          >
            <UploadCloud className="w-4 h-4" />
            Upload Files
          </Link>
          <button
            onClick={fetchSummary}
            className="p-2.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
            title="Refresh Dashboard"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <StatCard
          label="Documents Uploaded"
          value={m.total_documents ?? 0}
          icon={FileText}
          accent="bg-indigo-500/10 text-indigo-500"
        />
        <StatCard
          label="Processed Docs"
          value={m.processed_documents ?? 0}
          icon={FileCheck2}
          accent="bg-emerald-500/10 text-emerald-500"
        />
        <StatCard
          label="Extracted Facts"
          value={m.total_facts ?? 0}
          icon={CheckCircle2}
          accent="bg-cyan-500/10 text-cyan-500"
        />
        <StatCard
          label="KG Entities"
          value={m.total_entities ?? 0}
          icon={Network}
          accent="bg-violet-500/10 text-violet-500"
        />
        <StatCard
          label="Relationships"
          value={m.total_relationships ?? 0}
          icon={GitFork}
          accent="bg-sky-500/10 text-sky-500"
        />
        <StatCard
          label="Conflicting Claims"
          value={m.conflicting_claims ?? 0}
          icon={AlertTriangle}
          accent="bg-rose-500/10 text-rose-500"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Fact Verification Breakdown
          </h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.verification_breakdown || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#94a3b8' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '0.75rem',
                    color: '#f8fafc',
                  }}
                />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {(charts.verification_breakdown || []).map((entry, index) => (
                    <Cell
                      key={index}
                      fill={
                        entry.name === 'Supported'
                          ? '#10b981'
                          : entry.name === 'Contradicting'
                          ? '#f43f5e'
                          : '#f59e0b'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white mb-4">
            Entity Type Distribution
          </h3>
          {charts.entity_breakdown?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={charts.entity_breakdown}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={45}
                    outerRadius={78}
                    paddingAngle={3}
                  >
                    {charts.entity_breakdown.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '0.75rem',
                      color: '#f8fafc',
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">
              Analyze documents to visualize extracted entities.
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-indigo-500" /> System &amp; AI Services
          </h3>
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500 dark:text-slate-400">Gemini LLM</span>
              <span
                className={`font-semibold ${
                  sys.gemini_configured ? 'text-emerald-500' : 'text-amber-500'
                }`}
              >
                {sys.gemini_configured ? `Active (${sys.gemini_model})` : 'Key Not Set (Offline NLP)'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500 dark:text-slate-400">Embeddings</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                {sys.embeddings?.model || 'all-MiniLM-L6-v2'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500 dark:text-slate-400">Vector Store</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                FAISS ({sys.vector_store?.total_vectors ?? 0} chunks)
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500 dark:text-slate-400">Knowledge Graph</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                NetworkX ({sys.knowledge_graph?.total_nodes ?? 0}N / {sys.knowledge_graph?.total_edges ?? 0}E)
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5">
              <span className="text-slate-500 dark:text-slate-400">Big Data Engine</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">
                {sys.bigdata_pipeline?.active_engine || 'Concurrent Batch'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Analysis Activity */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <Database className="w-4 h-4 text-cyan-500" /> Recent Agentic Analysis History
          </h3>
          <Link to="/analysis" className="text-xs text-indigo-500 hover:underline font-medium">
            View Detailed Analysis →
          </Link>
        </div>

        {activities.length === 0 ? (
          <div className="text-center py-10 text-sm text-slate-500">
            No analysis runs recorded yet. Click <strong>Load &amp; Analyze Sample Dataset</strong> above or upload your own files.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400">
                  <th className="py-2.5 pr-4">Document</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Pipeline</th>
                  <th className="py-2.5 pr-4">Facts</th>
                  <th className="py-2.5 pr-4">Entities</th>
                  <th className="py-2.5 pr-4">Relations</th>
                  <th className="py-2.5 pr-4">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {activities.map((act) => (
                  <tr key={act.id} className="text-slate-700 dark:text-slate-300">
                    <td className="py-2.5 pr-4 font-medium text-slate-900 dark:text-white">
                      {act.document_name}
                    </td>
                    <td className="py-2.5 pr-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                          act.status === 'completed'
                            ? 'bg-emerald-500/10 text-emerald-500'
                            : act.status === 'failed'
                            ? 'bg-rose-500/10 text-rose-500'
                            : 'bg-amber-500/10 text-amber-500'
                        }`}
                      >
                        {act.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 uppercase text-[11px]">{act.pipeline_mode}</td>
                    <td className="py-2.5 pr-4">{act.facts_extracted}</td>
                    <td className="py-2.5 pr-4">{act.entities_extracted}</td>
                    <td className="py-2.5 pr-4">{act.relationships_extracted}</td>
                    <td className="py-2.5 pr-4">{act.duration_ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
