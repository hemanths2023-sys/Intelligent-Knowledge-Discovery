import React, { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { api } from './api/client';
import Sidebar from './components/Sidebar';
import Topbar from './components/Topbar';
import { ToastProvider } from './components/ToastContext';
import AnalysisPage from './pages/AnalysisPage';
import AssistantPage from './pages/AssistantPage';
import DashboardPage from './pages/DashboardPage';
import KnowledgeGraphPage from './pages/KnowledgeGraphPage';
import LibraryPage from './pages/LibraryPage';
import ReportsPage from './pages/ReportsPage';
import SettingsPage from './pages/SettingsPage';
import UploadPage from './pages/UploadPage';
import VerificationPage from './pages/VerificationPage';

const PAGE_TITLES = {
  '/': 'Research Dashboard',
  '/upload': 'Upload Documents',
  '/library': 'Document Library',
  '/analysis': 'Intelligent Document Analysis',
  '/graph': 'Knowledge Graph Explorer',
  '/verification': 'Fact Verification & Contradictions',
  '/assistant': 'AI Research Assistant',
  '/reports': 'Reports & Exports',
  '/settings': 'System Settings',
};

function AppShell() {
  const [dark, setDark] = useState(true);
  const [menuOpen, setMenuOpen] = useState(false);
  const [status, setStatus] = useState({ gemini_configured: false, gemini_model: 'gemini-2.5-flash' });
  const location = useLocation();

  const refreshStatus = async () => {
    try {
      const res = await api.getSettings();
      setStatus({
        gemini_configured: res.gemini_api_key_configured,
        gemini_model: res.gemini_model,
      });
    } catch {
      // Ignore transient startup error before backend responds
    }
  };

  useEffect(() => {
    const root = document.documentElement;
    if (dark) root.classList.add('dark');
    else root.classList.remove('dark');
  }, [dark]);

  useEffect(() => {
    refreshStatus();
  }, []);

  const title = PAGE_TITLES[location.pathname] || 'IKD Verify';

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} />
      <div className="flex-1 flex flex-col min-w-0">
        <Topbar
          title={title}
          dark={dark}
          onToggleTheme={() => setDark((d) => !d)}
          onOpenMenu={() => setMenuOpen(true)}
          geminiConfigured={status.gemini_configured}
          geminiModel={status.gemini_model}
        />
        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">
          <Routes>
            <Route path="/" element={<DashboardPage onStatusRefresh={refreshStatus} />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route path="/library" element={<LibraryPage />} />
            <Route path="/analysis" element={<AnalysisPage />} />
            <Route path="/graph" element={<KnowledgeGraphPage />} />
            <Route path="/verification" element={<VerificationPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage onSettingsChanged={refreshStatus} />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <AppShell />
      </BrowserRouter>
    </ToastProvider>
  );
}
