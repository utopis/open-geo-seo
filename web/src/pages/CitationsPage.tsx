import React, { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChevronDown, ChevronRight, Download, ExternalLink, Search, Target } from 'lucide-react';
import { api, exportCsvUrl } from '../api';
import type { CitationDomainRow, CitationsResponse } from '../types';
import { PageTypeBadge } from '../components/PageTypeBadge';

interface CitationsPageProps {
  onAnalyzeUrl?: (url: string) => void;
}

export const CitationsPage: React.FC<CitationsPageProps> = ({ onAnalyzeUrl }) => {
  const [data, setData] = useState<CitationsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [engine, setEngine] = useState('all');
  const [pageType, setPageType] = useState('all');
  const [excludeOwn, setExcludeOwn] = useState(false);
  const [search, setSearch] = useState('');
  const [expandedDomain, setExpandedDomain] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<'citation_count' | 'outreach_priority' | 'unique_prompts' | 'citation_share_pct'>('citation_count');
  const [sortAsc, setSortAsc] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const t = setTimeout(() => {
      api
        .citations({
          engine,
          page_type: pageType,
          exclude_own: excludeOwn || undefined,
          search: search || undefined,
        })
        .then((res) => {
          if (active) {
            setData(res);
            setError(null);
          }
        })
        .catch((err: Error) => {
          if (active) setError(err.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 120);
    return () => {
      active = false;
      clearTimeout(t);
    };
  }, [engine, pageType, excludeOwn, search]);

  const sortedItems = useMemo(() => {
    if (!data) return [];
    const list = [...data.items];
    list.sort((a, b) => {
      const av = Number(a[sortKey] || 0);
      const bv = Number(b[sortKey] || 0);
      return sortAsc ? av - bv : bv - av;
    });
    return list;
  }, [data, sortKey, sortAsc]);

  const toggleSort = (key: typeof sortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(false);
    }
  };

  const maxPriority = useMemo(() => {
    if (!data || data.items.length === 0) return 100;
    return Math.max(...data.items.map((i) => i.outreach_priority), 1);
  }, [data]);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Citation Sources Leaderboard</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Exact domains AI engines cite most — target top listicles, Reddit threads, YouTube creators & review sites for GEO outreach
          </p>
        </div>

        <a
          href={exportCsvUrl('citations')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
        >
          <Download className="w-3.5 h-3.5" />
          Export Citations CSV
        </a>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400">
          Failed to load citation sources: {error}
        </div>
      )}

      {/* Top Chart + Filter Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="obsidian-card p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold mb-1">Citations by Source Category</h2>
          <p className="text-xs text-[var(--text-muted)] mb-4">
            Understand whether AI answers rely on editorial listicles, Reddit communities, YouTube reviews, or competitor pages
          </p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={data?.by_page_type || []}
                layout="vertical"
                margin={{ top: 0, right: 20, left: 20, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" horizontal={false} />
                <XAxis type="number" tick={{ fill: 'var(--chart-tick)', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis
                  dataKey="page_type"
                  type="category"
                  tick={{ fill: 'var(--chart-tick)', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={90}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-elevated)',
                    borderColor: 'var(--border-strong)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="citation_count" name="Citations" fill="#6366f1" radius={[0, 5, 5, 0]} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="obsidian-card p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <h2 className="text-sm font-semibold">Filter Outreach Targets</h2>
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search domain (e.g. byrdie.com)"
                className="obsidian-input pl-8 pr-3 py-2 text-xs w-full"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <select value={engine} onChange={(e) => setEngine(e.target.value)} className="obsidian-input px-2.5 py-2 text-xs">
                <option value="all">All Engines</option>
                <option value="chatgpt">ChatGPT</option>
                <option value="perplexity">Perplexity</option>
                <option value="gemini">Gemini</option>
                <option value="claude">Claude</option>
              </select>

              <select value={pageType} onChange={(e) => setPageType(e.target.value)} className="obsidian-input px-2.5 py-2 text-xs">
                <option value="all">All Types</option>
                <option value="listicle">Listicle</option>
                <option value="editorial">Editorial</option>
                <option value="reddit">Reddit</option>
                <option value="youtube">YouTube</option>
                <option value="review_site">Review Site</option>
                <option value="competitor">Competitor</option>
                <option value="brand_own">Own Domain</option>
              </select>
            </div>

            <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer select-none pt-1">
              <input
                type="checkbox"
                checked={excludeOwn}
                onChange={(e) => setExcludeOwn(e.target.checked)}
                className="rounded accent-indigo-600"
              />
              Hide own brand domain (show 3rd-party outreach targets)
            </label>
          </div>

          <div className="p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-xs text-[var(--text-secondary)]">
            <strong className="text-indigo-400">GEO Playbook:</strong> Expand any listicle or competitor domain below to view the exact cited URLs and launch a Content Gap analysis.
          </div>
        </div>
      </div>

      {/* Leaderboard Table */}
      <div className="obsidian-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] text-left">
                <th className="py-3 px-4 font-medium">Domain</th>
                <th className="py-3 px-3 font-medium">Source Type</th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('citation_count')}>
                  Citations {sortKey === 'citation_count' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('citation_share_pct')}>
                  Share % {sortKey === 'citation_share_pct' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('unique_prompts')}>
                  Prompts {sortKey === 'unique_prompts' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium text-center">GPT / PPLX / GEM / CLD</th>
                <th className="py-3 px-4 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('outreach_priority')}>
                  Outreach Priority {sortKey === 'outreach_priority' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-[var(--text-muted)]">
                    Loading citation domains...
                  </td>
                </tr>
              ) : sortedItems.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-[var(--text-muted)]">
                    No cited domains match the current filters.
                  </td>
                </tr>
              ) : (
                sortedItems.map((row: CitationDomainRow) => {
                  const isExpanded = expandedDomain === row.domain;
                  return (
                    <React.Fragment key={row.domain}>
                      <tr
                        onClick={() => setExpandedDomain(isExpanded ? null : row.domain)}
                        className="hover:bg-[var(--bg-hover)] cursor-pointer transition-colors"
                      >
                        <td className="py-3 px-4 font-medium flex items-center gap-2">
                          {isExpanded ? (
                            <ChevronDown className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                          ) : (
                            <ChevronRight className="w-3.5 h-3.5 text-[var(--text-muted)]" />
                          )}
                          <span>{row.domain}</span>
                        </td>
                        <td className="py-3 px-3">
                          <PageTypeBadge type={row.page_type} />
                        </td>
                        <td className="py-3 px-3 font-semibold">{row.citation_count.toLocaleString()}</td>
                        <td className="py-3 px-3">{row.citation_share_pct}%</td>
                        <td className="py-3 px-3">{row.unique_prompts}</td>
                        <td className="py-3 px-3 text-center font-mono text-[11px] text-[var(--text-secondary)]">
                          {row.chatgpt_citations} / {row.perplexity_citations} / {row.gemini_citations} / {row.claude_citations}
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2">
                            <div className="w-24 h-1.5 rounded-full bg-[var(--bg-elevated)] overflow-hidden">
                              <div
                                className="h-full rounded-full bg-indigo-500"
                                style={{ width: `${Math.min(100, (row.outreach_priority / maxPriority) * 100)}%` }}
                              />
                            </div>
                            <span className="font-mono text-[11px]">{row.outreach_priority}</span>
                          </div>
                        </td>
                      </tr>

                      {isExpanded && (
                        <tr className="bg-[var(--bg-elevated)]/60">
                          <td colSpan={7} className="px-6 py-4">
                            <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                              Top Cited URLs on {row.domain}
                            </div>
                            <div className="space-y-2">
                              {row.top_urls.map((u) => (
                                <div
                                  key={u.url}
                                  className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-[var(--bg-surface)] border border-[var(--border-subtle)]"
                                >
                                  <div className="min-w-0">
                                    <div className="text-xs font-medium truncate">{u.title || u.url}</div>
                                    <a
                                      href={u.url}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="text-[11px] text-indigo-400 hover:underline truncate block"
                                    >
                                      {u.url}
                                    </a>
                                  </div>
                                  <div className="flex items-center gap-3 shrink-0">
                                    <span className="text-[11px] text-[var(--text-muted)]">
                                      {u.cite_count} citations · {u.prompt_count} prompts
                                    </span>
                                    {onAnalyzeUrl && !row.is_own_domain && (
                                      <button
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          onAnalyzeUrl(u.url);
                                        }}
                                        className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium rounded bg-indigo-600 hover:bg-indigo-500 text-white"
                                      >
                                        <Target className="w-3 h-3" />
                                        Analyze Gap
                                      </button>
                                    )}
                                    <a href={u.url} target="_blank" rel="noreferrer" className="text-[var(--text-muted)] hover:text-[var(--text-primary)]">
                                      <ExternalLink className="w-3.5 h-3.5" />
                                    </a>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
