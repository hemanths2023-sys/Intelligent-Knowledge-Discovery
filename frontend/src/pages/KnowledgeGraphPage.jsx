import React, { useEffect, useRef, useState } from 'react';
import cytoscape from 'cytoscape';
import { Loader2, Maximize2, Network, RefreshCw, Search, ZoomIn, ZoomOut } from 'lucide-react';
import { api } from '../api/client';
import { useToast } from '../components/ToastContext';

const TYPE_COLORS = {
  ORGANIZATION: '#6366f1',
  PERSON: '#ec4899',
  LOCATION: '#10b981',
  DATE: '#f59e0b',
  METRIC: '#06b6d4',
  EVENT: '#f97316',
  CONCEPT: '#8b5cf6',
};

export default function KnowledgeGraphPage() {
  const containerRef = useRef(null);
  const cyRef = useRef(null);
  const [graphData, setGraphData] = useState({ nodes: [], edges: [], stats: {} });
  const [docs, setDocs] = useState([]);
  const [entityType, setEntityType] = useState('ALL');
  const [documentId, setDocumentId] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [selectedEntity, setSelectedEntity] = useState(null);
  const { addToast } = useToast();

  const fetchGraph = async () => {
    setLoading(true);
    try {
      const [gRes, dRes] = await Promise.all([
        api.getGraph({ entity_type: entityType, document_id: documentId || undefined, search }),
        api.listDocuments(),
      ]);
      setGraphData(gRes);
      setDocs(dRes.documents || []);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGraph();
  }, [entityType, documentId]);

  useEffect(() => {
    if (!containerRef.current) return;
    if (cyRef.current) {
      cyRef.current.destroy();
      cyRef.current = null;
    }

    if (!graphData.nodes?.length) return;

    const elements = [
      ...graphData.nodes.map((n) => ({
        data: {
          id: String(n.id),
          label: n.label,
          entityType: n.entity_type,
          color: TYPE_COLORS[n.entity_type] || '#64748b',
          size: Math.min(54, 24 + (n.degree || 1) * 4),
        },
      })),
      ...graphData.edges.map((e, i) => ({
        data: {
          id: `e_${e.id || i}`,
          source: String(e.source),
          target: String(e.target),
          label: e.relation_type,
        },
      })),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(label)',
            color: '#e2e8f0',
            'font-size': '11px',
            'text-valign': 'bottom',
            'text-margin-y': 5,
            'text-background-color': '#0f172a',
            'text-background-opacity': 0.75,
            'text-background-padding': '2px',
            width: 'data(size)',
            height: 'data(size)',
            'border-width': 2,
            'border-color': '#ffffff',
            'border-opacity': 0.35,
          },
        },
        {
          selector: 'node:selected',
          style: {
            'border-width': 4,
            'border-color': '#38bdf8',
            'border-opacity': 1,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 1.6,
            'line-color': '#64748b',
            'target-arrow-color': '#64748b',
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': '9px',
            color: '#94a3b8',
            'text-rotation': 'autorotate',
          },
        },
      ],
      layout: {
        name: 'cose',
        animate: false,
        nodeRepulsion: 6500,
        idealEdgeLength: 110,
      },
    });

    cy.on('tap', 'node', async (evt) => {
      const nodeId = Number(evt.target.id());
      try {
        const detail = await api.getEntityDetails(nodeId);
        setSelectedEntity(detail);
      } catch (err) {
        addToast(err.message, 'error');
      }
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [graphData]);

  const handleRebuild = async () => {
    try {
      await api.rebuildGraph();
      addToast('Knowledge graph rebuilt from database.', 'success');
      fetchGraph();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-4">
      {/* Filter Toolbar */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchGraph()}
              placeholder="Search entities..."
              className="pl-9 pr-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs"
            />
          </div>
          <select
            value={entityType}
            onChange={(e) => setEntityType(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs"
          >
            <option value="ALL">All Entity Types</option>
            {Object.keys(TYPE_COLORS).map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <select
            value={documentId}
            onChange={(e) => setDocumentId(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 text-xs"
          >
            <option value="">All Documents</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>{d.original_filename}</option>
            ))}
          </select>
          <button
            onClick={fetchGraph}
            className="px-3 py-1.5 rounded-xl bg-indigo-600 text-white text-xs font-medium"
          >
            Apply
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 1.2)}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Zoom In"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 0.8)}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Zoom Out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <button
            onClick={() => cyRef.current?.fit()}
            className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Fit Graph"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
          <button
            onClick={handleRebuild}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Rebuild
          </button>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 px-1 text-xs">
        {Object.entries(TYPE_COLORS).map(([type, color]) => (
          <span key={type} className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color }} />
            {type}
          </span>
        ))}
        <span className="ml-auto text-slate-500">
          Showing {graphData.nodes?.length || 0} nodes · {graphData.edges?.length || 0} edges
        </span>
      </div>

      {/* Graph + Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-950 relative h-[520px] overflow-hidden">
          {loading ? (
            <div className="h-full flex items-center justify-center text-slate-400 gap-2 text-sm">
              <Loader2 className="w-5 h-5 animate-spin" /> Loading knowledge graph...
            </div>
          ) : graphData.nodes?.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-400 text-sm p-6 text-center">
              <Network className="w-10 h-10 mb-2 opacity-50" />
              No graph entities found yet. Upload and analyze documents to construct the Knowledge Graph.
            </div>
          ) : (
            <div ref={containerRef} className="w-full h-full" />
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 h-[520px] overflow-y-auto">
          {!selectedEntity ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-sm text-slate-500 p-4">
              <Network className="w-8 h-8 mb-2 opacity-40" />
              Click any node in the graph to inspect its type, source documents, and connected relationships.
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <span
                  className="inline-block px-2 py-0.5 rounded-md text-[11px] font-semibold text-white mb-1.5"
                  style={{ backgroundColor: TYPE_COLORS[selectedEntity.entity_type] || '#64748b' }}
                >
                  {selectedEntity.entity_type}
                </span>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  {selectedEntity.label}
                </h3>
                {selectedEntity.description && (
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                    {selectedEntity.description}
                  </p>
                )}
              </div>

              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                  Source Documents ({selectedEntity.documents?.length || 0})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selectedEntity.documents?.map((d, i) => (
                    <span
                      key={i}
                      className="px-2 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs text-slate-700 dark:text-slate-200"
                    >
                      {d}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  Relationships ({selectedEntity.neighbors?.length || 0})
                </div>
                <div className="space-y-2">
                  {selectedEntity.neighbors?.map((nb, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-200 dark:border-slate-800 p-2.5 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-indigo-500">{nb.relation_type}</span>
                        <span className="text-[11px] text-slate-400">
                          {nb.document_name} (p.{nb.page_number})
                        </span>
                      </div>
                      <div className="font-medium text-slate-800 dark:text-slate-200">
                        {nb.direction === 'outgoing' ? '→ ' : '← '}
                        {nb.entity_name}
                      </div>
                      {nb.description && (
                        <p className="text-slate-500 dark:text-slate-400">{nb.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
