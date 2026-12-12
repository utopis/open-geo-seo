import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  FileSearch,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import { api, exportCsvUrl } from '../api';
import type { ContentGapItem, ContentGapsResponse } from '../types';

interface ContentGapPageProps {
  prefillCompetitorUrl?: string | null;
}

export const ContentGapPage: React.FC<ContentGapPageProps> = ({ prefillCompetitorUrl }) => {
  const [data, setData] = useState<ContentGapsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedGap, setSelectedGap] = useState<ContentGapItem | null>(null);

  const [ownUrl, setOwnUrl] = useState('https://solisandcove.com/pages/waterproof-pvd-gold-guide');
  const [compUrl, setCompUrl] = useState(
    prefillCompetitorUrl || 'https://www.byrdie.com/best-waterproof-jewelry-brands-8421094',
  );
  const [forceRefresh, setForceRefresh] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (prefillCompetitorUrl) {
      setCompUrl(prefillCompetitorUrl);
    }
  }, [prefillCompetitorUrl]);

  const loadData = () => {
    setLoading(true);
    api
      .contentGaps()
      .then((res) => {
        setData(res);
        setError(null);
        if (res.gaps.length > 0 && !selectedGap) {
          setSelectedGap(res.gaps[0]);
        }
      })
      .catch((err: Error) => {
        setError(err.message);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ownUrl.trim() || !compUrl.trim()) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await api.analyzeContent({
        own_url: ownUrl.trim(),
        competitor_url: compUrl.trim(),
        force_refresh: forceRefresh,
      });
      setSelectedGap(res);
      loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to analyze URLs');
    } finally {
      setAnalyzing(false);
    }
  };

  const ownPages = data?.crawled_pages.filter((p) => p.page_type === 'brand_own') || [];

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Competitor Content Intel & Gap Analyzer</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Fetch any AI-cited competitor page via Jina Reader, Crawl4AI, or direct HTML extraction and uncover missing headings & topical entities
          </p>
        </div>

        <a
          href={exportCsvUrl('content_gaps')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
        >
          <Download className="w-3.5 h-3.5" />
          Export Gaps CSV
        </a>
      </div>

      {/* Interactive URL Analyzer Form */}
      <form onSubmit={handleAnalyze} className="obsidian-card p-4 sm:p-5 space-y-4">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">Your Page URL</label>
              {ownPages.length > 0 && (
                <select
                  onChange={(e) => e.target.value && setOwnUrl(e.target.value)}
                  value=""
                  aria-label="Quick pick own page"
                  className="text-[11px] bg-transparent text-indigo-400 cursor-pointer max-w-[200px] sm:max-w-[240px] truncate"
                >
                  <option value="" className="bg-[var(--bg-surface)] text-[var(--text-primary)]">
                    Quick pick own page...
                  </option>
                  {ownPages.map((p) => (
                    <option key={p.id} value={p.url} className="bg-[var(--bg-surface)] text-[var(--text-primary)]">
                      {p.title || p.url}
                    </option>
                  ))}
                </select>
              )}
            </div>
            <input
              type="text"
              required
              value={ownUrl}
              onChange={(e) => setOwnUrl(e.target.value)}
              placeholder="https://yourdomain.com/pages/guide"
              className="obsidian-input w-full px-3 py-2 text-xs font-mono"
            />
          </div>

          <div className="min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
              <label className="text-xs font-medium text-[var(--text-secondary)]">
                Competitor / Top-Cited URL
              </label>
              {data && data.suggested_targets.length > 0 && (
                <select
                  onChange={(e) => e.target.value && setCompUrl(e.target.value)}
                  value=""
                  aria-label="Quick pick top AI-cited URL"
                  className="text-[11px] bg-transparent text-indigo-400 cursor-pointer max-w-[200px] sm:max-w-[240px] truncate"
                >
                  <option value="" className="bg-[var(--bg-surface)] text-[var(--text-primary)]">
                    Quick pick top AI-cited URL...
                  </option>
                  {data.suggested_targets.map((t) => (
                    <option key={t.url} value={t.url} className="bg-[var(--bg-surface)] text-[var(--text-primary)]">
                      [{t.domain}] {t.title || t.url} ({t.cite_count} cites)
                    </option>
                  ))}
                </select>
              )}
            </div>
            <input
              type="text"
              required
              value={compUrl}
              onChange={(e) => setCompUrl(e.target.value)}
              placeholder="https://competitor.com/best-waterproof-jewelry"
              className="obsidian-input w-full px-3 py-2 text-xs font-mono"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={forceRefresh}
              onChange={(e) => setForceRefresh(e.target.checked)}
              className="rounded accent-indigo-600"
            />
            Force live HTTP fetch (uses Crawl4AI → Jina Reader r.jina.ai → Direct HTML fallback)
          </label>

          <button
            type="submit"
            disabled={analyzing}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50 transition-colors"
          >
            {analyzing ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <FileSearch className="w-3.5 h-3.5" />}
            {analyzing ? 'Extracting & Comparing...' : 'Run Content Gap Analysis'}
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">
            {error}
          </div>
        )}
      </form>

      {/* Active Gap Breakdown */}
      {selectedGap && (
        <div className="space-y-4">
          {/* Metric comparison cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="obsidian-card p-4">
              <div className="text-xs text-[var(--text-muted)]">Topical Coverage Score</div>
              <div className="mt-2 flex items-baseline gap-2">
                <span
                  className={`text-2xl font-bold ${
                    selectedGap.coverage_score >= 70
                      ? 'text-emerald-400'
                      : selectedGap.coverage_score >= 40
                        ? 'text-amber-400'
                        : 'text-rose-400'
                  }`}
                >
                  {selectedGap.coverage_score}%
                </span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-[var(--bg-elevated)] mt-2 overflow-hidden">
                <div
                  className="h-full rounded-full bg-indigo-500"
                  style={{ width: `${Math.min(100, selectedGap.coverage_score)}%` }}
                />
              </div>
            </div>

            <div className="obsidian-card p-4">
              <div className="text-xs text-[var(--text-muted)]">Word Count Depth</div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-2xl font-bold">{selectedGap.own_word_count.toLocaleString()}</span>
                <span className="text-xs text-[var(--text-muted)]">
                  vs {selectedGap.competitor_word_count.toLocaleString()} ({selectedGap.competitor_domain})
                </span>
              </div>
              <div className="mt-1 text-[11px] text-amber-400">
                {selectedGap.competitor_word_count > selectedGap.own_word_count
                  ? `Gap: -${(selectedGap.competitor_word_count - selectedGap.own_word_count).toLocaleString()} words`
                  : 'Your page is more comprehensive'}
              </div>
            </div>

            <div className="obsidian-card p-4">
              <div className="text-xs text-[var(--text-muted)]">H1–H3 Headings</div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-2xl font-bold">{selectedGap.own_heading_count}</span>
                <span className="text-xs text-[var(--text-muted)]">vs {selectedGap.competitor_heading_count} headings</span>
              </div>
              <div className="mt-1 text-[11px] text-rose-400">
                {selectedGap.missing_headings.length} missing section topics
              </div>
            </div>

            <div className="obsidian-card p-4">
              <div className="text-xs text-[var(--text-muted)]">Entity & Keyword Gap</div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="text-2xl font-bold text-rose-400">{selectedGap.missing_keywords.length}</span>
                <span className="text-xs text-[var(--text-muted)]">missing · {selectedGap.shared_keywords.length} shared</span>
              </div>
              <div className="mt-1 text-[11px] text-[var(--text-muted)] truncate">
                Target: {selectedGap.competitor_domain}
              </div>
            </div>
          </div>

          {/* Detailed Missing Headings + Missing Keywords */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="obsidian-card p-5 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <AlertTriangle className="w-4 h-4 text-amber-400" />
                Missing Headings Found on {selectedGap.competitor_domain}
              </div>
              {selectedGap.missing_headings.length === 0 ? (
                <p className="text-xs text-emerald-400">Your page covers all key headings on this target URL.</p>
              ) : (
                <ul className="space-y-2">
                  {selectedGap.missing_headings.map((h, i) => (
                    <li
                      key={i}
                      className="text-xs p-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)] flex items-start gap-2"
                    >
                      <span className="text-amber-400 font-mono text-[11px]">H2</span>
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="obsidian-card p-5 space-y-4">
              <div>
                <div className="text-sm font-semibold mb-2">
                  Missing Keywords & Topical Entities ({selectedGap.missing_keywords.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selectedGap.missing_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="px-2.5 py-1 text-xs rounded-md bg-rose-500/15 text-rose-400 border border-rose-500/25"
                    >
                      + {kw}
                    </span>
                  ))}
                </div>
              </div>

              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                  Shared Topics Already Covered ({selectedGap.shared_keywords.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {selectedGap.shared_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="px-2 py-0.5 text-[11px] rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/25"
                    >
                      ✓ {kw}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Recommendations */}
          <div className="obsidian-card p-5">
            <div className="flex items-center gap-2 text-sm font-semibold mb-3">
              <Sparkles className="w-4 h-4 text-indigo-400" />
              Actionable GEO Optimization Checklist
            </div>
            <div className="space-y-2">
              {selectedGap.recommendations.map((rec, i) => (
                <div key={i} className="flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
                  <CheckCircle2 className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
                  <span>{rec}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Saved Content Gap Comparisons Table */}
      <div className="obsidian-card overflow-hidden">
        <div className="px-4 py-3 border-b border-[var(--border-subtle)] flex items-center justify-between">
          <h2 className="text-sm font-semibold">Saved Content Gap Comparisons ({data?.gaps.length || 0})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] text-left">
                <th className="py-2.5 px-4 font-medium">Own Page</th>
                <th className="py-2.5 px-3 font-medium">Competitor / Cited Page</th>
                <th className="py-2.5 px-3 font-medium">Coverage</th>
                <th className="py-2.5 px-3 font-medium">Words (Own vs Comp)</th>
                <th className="py-2.5 px-3 font-medium">Missing Headings</th>
                <th className="py-2.5 px-3 font-medium">Missing Terms</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[var(--text-muted)]">
                    Loading saved analyses...
                  </td>
                </tr>
              ) : !data || data.gaps.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-[var(--text-muted)]">
                    No content gap analyses saved yet. Compare two URLs above to generate your first report.
                  </td>
                </tr>
              ) : (
                data.gaps.map((g) => (
                  <tr
                    key={g.id}
                    onClick={() => setSelectedGap(g)}
                    className={`cursor-pointer hover:bg-[var(--bg-hover)] transition-colors ${
                      selectedGap?.id === g.id ? 'bg-indigo-500/10' : ''
                    }`}
                  >
                    <td className="py-3 px-4 font-mono text-[11px] max-w-[220px] truncate">{g.own_url}</td>
                    <td className="py-3 px-3">
                      <div className="font-medium flex items-center gap-1.5">
                        <span>{g.competitor_domain}</span>
                        <a
                          href={g.competitor_url}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="text-[var(--text-muted)] hover:text-indigo-400"
                        >
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                      <div className="text-[11px] text-[var(--text-muted)] truncate max-w-[260px]">{g.competitor_url}</div>
                    </td>
                    <td className="py-3 px-3 font-semibold">{g.coverage_score}%</td>
                    <td className="py-3 px-3 font-mono text-[11px]">
                      {g.own_word_count.toLocaleString()} / {g.competitor_word_count.toLocaleString()}
                    </td>
                    <td className="py-3 px-3 text-amber-400 font-medium">{g.missing_headings.length}</td>
                    <td className="py-3 px-3 text-rose-400 font-medium">{g.missing_keywords.length}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
