import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowUpRight,
  BarChart3,
  FileSearch,
  Globe,
  Menu,
  MessageSquareText,
  Moon,
  Settings,
  Sparkles,
  Sun,
  TrendingUp,
  X,
} from 'lucide-react';
import { api } from './api';
import type { HealthResponse, NavTab } from './types';
import { OverviewPage } from './pages/OverviewPage';
import { PromptsPage } from './pages/PromptsPage';
import { CitationsPage } from './pages/CitationsPage';
import { RanksPage } from './pages/RanksPage';
import { ContentGapPage } from './pages/ContentGapPage';
import { SettingsPage } from './pages/SettingsPage';

const COMMUNITY_URL = 'https://ai-commerce-community.up.railway.app';

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'GEO Overview', icon: BarChart3 },
  { id: 'prompts', label: 'Prompt Explorer', icon: MessageSquareText },
  { id: 'citations', label: 'Citation Sources', icon: Globe },
  { id: 'ranks', label: 'SERP Rank Tracker', icon: TrendingUp },
  { id: 'content', label: 'Content Gap Intel', icon: FileSearch },
  { id: 'settings', label: 'Settings & Connect', icon: Settings },
];

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [prefillCompUrl, setPrefillCompUrl] = useState<string | null>(null);
  const [promptsInitialGap, setPromptsInitialGap] = useState<string>('all');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const saved = localStorage.getItem('open-geo-seo-theme') || localStorage.getItem('free-geo-seo-theme');
    return saved === 'light' ? 'light' : 'dark';
  });

  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'light') {
      root.classList.remove('dark');
      root.classList.add('light');
    } else {
      root.classList.remove('light');
      root.classList.add('dark');
    }
    localStorage.setItem('open-geo-seo-theme', theme);
  }, [theme]);

  const refreshHealth = useCallback(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  const handleNavigate = (tab: NavTab, opts?: { gapStatus?: string }) => {
    if (tab === 'prompts') {
      setPromptsInitialGap(opts?.gapStatus ?? 'all');
    }
    setActiveTab(tab);
    setMobileMenuOpen(false);
  };

  const handleAnalyzeFromCitations = (url: string) => {
    setPrefillCompUrl(url);
    setActiveTab('content');
    setMobileMenuOpen(false);
  };

  const isDemo = !health || health.mode === 'demo';
  const toggleTheme = () => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));

  const sidebarContent = (
    <div className="flex flex-col justify-between h-full">
      <div>
        {/* AI Commerce Brand Header */}
        <div className="px-4 py-4 border-b border-[var(--border-subtle)] flex items-start justify-between gap-2">
          <div className="flex items-start gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/25 ring-1 ring-white/15 flex items-center justify-center text-white shrink-0 mt-0.5">
              <Sparkles className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-[11px] font-bold tracking-[0.14em] uppercase text-violet-600 dark:text-violet-300 leading-none">
                AI COMMERCE
              </div>
              <div className="text-sm font-semibold leading-tight truncate mt-1">Open GEO/SEO</div>
              <span className="mt-1.5 inline-flex items-center px-1.5 py-0.5 rounded text-[9px] font-semibold tracking-wider uppercase bg-violet-500/15 text-violet-700 dark:text-violet-300 ring-1 ring-violet-500/30">
                $0/MO OPEN SOURCE
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation"
            className="lg:hidden p-1.5 rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Nav Links */}
        <nav className="p-3 space-y-1" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavigate(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                  active
                    ? 'bg-gradient-to-r from-violet-500/20 to-indigo-500/10 text-violet-700 dark:text-violet-300 ring-1 ring-violet-500/30'
                    : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)]'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Sidebar Footer: Mode + Theme Toggle + Community CTA */}
      <div className="p-3 border-t border-[var(--border-subtle)] space-y-2.5">
        <div className="px-2.5 py-2 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)] flex items-center justify-between text-[11px]">
          <span className="text-[var(--text-muted)]">Mode</span>
          {isDemo ? (
            <span className="px-2 py-0.5 rounded font-semibold bg-amber-500/15 text-amber-400 border border-amber-500/30">
              DEMO DATA
            </span>
          ) : (
            <span className="px-2 py-0.5 rounded font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
              LIVE
            </span>
          )}
        </div>

        <button
          type="button"
          onClick={toggleTheme}
          className="w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)] border border-[var(--border-subtle)] transition-colors"
        >
          <span className="flex items-center gap-2">
            {theme === 'dark' ? (
              <Sun className="w-3.5 h-3.5 text-amber-400" />
            ) : (
              <Moon className="w-3.5 h-3.5 text-indigo-500" />
            )}
            {theme === 'dark' ? 'Light Mode' : 'Obsidian Dark'}
          </span>
          <span className="text-[10px] text-[var(--text-muted)] uppercase">{theme}</span>
        </button>

        <a
          href={COMMUNITY_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="block p-3 rounded-lg bg-gradient-to-br from-indigo-500/15 via-violet-500/10 to-transparent border border-indigo-500/25 hover:border-indigo-400/50 transition-colors group"
        >
          <div className="flex items-center justify-between gap-1 text-[11px] font-semibold text-indigo-400">
            <span>AI Commerce Community</span>
            <ArrowUpRight className="w-3.5 h-3.5 shrink-0 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform" />
          </div>
          <p className="text-[11px] text-[var(--text-secondary)] mt-1 leading-snug">
            Free open-source growth tools, GEO playbooks &amp; AI workflows.
          </p>
        </a>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-transparent text-[var(--text-primary)] overflow-x-hidden">
      {/* Desktop Obsidian Sidebar */}
      <aside className="hidden lg:flex w-60 shrink-0 border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] backdrop-blur-xl flex-col sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Slide-Over Sidebar Drawer */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden flex bg-black/60 backdrop-blur-sm"
          onClick={() => setMobileMenuOpen(false)}
        >
          <aside
            className="w-64 max-w-[82vw] bg-[var(--bg-surface)] border-r border-[var(--border-strong)] h-full shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Workspace */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Mobile Sticky Header */}
        <header className="lg:hidden sticky top-0 z-30 px-4 py-3 bg-[var(--bg-surface)] border-b border-[var(--border-subtle)] flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="p-1.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)] text-[var(--text-primary)]"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 shadow-lg shadow-violet-500/25 ring-1 ring-white/15 flex items-center justify-center text-white shrink-0">
                <Sparkles className="w-3.5 h-3.5" />
              </div>
              <div className="min-w-0">
                <div className="text-[10px] font-bold tracking-[0.14em] uppercase text-violet-600 dark:text-violet-300 leading-none">
                  AI COMMERCE
                </div>
                <div className="text-sm font-semibold leading-tight truncate">Open GEO/SEO</div>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {isDemo ? (
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30">
                DEMO DATA
              </span>
            ) : (
              <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                LIVE
              </span>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="p-1.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)]"
            >
              {theme === 'dark' ? (
                <Sun className="w-3.5 h-3.5 text-amber-400" />
              ) : (
                <Moon className="w-3.5 h-3.5 text-indigo-500" />
              )}
            </button>
          </div>
        </header>

        {/* Demo Data Banner */}
        {isDemo && (
          <div className="px-4 sm:px-6 py-2 bg-amber-500/10 border-b border-amber-500/25 flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2 min-w-0">
              <span className="px-2 py-0.5 rounded font-bold text-[10px] tracking-wider bg-amber-500/20 text-amber-400 border border-amber-500/35 shrink-0">
                DEMO DATA
              </span>
              <span className="text-[var(--text-secondary)]">
                Viewing seeded DTC demo dataset
                {health
                  ? ` (${health.counts.prompts} prompts · ${health.counts.ai_runs.toLocaleString()} AI runs · ${health.counts.keywords} keywords)`
                  : ''}{' '}
                — add your API keys to monitor your own brand live.
              </span>
            </div>
            <button
              type="button"
              onClick={() => handleNavigate('settings')}
              className="text-amber-400 hover:underline font-medium shrink-0"
            >
              Connect Live API Keys →
            </button>
          </div>
        )}

        {/* Content Area */}
        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto min-w-0">
          {activeTab === 'overview' && <OverviewPage onNavigate={handleNavigate} />}
          {activeTab === 'prompts' && <PromptsPage initialGapStatus={promptsInitialGap} />}
          {activeTab === 'citations' && <CitationsPage onAnalyzeUrl={handleAnalyzeFromCitations} />}
          {activeTab === 'ranks' && <RanksPage />}
          {activeTab === 'content' && <ContentGapPage prefillCompetitorUrl={prefillCompUrl} />}
          {activeTab === 'settings' && <SettingsPage onModeChanged={refreshHealth} />}
        </main>

        {/* Subtle Footer CTA */}
        <footer className="px-4 sm:px-6 py-3 border-t border-[var(--border-subtle)] text-[11px] text-[var(--text-muted)] flex flex-wrap items-center justify-between gap-2">
          <span>Open GEO/SEO · Self-hosted MIT open-source AI visibility &amp; SERP rank tracker</span>
          <a
            href={COMMUNITY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-indigo-400 hover:underline font-medium"
          >
            Built by the AI Commerce Community
            <ArrowUpRight className="w-3 h-3" />
          </a>
        </footer>
      </div>
    </div>
  );
};

export default App;
