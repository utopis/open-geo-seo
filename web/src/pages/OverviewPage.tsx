import React, { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowDownRight,
  ArrowUpRight,
  Award,
  Download,
  Globe,
  Layers,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { api, exportCsvUrl } from '../api';
import type { NavTab, OverviewResponse } from '../types';
import { ENGINE_LABELS } from '../components/PageTypeBadge';

interface OverviewPageProps {
  onNavigate: (tab: NavTab, opts?: { gapStatus?: string }) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onNavigate }) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [engine, setEngine] = useState<string>('all');
  const [brand, setBrand] = useState<string>('');
  const [dateRange, setDateRange] = useState<'all' | '30d' | '14d'>('all');
  const [sortKey, setSortKey] = useState<'share_of_voice_pct' | 'mention_rate_pct' | 'visibility_score' | 'avg_position'>('share_of_voice_pct');
  const [sortAsc, setSortAsc] = useState(false);

  const [maxDataDate, setMaxDataDate] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    let startDate: string | undefined;
    if (dateRange !== 'all') {
      const days = dateRange === '30d' ? 30 : 14;
      const anchor = maxDataDate ? new Date(`${maxDataDate}T00:00:00Z`) : new Date();
      anchor.setUTCDate(anchor.getUTCDate() - days);
      startDate = anchor.toISOString().slice(0, 10);
    }

    api
      .overview({
        engine,
        brand: brand || undefined,
        start_date: startDate,
      })
      .then((res) => {
        if (!active) return;
        setData(res);
        if (res.meta.max_date && !maxDataDate) {
          setMaxDataDate(res.meta.max_date);
        }
        setError(null);
      })
      .catch((err: Error) => {
        if (!active) return;
        setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [engine, brand, dateRange, maxDataDate]);

  const sortedLeaderboard = useMemo(() => {
    if (!data) return [];
    const list = [...data.brand_leaderboard];
    list.sort((a, b) => {
      const av = a[sortKey] ?? 999;
      const bv = b[sortKey] ?? 999;
      return sortAsc ? Number(av) - Number(bv) : Number(bv) - Number(av);
    });
    return list;
  }, [data, sortKey, sortAsc]);

  const topChartBrands = useMemo(() => {
    if (!data) return [];
    return data.brand_leaderboard.slice(0, 4);
  }, [data]);

  const toggleSort = (key: typeof sortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(key === 'avg_position');
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="obsidian-card h-28" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="obsidian-card h-80" />
          <div className="obsidian-card h-80" />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="obsidian-card p-6 text-rose-400">
        Failed to load overview: {error || 'Unknown error'}
      </div>
    );
  }

  const { kpis } = data;
  const engChartData = data.sov_by_engine.map((row) => ({
    ...row,
    engineLabel: ENGINE_LABELS[String(row.engine)] || String(row.engine),
  }));

  return (
    <div className="space-y-6">
      {/* Top Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">GEO Visibility & Share of Voice</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            AI search citations & mention telemetry for <span className="text-[var(--text-primary)] font-medium">{data.target_brand}</span> across ChatGPT, Perplexity, Gemini & Claude
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={brand || data.target_brand}
            onChange={(e) => setBrand(e.target.value)}
            className="obsidian-input px-3 py-1.5 text-xs font-medium"
            aria-label="Target brand"
          >
            {data.meta.brands.map((b) => (
              <option key={b.id} value={b.name}>
                {b.name} {b.is_primary ? '(Primary)' : ''}
              </option>
            ))}
          </select>

          <select
            value={engine}
            onChange={(e) => setEngine(e.target.value)}
            className="obsidian-input px-3 py-1.5 text-xs font-medium"
            aria-label="Filter engine"
          >
            <option value="all">All 4 AI Engines</option>
            <option value="chatgpt">ChatGPT (OpenAI)</option>
            <option value="perplexity">Perplexity Sonar</option>
            <option value="gemini">Google Gemini</option>
            <option value="claude">Anthropic Claude</option>
          </select>

          <div className="inline-flex rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-0.5">
            {([
              ['all', 'All 8 Weeks'],
              ['30d', 'Last 30d'],
              ['14d', 'Last 14d'],
            ] as const).map(([val, label]) => (
              <button
                key={val}
                onClick={() => setDateRange(val)}
                className={`px-2.5 py-1 text-xs rounded-md font-medium transition-colors ${
                  dateRange === val
                    ? 'bg-indigo-600 text-white'
                    : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <a
            href={exportCsvUrl('sov')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)] transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="obsidian-card p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>AI Visibility Score</span>
            <Sparkles className="w-4 h-4 text-indigo-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">{kpis.ai_visibility_score}</span>
            <span className="text-xs text-[var(--text-muted)]">/ 100</span>
          </div>
          <div className="mt-1.5 flex items-center gap-1 text-xs">
            {kpis.visibility_delta_wow >= 0 ? (
              <span className="inline-flex items-center text-emerald-400 font-medium">
                <ArrowUpRight className="w-3.5 h-3.5" />+{kpis.visibility_delta_wow} WoW
              </span>
            ) : (
              <span className="inline-flex items-center text-rose-400 font-medium">
                <ArrowDownRight className="w-3.5 h-3.5" />{kpis.visibility_delta_wow} WoW
              </span>
            )}
            <span className="text-[var(--text-muted)]">· {kpis.mention_rate_pct}% mention rate</span>
          </div>
        </div>

        <div className="obsidian-card p-4">
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Share of Voice</span>
            <Layers className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">{kpis.share_of_voice_pct}%</span>
          </div>
          <div className="mt-1.5 text-xs text-[var(--text-muted)]">
            Avg list rank <span className="text-[var(--text-primary)] font-medium">{kpis.avg_position ? `#${kpis.avg_position}` : '—'}</span> · Sentiment{' '}
            <span
              className={`font-medium ${
                kpis.avg_sentiment >= 0.15
                  ? 'text-emerald-400'
                  : kpis.avg_sentiment <= -0.15
                    ? 'text-rose-400'
                    : 'text-[var(--text-secondary)]'
              }`}
            >
              {kpis.avg_sentiment >= 0 ? '+' : ''}
              {kpis.avg_sentiment.toFixed(2)}
            </span>
          </div>
        </div>

        <div
          role="button"
          tabIndex={0}
          className="obsidian-card p-4 cursor-pointer hover:border-indigo-500/40 transition-colors"
          onClick={() => onNavigate('prompts')}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigate('prompts')}
        >
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Prompt Coverage</span>
            <Award className="w-4 h-4 text-amber-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">{kpis.prompts_won}</span>
            <span className="text-xs text-[var(--text-muted)]">/ {kpis.prompts_total} won all engines</span>
          </div>
          <div className="mt-1.5 text-xs">
            <span className="text-amber-400 font-medium">{kpis.prompts_partial} partial</span>
            <span className="text-[var(--text-muted)]"> · </span>
            <span className="text-rose-400 font-medium">{kpis.competitor_gaps} gaps</span>
          </div>
        </div>

        <div
          role="button"
          tabIndex={0}
          className="obsidian-card p-4 cursor-pointer hover:border-indigo-500/40 transition-colors"
          onClick={() => onNavigate('citations')}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigate('citations')}
        >
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Total AI Citations</span>
            <Globe className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">{kpis.total_citations.toLocaleString()}</span>
          </div>
          <div className="mt-1.5 text-xs text-[var(--text-muted)]">
            {kpis.unique_cited_domains} domains · <span className="text-indigo-400 font-medium">{kpis.own_citation_share_pct}% own domain</span>
          </div>
        </div>

        <div
          role="button"
          tabIndex={0}
          className="obsidian-card p-4 cursor-pointer hover:border-indigo-500/40 transition-colors"
          onClick={() => onNavigate('ranks')}
          onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigate('ranks')}
        >
          <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <span>Avg Google SERP Rank</span>
            <TrendingUp className="w-4 h-4 text-violet-400" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold tracking-tight">
              {kpis.avg_serp_rank > 0 ? `#${kpis.avg_serp_rank}` : '—'}
            </span>
            <span className="text-xs text-[var(--text-muted)]">({kpis.top10_keywords}/{kpis.keywords_total} Top 10)</span>
          </div>
          <div className="mt-1.5 text-xs">
            <span className="text-emerald-400 font-medium">▲ {kpis.rank_winners_30d} up</span>
            <span className="text-[var(--text-muted)]"> · </span>
            <span className="text-rose-400 font-medium">▼ {kpis.rank_losers_30d} down (30d)</span>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="obsidian-card p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold">Share of Voice by AI Engine (%)</h2>
              <p className="text-xs text-[var(--text-muted)]">Brand share of total mentions across each AI answer engine</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={engChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                <XAxis dataKey="engineLabel" tick={{ fill: 'var(--chart-tick)', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: 'var(--chart-tick)', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-elevated)',
                    borderColor: 'var(--border-strong)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }} />
                {topChartBrands.map((b) => (
                  <Bar key={b.brand_name} dataKey={b.brand_name} fill={b.color} radius={[4, 4, 0, 0]} maxBarSize={26} />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="obsidian-card p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold">AI Mention Rate Trend Over Time (%)</h2>
              <p className="text-xs text-[var(--text-muted)]">Weekly percentage of buyer-intent prompts citing each brand</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.visibility_trend} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fill: 'var(--chart-tick)', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: string) => v.slice(5)}
                />
                <YAxis tick={{ fill: 'var(--chart-tick)', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" domain={[0, 100]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--bg-elevated)',
                    borderColor: 'var(--border-strong)',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }} />
                {topChartBrands.map((b) => (
                  <Line
                    key={b.brand_name}
                    type="monotone"
                    dataKey={b.brand_name}
                    stroke={b.color}
                    strokeWidth={b.is_primary_brand ? 3 : 1.8}
                    dot={{ r: b.is_primary_brand ? 3.5 : 2 }}
                    activeDot={{ r: 5 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Row: Brand Leaderboard + Weekly Digest */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="obsidian-card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-sm font-semibold">Competitor AI Visibility Leaderboard</h2>
              <p className="text-xs text-[var(--text-muted)]">Click column headers to sort across all tracked DTC brands</p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)] text-left">
                  <th className="py-2.5 pr-3 font-medium">Brand</th>
                  <th className="py-2.5 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('visibility_score')}>
                    Visibility Score {sortKey === 'visibility_score' ? (sortAsc ? '↑' : '↓') : ''}
                  </th>
                  <th className="py-2.5 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('share_of_voice_pct')}>
                    Share of Voice {sortKey === 'share_of_voice_pct' ? (sortAsc ? '↑' : '↓') : ''}
                  </th>
                  <th className="py-2.5 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('mention_rate_pct')}>
                    Mention Rate {sortKey === 'mention_rate_pct' ? (sortAsc ? '↑' : '↓') : ''}
                  </th>
                  <th className="py-2.5 px-3 font-medium cursor-pointer hover:text-[var(--text-primary)]" onClick={() => toggleSort('avg_position')}>
                    Avg Rank {sortKey === 'avg_position' ? (sortAsc ? '↑' : '↓') : ''}
                  </th>
                  <th className="py-2.5 pl-3 font-medium text-right">Sentiment</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {sortedLeaderboard.map((row) => (
                  <tr
                    key={row.brand_name}
                    className={`hover:bg-[var(--bg-hover)] transition-colors ${
                      row.is_primary_brand ? 'bg-indigo-500/5' : ''
                    }`}
                  >
                    <td className="py-3 pr-3 font-medium flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: row.color }} />
                      <span>{row.brand_name}</span>
                      {row.is_primary_brand && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/20 text-indigo-400 font-semibold">
                          YOU
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-3">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold w-9">{row.visibility_score}</span>
                        <div className="w-20 h-1.5 rounded-full bg-[var(--bg-elevated)] overflow-hidden">
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${Math.min(100, row.visibility_score)}%`, backgroundColor: row.color }}
                          />
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-3 font-medium">{row.share_of_voice_pct}%</td>
                    <td className="py-3 px-3">{row.mention_rate_pct}%</td>
                    <td className="py-3 px-3 font-mono">{row.avg_position > 0 ? `#${row.avg_position.toFixed(1)}` : '—'}</td>
                    <td className="py-3 pl-3 text-right">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                          row.avg_sentiment >= 0.15
                            ? 'bg-emerald-500/15 text-emerald-400'
                            : row.avg_sentiment <= -0.15
                              ? 'bg-rose-500/15 text-rose-400'
                              : 'bg-slate-500/15 text-slate-400'
                        }`}
                      >
                        {row.avg_sentiment >= 0 ? '+' : ''}
                        {row.avg_sentiment.toFixed(2)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="obsidian-card p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold">Weekly Digest & SERP Movers</h2>
              <button
                onClick={() => onNavigate('ranks')}
                className="text-xs text-indigo-400 hover:text-indigo-300 font-medium"
              >
                All {kpis.keywords_total} →
              </button>
            </div>
            <p className="text-xs text-[var(--text-muted)] mb-4">
              Biggest 30-day organic rank movements paired with GEO visibility changes.
            </p>
            <div className="space-y-2.5">
              {data.weekly_digest.top_rank_movers.map((m) => (
                <div
                  key={m.keyword_id}
                  className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)]"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-medium truncate">{m.keyword}</div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      Pos {m.current_position != null ? `#${m.current_position}` : '—'} · {m.search_volume.toLocaleString()} mo vol
                    </div>
                  </div>
                  <span
                    className={`shrink-0 px-2 py-0.5 rounded text-xs font-semibold ${
                      m.delta_30d > 0
                        ? 'bg-emerald-500/15 text-emerald-400'
                        : m.delta_30d < 0
                          ? 'bg-rose-500/15 text-rose-400'
                          : 'bg-slate-500/15 text-slate-400'
                    }`}
                  >
                    {m.delta_30d > 0 ? `+${m.delta_30d}` : m.delta_30d}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onNavigate('prompts', { gapStatus: 'competitor_gap' })}
            className="mt-4 w-full py-2 text-xs font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition-colors"
          >
            Inspect {kpis.competitor_gaps} Competitor GEO Gaps →
          </button>
        </div>
      </div>
    </div>
  );
};
