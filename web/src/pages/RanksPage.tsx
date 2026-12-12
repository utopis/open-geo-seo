import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowDownRight,
  ArrowUpRight,
  Download,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import { api, exportCsvUrl } from '../api';
import type { RankHistoryResponse, RankRow, RanksResponse } from '../types';
import { Sparkline } from '../components/Sparkline';

export const RanksPage: React.FC = () => {
  const [data, setData] = useState<RanksResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [filterMode, setFilterMode] = useState('all');
  const [intent, setIntent] = useState('all');
  const [productLine, setProductLine] = useState('all');
  const [search, setSearch] = useState('');
  const [sortKey, setSortKey] = useState<'current_position' | 'delta_30d' | 'delta_7d' | 'search_volume'>('current_position');
  const [sortAsc, setSortAsc] = useState(true);

  const [selectedHistory, setSelectedHistory] = useState<RankHistoryResponse | null>(null);
  const [loadingHist, setLoadingHist] = useState(false);

  // Add Keyword modal
  const [showAdd, setShowAdd] = useState(false);
  const [kwText, setKwText] = useState('');
  const [kwDomain, setKwDomain] = useState('');
  const [kwIntent, setKwIntent] = useState('commercial');
  const [kwLine, setKwLine] = useState('Waterproof Necklaces');
  const [kwVol, setKwVol] = useState('4500');

  const loadRanks = useCallback(() => {
    setLoading(true);
    api
      .ranks({
        filter: filterMode,
        intent,
        product_line: productLine,
        search: search || undefined,
      })
      .then((res) => {
        setData(res);
        setErrorMsg(null);
      })
      .catch((err: Error) => {
        setErrorMsg(err.message || 'Failed to load SERP rankings.');
      })
      .finally(() => setLoading(false));
  }, [filterMode, intent, productLine, search]);

  useEffect(() => {
    const t = setTimeout(loadRanks, 140);
    return () => clearTimeout(t);
  }, [loadRanks]);

  const openHistory = (row: RankRow) => {
    setLoadingHist(true);
    setErrorMsg(null);
    api
      .rankHistory(row.keyword_id)
      .then((res) => setSelectedHistory(res))
      .catch((err: Error) => setErrorMsg(err.message || 'Failed to load rank history.'))
      .finally(() => setLoadingHist(false));
  };

  const sortedItems = useMemo(() => {
    if (!data) return [];
    const list = [...data.items];
    list.sort((a, b) => {
      const av = a[sortKey] ?? 999;
      const bv = b[sortKey] ?? 999;
      return sortAsc ? Number(av) - Number(bv) : Number(bv) - Number(av);
    });
    return list;
  }, [data, sortKey, sortAsc]);

  const toggleSort = (key: typeof sortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(key === 'current_position');
    }
  };

  const handleCreateKeyword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (kwText.trim().length < 2) {
      setErrorMsg('Keyword must be at least 2 characters.');
      return;
    }
    setErrorMsg(null);
    try {
      await api.createKeyword({
        keyword: kwText.trim(),
        target_domain: kwDomain.trim(),
        intent: kwIntent,
        product_line: kwLine,
        search_volume: Math.max(0, Number(kwVol) || 0),
        cpc: 1.5,
      });
      setKwText('');
      setShowAdd(false);
      loadRanks();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to add keyword.');
    }
  };

  const handleDeleteKeyword = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setErrorMsg(null);
    try {
      await api.deleteKeyword(id);
      if (selectedHistory?.keyword.keyword_id === id) setSelectedHistory(null);
      loadRanks();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to delete keyword.');
    }
  };

  const sum = data?.summary;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">SERP Rank Tracker</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Daily organic positions, 90-day sparklines, winners/losers & SERP features via SearXNG, Serper.dev, SerpAPI, or SerpBear
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Keyword
          </button>
          <a
            href={exportCsvUrl('ranks')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
          >
            <Download className="w-3.5 h-3.5" />
            Export Ranks CSV
          </a>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-400 flex items-center justify-between gap-2">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)} aria-label="Dismiss error">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Summary Strip */}
      {sum && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: 'Tracked Keywords', value: sum.total_keywords, accent: 'text-[var(--text-primary)]' },
            { label: 'Avg Position', value: sum.avg_position ? `#${sum.avg_position}` : '—', accent: 'text-indigo-400' },
            { label: 'Top 3 Rankings', value: sum.top3, accent: 'text-emerald-400' },
            { label: 'Top 10 Rankings', value: sum.top10, accent: 'text-cyan-400' },
            { label: '30d Winners / Losers', value: `+${sum.winners_30d} / -${sum.losers_30d}`, accent: 'text-emerald-400' },
            { label: 'AI Overview SERPs', value: sum.ai_overview_count, accent: 'text-violet-400' },
          ].map((card) => (
            <div key={card.label} className="obsidian-card p-3.5">
              <div className="text-[11px] text-[var(--text-muted)]">{card.label}</div>
              <div className={`text-lg font-bold mt-1 ${card.accent}`}>{card.value}</div>
            </div>
          ))}
        </div>
      )}

      {/* Selected Keyword 90-day Position Chart */}
      {(selectedHistory || loadingHist) && (
        <div className="obsidian-card p-5">
          <div className="flex items-start justify-between gap-3 mb-4">
            <div>
              <div className="text-[11px] text-[var(--text-muted)] uppercase tracking-wider font-semibold">
                90-Day Position History (Inverted Y-Axis: #1 at Top)
              </div>
              <h2 className="text-base font-semibold mt-0.5">
                {selectedHistory?.keyword.keyword || 'Loading...'}
              </h2>
              {selectedHistory && (
                <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-secondary)] mt-1">
                  <span>Current: <strong>#{selectedHistory.keyword.current_position ?? '—'}</strong></span>
                  <span>30d Delta: <strong className={selectedHistory.keyword.delta_30d >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                    {selectedHistory.keyword.delta_30d > 0 ? `+${selectedHistory.keyword.delta_30d}` : selectedHistory.keyword.delta_30d}
                  </strong></span>
                  <span>Volume: <strong>{selectedHistory.keyword.search_volume.toLocaleString()}/mo</strong></span>
                  <span className="text-indigo-400 truncate max-w-md">{selectedHistory.keyword.ranking_url}</span>
                </div>
              )}
            </div>
            <button onClick={() => setSelectedHistory(null)} className="p-1.5 rounded-lg hover:bg-[var(--bg-hover)]">
              <X className="w-4 h-4" />
            </button>
          </div>

          {loadingHist ? (
            <div className="h-56 flex items-center justify-center text-xs text-[var(--text-muted)]">Loading rank history...</div>
          ) : selectedHistory && selectedHistory.history.length === 0 ? (
            <div className="h-40 flex items-center justify-center text-xs text-[var(--text-muted)] text-center px-4">
              No SERP rank history recorded for this keyword yet. Run a Live SERP Check in Settings once a SERP provider is connected.
            </div>
          ) : selectedHistory ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={selectedHistory.history} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="rankGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tick={{ fill: 'var(--chart-tick)', fontSize: 11 }}
                    tickFormatter={(v: string) => v.slice(5)}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    reversed
                    domain={[1, 'dataMax + 3']}
                    tick={{ fill: 'var(--chart-tick)', fontSize: 11 }}
                    tickFormatter={(v: number) => `#${v}`}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--bg-elevated)',
                      borderColor: 'var(--border-strong)',
                      borderRadius: '10px',
                      fontSize: '12px',
                    }}
                    formatter={(val: unknown) => [`#${String(val)}`, 'Google Rank']}
                  />
                  <Area
                    type="monotone"
                    dataKey="position"
                    stroke="#6366f1"
                    strokeWidth={2.2}
                    fill="url(#rankGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : null}
        </div>
      )}

      {/* Filter Bar */}
      <div className="obsidian-card p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <div className="relative w-full sm:w-56">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search keywords..."
              className="obsidian-input pl-8 pr-3 py-1.5 text-xs w-full"
            />
          </div>

          <select
            value={productLine}
            onChange={(e) => setProductLine(e.target.value)}
            className="obsidian-input px-3 py-1.5 text-xs"
          >
            <option value="all">All Product Lines</option>
            {data?.filters.product_lines.map((pl) => (
              <option key={pl} value={pl}>
                {pl}
              </option>
            ))}
          </select>

          <select value={intent} onChange={(e) => setIntent(e.target.value)} className="obsidian-input px-3 py-1.5 text-xs">
            <option value="all">All Intents</option>
            {data?.filters.intents.map((i) => (
              <option key={i} value={i}>
                {i}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {([
            ['all', 'All'],
            ['winners', 'Winners'],
            ['losers', 'Losers'],
            ['top3', 'Top 3'],
            ['top10', 'Top 10'],
            ['ai_overview', 'AI Overview'],
          ] as const).map(([val, label]) => (
            <button
              key={val}
              onClick={() => setFilterMode(val)}
              className={`px-2.5 py-1 text-xs rounded-md font-medium transition-colors ${
                filterMode === val
                  ? 'bg-indigo-600 text-white'
                  : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Keywords Table */}
      <div className="obsidian-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] text-left">
                <th className="py-3 px-4 font-medium min-w-[230px]">Keyword & Ranking URL</th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('current_position')}>
                  Pos {sortKey === 'current_position' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('delta_7d')}>
                  7d {sortKey === 'delta_7d' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('delta_30d')}>
                  30d {sortKey === 'delta_30d' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium">90-Day Trend</th>
                <th className="py-3 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('search_volume')}>
                  Volume {sortKey === 'search_volume' ? (sortAsc ? '↑' : '↓') : ''}
                </th>
                <th className="py-3 px-3 font-medium">SERP Features</th>
                <th className="py-3 px-2 w-8" />
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-[var(--text-muted)]">
                    Loading SERP rankings...
                  </td>
                </tr>
              ) : sortedItems.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-[var(--text-muted)]">
                    No keywords match the current filters.
                  </td>
                </tr>
              ) : (
                sortedItems.map((row) => (
                  <tr
                    key={row.keyword_id}
                    onClick={() => openHistory(row)}
                    className="hover:bg-[var(--bg-hover)] cursor-pointer transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="font-medium text-[var(--text-primary)]">{row.keyword}</div>
                      <div className="text-[11px] text-[var(--text-muted)] truncate max-w-xs mt-0.5">
                        {row.ranking_url || row.target_domain}
                      </div>
                    </td>

                    <td className="py-3 px-3">
                      <span
                        className={`inline-flex items-center justify-center min-w-[32px] px-2 py-0.5 rounded font-mono font-semibold ${
                          row.current_position !== null && row.current_position <= 3
                            ? 'bg-emerald-500/15 text-emerald-400'
                            : row.current_position !== null && row.current_position <= 10
                              ? 'bg-indigo-500/15 text-indigo-400'
                              : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)]'
                        }`}
                      >
                        {row.current_position !== null ? `#${row.current_position}` : '—'}
                      </span>
                    </td>

                    <td className="py-3 px-3 font-mono">
                      {row.delta_7d > 0 ? (
                        <span className="inline-flex items-center text-emerald-400">
                          <ArrowUpRight className="w-3 h-3" />+{row.delta_7d}
                        </span>
                      ) : row.delta_7d < 0 ? (
                        <span className="inline-flex items-center text-rose-400">
                          <ArrowDownRight className="w-3 h-3" />{row.delta_7d}
                        </span>
                      ) : (
                        <span className="text-[var(--text-muted)]">0</span>
                      )}
                    </td>

                    <td className="py-3 px-3 font-mono font-semibold">
                      {row.delta_30d > 0 ? (
                        <span className="text-emerald-400">+{row.delta_30d}</span>
                      ) : row.delta_30d < 0 ? (
                        <span className="text-rose-400">{row.delta_30d}</span>
                      ) : (
                        <span className="text-[var(--text-muted)]">0</span>
                      )}
                    </td>

                    <td className="py-3 px-3">
                      <Sparkline points={row.sparkline} />
                    </td>

                    <td className="py-3 px-3 font-mono text-[var(--text-secondary)]">
                      {row.search_volume.toLocaleString()}
                    </td>

                    <td className="py-3 px-3">
                      <div className="flex flex-wrap gap-1">
                        {row.serp_features.map((f) => (
                          <span
                            key={f}
                            className={`px-1.5 py-0.5 rounded text-[10px] font-medium border ${
                              f === 'AI Overview'
                                ? 'bg-violet-500/15 text-violet-300 border-violet-500/30'
                                : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)] border-[var(--border-subtle)]'
                            }`}
                          >
                            {f}
                          </span>
                        ))}
                      </div>
                    </td>

                    <td className="py-3 px-2 text-right">
                      <button
                        onClick={(e) => handleDeleteKeyword(row.keyword_id, e)}
                        title="Remove keyword"
                        className="p-1 text-[var(--text-muted)] hover:text-rose-400"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Keyword Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form onSubmit={handleCreateKeyword} className="obsidian-card w-full max-w-md p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Track New SERP Keyword</h3>
              <button type="button" onClick={() => setShowAdd(false)}>
                <X className="w-4 h-4 text-[var(--text-muted)]" />
              </button>
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Keyword</label>
              <input
                type="text"
                required
                value={kwText}
                onChange={(e) => setKwText(e.target.value)}
                placeholder="e.g. waterproof 18k gold cuff bracelet"
                className="obsidian-input w-full px-3 py-2 text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Target Domain</label>
                <input
                  type="text"
                  value={kwDomain}
                  onChange={(e) => setKwDomain(e.target.value)}
                  placeholder="Default: primary brand domain"
                  className="obsidian-input w-full px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Est. Monthly Volume</label>
                <input
                  type="number"
                  value={kwVol}
                  onChange={(e) => setKwVol(e.target.value)}
                  className="obsidian-input w-full px-3 py-2 text-xs"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Intent</label>
                <select value={kwIntent} onChange={(e) => setKwIntent(e.target.value)} className="obsidian-input w-full px-3 py-2 text-xs">
                  <option value="commercial">commercial</option>
                  <option value="transactional">transactional</option>
                  <option value="comparison">comparison</option>
                  <option value="informational">informational</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Product Line</label>
                <input
                  type="text"
                  value={kwLine}
                  onChange={(e) => setKwLine(e.target.value)}
                  className="obsidian-input w-full px-3 py-2 text-xs"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowAdd(false)} className="px-3 py-1.5 text-xs rounded-lg bg-[var(--bg-elevated)]">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-500">
                Add Keyword
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
