import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
  XCircle,
} from 'lucide-react';
import { api, exportCsvUrl } from '../api';
import type { ContentBrief, PromptRow, PromptRunDetail } from '../types';
import { ENGINE_LABELS, PageTypeBadge } from '../components/PageTypeBadge';

const ENGINES = ['chatgpt', 'perplexity', 'gemini', 'claude'] as const;

interface PromptsPageProps {
  initialGapStatus?: string;
}

export const PromptsPage: React.FC<PromptsPageProps> = ({ initialGapStatus = 'all' }) => {
  const [items, setItems] = useState<PromptRow[]>([]);
  const [statusCounts, setStatusCounts] = useState({
    all: 0,
    won: 0,
    partial: 0,
    competitor_gap: 0,
    unclaimed: 0,
  });
  const [intents, setIntents] = useState<string[]>([]);
  const [productLines, setProductLines] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [intent, setIntent] = useState('all');
  const [productLine, setProductLine] = useState('all');
  const [gapStatus, setGapStatus] = useState(initialGapStatus);

  useEffect(() => {
    setGapStatus(initialGapStatus);
  }, [initialGapStatus]);

  // Drawer state
  const [selectedPrompt, setSelectedPrompt] = useState<PromptRow | null>(null);
  const [selectedEngine, setSelectedEngine] = useState<string>('chatgpt');
  const [runs, setRuns] = useState<PromptRunDetail[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(false);

  // Brief state
  const [brief, setBrief] = useState<ContentBrief | null>(null);
  const [generatingBrief, setGeneratingBrief] = useState(false);
  const [copiedBrief, setCopiedBrief] = useState(false);

  // Modals
  const [showAdd, setShowAdd] = useState(false);
  const [newText, setNewText] = useState('');
  const [newIntent, setNewIntent] = useState('commercial');
  const [newLine, setNewLine] = useState('Waterproof Necklaces');

  const [showImport, setShowImport] = useState(false);
  const [csvText, setCsvText] = useState(
    'text,intent,product_line,tags\nbest waterproof gold choker necklace,transactional,Waterproof Necklaces,necklaces|waterproof\nnon tarnish gold anklets for swimming,commercial,Bracelets & Anklets,anklets|summer',
  );
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadPrompts = useCallback(() => {
    setLoading(true);
    api
      .prompts({ intent, product_line: productLine, gap_status: gapStatus, search: search || undefined })
      .then((res) => {
        setItems(res.items);
        if (res.status_counts) {
          setStatusCounts(res.status_counts);
        }
        setIntents(res.filters.intents);
        setProductLines(res.filters.product_lines);
        setErrorMsg(null);
      })
      .catch((err: Error) => {
        setErrorMsg(err.message || 'Failed to load prompts.');
      })
      .finally(() => setLoading(false));
  }, [intent, productLine, gapStatus, search]);

  useEffect(() => {
    const t = setTimeout(loadPrompts, 150);
    return () => clearTimeout(t);
  }, [loadPrompts]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSelectedPrompt(null);
        setShowAdd(false);
        setShowImport(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const openDrawer = (row: PromptRow, engine = 'chatgpt') => {
    setSelectedPrompt(row);
    setSelectedEngine(engine);
    setBrief(null);
    setLoadingRuns(true);
    api
      .promptRuns(row.prompt_id)
      .then((res) => {
        setRuns(res.runs);
        setErrorMsg(null);
      })
      .catch((err: Error) => {
        setRuns([]);
        setErrorMsg(err.message || 'Failed to load AI engine runs.');
      })
      .finally(() => setLoadingRuns(false));
  };

  const activeRun = useMemo(() => {
    return runs.find((r) => r.engine === selectedEngine) || runs[0] || null;
  }, [runs, selectedEngine]);

  const handleGenerateBrief = async () => {
    if (!selectedPrompt) return;
    setGeneratingBrief(true);
    setErrorMsg(null);
    try {
      const res = await api.generateBrief(selectedPrompt.prompt_id);
      setBrief(res.brief);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to generate GEO content brief.');
    } finally {
      setGeneratingBrief(false);
    }
  };

  const handleCopyBrief = () => {
    if (!brief) return;
    const md = [
      `# ${brief.recommended_h1}`,
      `Target Prompt: ${brief.target_prompt}`,
      `Target Word Count: ${brief.target_word_count}`,
      '',
      '## Recommended Outline',
      ...brief.outline.map((o, i) => `${i + 1}. ${o}`),
      '',
      '## Key Entities to Include',
      brief.key_entities_to_include.join(', '),
      '',
      '## Buyer Questions to Answer',
      ...brief.questions_to_answer.map((q) => `- ${q}`),
      '',
      '## Outreach / Citation Targets',
      ...brief.outreach_and_pr_targets.map((t) => `- [${t.domain}] (${t.page_type}) ${t.url}`),
    ].join('\n');
    if (navigator.clipboard?.writeText) {
      navigator.clipboard
        .writeText(md)
        .then(() => {
          setCopiedBrief(true);
          setTimeout(() => setCopiedBrief(false), 1800);
        })
        .catch(() => {
          setErrorMsg('Clipboard access blocked by browser.');
        });
    }
  };

  const handleCreatePrompt = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newText.trim().length < 3) {
      setErrorMsg('Prompt text must be at least 3 characters.');
      return;
    }
    setErrorMsg(null);
    try {
      await api.createPrompt({ text: newText.trim(), intent: newIntent, product_line: newLine, tags: [] });
      setNewText('');
      setShowAdd(false);
      setStatusMsg('Prompt added to library.');
      loadPrompts();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to add prompt.');
    }
  };

  const handleImportCsv = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const res = await api.importPromptsCsv(csvText);
      setShowImport(false);
      setStatusMsg(`Imported ${res.imported} prompts from CSV.`);
      loadPrompts();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to import CSV.');
    }
  };

  const handleDeletePrompt = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setErrorMsg(null);
    try {
      await api.deletePrompt(id);
      if (selectedPrompt?.prompt_id === id) setSelectedPrompt(null);
      setStatusMsg('Prompt removed from library.');
      loadPrompts();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to remove prompt.');
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Prompt Explorer & Win/Loss Matrix</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Click any prompt or AI engine cell to inspect the full answer, cited sources, and generate a GEO content brief
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Prompt
          </button>
          <button
            onClick={() => setShowImport(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
          >
            <Upload className="w-3.5 h-3.5" />
            Import CSV
          </button>
          <a
            href={exportCsvUrl('prompts')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
          >
            <Download className="w-3.5 h-3.5" />
            Export Prompts
          </a>
          <a
            href={exportCsvUrl('gaps')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-400 hover:bg-rose-500/20"
          >
            <Download className="w-3.5 h-3.5" />
            Export Gaps CSV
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

      {statusMsg && (
        <div className="obsidian-card px-4 py-2.5 text-xs text-emerald-400 flex items-center justify-between">
          <span>{statusMsg}</span>
          <button type="button" onClick={() => setStatusMsg(null)} aria-label="Dismiss status">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Filter Bar */}
      <div className="obsidian-card p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          <div className="relative w-full sm:w-60">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search buyer prompts..."
              className="obsidian-input pl-8 pr-3 py-1.5 text-xs w-full"
            />
          </div>

          <select
            value={productLine}
            onChange={(e) => setProductLine(e.target.value)}
            className="obsidian-input px-3 py-1.5 text-xs"
          >
            <option value="all">All Product Lines</option>
            {productLines.map((pl) => (
              <option key={pl} value={pl}>
                {pl}
              </option>
            ))}
          </select>

          <select value={intent} onChange={(e) => setIntent(e.target.value)} className="obsidian-input px-3 py-1.5 text-xs">
            <option value="all">All Intents</option>
            {intents.map((i) => (
              <option key={i} value={i}>
                {i}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {([
            ['all', `All (${statusCounts.all})`],
            ['competitor_gap', `Competitor Gaps (${statusCounts.competitor_gap})`],
            ['partial', `Partial (${statusCounts.partial})`],
            ['won', `Won (${statusCounts.won})`],
          ] as const).map(([val, label]) => (
            <button
              key={val}
              onClick={() => setGapStatus(val)}
              className={`px-2.5 py-1 text-xs rounded-md font-medium transition-colors ${
                gapStatus === val
                  ? 'bg-indigo-600 text-white'
                  : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Prompt x Engine Matrix Table */}
      <div className="obsidian-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)] text-left">
                <th className="py-3 px-4 font-medium min-w-[280px]">Buyer-Intent Prompt</th>
                {ENGINES.map((eng) => (
                  <th key={eng} className="py-3 px-3 font-medium text-center">
                    {ENGINE_LABELS[eng]}
                  </th>
                ))}
                <th className="py-3 px-3 font-medium text-center">Visibility</th>
                <th className="py-3 px-3 font-medium text-center">Citations</th>
                <th className="py-3 px-3 font-medium text-right">Status</th>
                <th className="py-3 px-2 w-8" />
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {loading ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-[var(--text-muted)]">
                    Loading prompt matrix...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-[var(--text-muted)]">
                    No prompts match the current filters.
                  </td>
                </tr>
              ) : (
                items.map((row) => (
                  <tr
                    key={row.prompt_id}
                    onClick={() => openDrawer(row, 'chatgpt')}
                    className="hover:bg-[var(--bg-hover)] cursor-pointer transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="font-medium text-[var(--text-primary)]">{row.prompt_text}</div>
                      <div className="flex items-center gap-2 mt-1 text-[11px] text-[var(--text-muted)]">
                        <span>{row.product_line}</span>
                        <span>·</span>
                        <span className="capitalize">{row.intent}</span>
                      </div>
                    </td>

                    {ENGINES.map((eng) => {
                      const cell = row.engines[eng];
                      if (!cell) {
                        return (
                          <td key={eng} className="py-3 px-3 text-center text-[var(--text-muted)]">
                            —
                          </td>
                        );
                      }
                      return (
                        <td
                          key={eng}
                          className="py-3 px-2 text-center"
                          onClick={(e) => {
                            e.stopPropagation();
                            openDrawer(row, eng);
                          }}
                        >
                          {cell.mentioned ? (
                            <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/15 text-emerald-400 border border-emerald-500/25 font-medium hover:bg-emerald-500/25">
                              <CheckCircle2 className="w-3 h-3" />
                              #{cell.position ?? '?'}
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-rose-500/10 text-rose-400 border border-rose-500/20 font-medium hover:bg-rose-500/20">
                              <XCircle className="w-3 h-3" />
                              Gap ({cell.competitor_count})
                            </span>
                          )}
                        </td>
                      );
                    })}

                    <td className="py-3 px-3 text-center font-semibold">
                      <span
                        className={
                          row.brand_visibility_pct >= 75
                            ? 'text-emerald-400'
                            : row.brand_visibility_pct > 0
                              ? 'text-amber-400'
                              : 'text-rose-400'
                        }
                      >
                        {row.brand_visibility_pct}%
                      </span>
                    </td>

                    <td className="py-3 px-3 text-center text-[var(--text-secondary)]">
                      {row.cited_url_count} URLs
                    </td>

                    <td className="py-3 px-3 text-right">
                      {row.gap_status === 'won' && (
                        <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 font-medium">Won</span>
                      )}
                      {row.gap_status === 'partial' && (
                        <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-400 font-medium">Partial</span>
                      )}
                      {row.gap_status === 'competitor_gap' && (
                        <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-400 font-medium">Gap</span>
                      )}
                      {row.gap_status === 'unclaimed' && (
                        <span className="px-2 py-0.5 rounded bg-slate-500/15 text-slate-400 font-medium">New</span>
                      )}
                    </td>

                    <td className="py-3 px-2 text-right">
                      <button
                        onClick={(e) => handleDeletePrompt(row.prompt_id, e)}
                        title="Remove prompt"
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

      {/* Slide-Over Answer & Citations Inspector Drawer */}
      {selectedPrompt && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm"
          onClick={() => setSelectedPrompt(null)}
        >
          <div
            className="w-full max-w-2xl bg-[var(--bg-surface)] border-l border-[var(--border-strong)] h-full flex flex-col overflow-hidden shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div className="p-5 border-b border-[var(--border-subtle)] flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <span>{selectedPrompt.product_line}</span>
                  <span>·</span>
                  <span className="capitalize">{selectedPrompt.intent}</span>
                </div>
                <h2 className="text-base font-semibold mt-1">{selectedPrompt.prompt_text}</h2>
              </div>
              <button
                onClick={() => setSelectedPrompt(null)}
                className="p-1.5 rounded-lg hover:bg-[var(--bg-hover)] text-[var(--text-secondary)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Engine Tabs */}
            <div className="px-5 pt-3 pb-2 border-b border-[var(--border-subtle)] flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-1.5">
                {ENGINES.map((eng) => {
                  const cell = selectedPrompt.engines[eng];
                  return (
                    <button
                      key={eng}
                      onClick={() => setSelectedEngine(eng)}
                      className={`px-3 py-1.5 text-xs rounded-lg font-medium flex items-center gap-1.5 transition-colors ${
                        selectedEngine === eng
                          ? 'bg-indigo-600 text-white'
                          : 'bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                      }`}
                    >
                      <span>{ENGINE_LABELS[eng]}</span>
                      {cell && (
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${cell.mentioned ? 'bg-emerald-400' : 'bg-rose-400'}`}
                        />
                      )}
                    </button>
                  );
                })}
              </div>

              <button
                onClick={handleGenerateBrief}
                disabled={generatingBrief}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-violet-600 hover:bg-violet-500 text-white disabled:opacity-50"
              >
                <Sparkles className="w-3.5 h-3.5" />
                {generatingBrief ? 'Generating...' : 'Generate GEO Brief'}
              </button>
            </div>

            {/* Drawer Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-5">
              {brief && (
                <div className="rounded-xl border border-violet-500/35 bg-violet-500/5 p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-semibold text-violet-300">
                      <FileText className="w-4 h-4" />
                      GEO Content Brief Generated
                    </div>
                    <button
                      onClick={handleCopyBrief}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] rounded bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
                    >
                      <Copy className="w-3 h-3" />
                      {copiedBrief ? 'Copied!' : 'Copy Markdown'}
                    </button>
                  </div>
                  <div className="text-sm font-semibold">{brief.recommended_h1}</div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Target: <span className="font-medium text-[var(--text-primary)]">{brief.target_word_count} words</span> · Format:{' '}
                    <span className="font-medium text-[var(--text-primary)]">{brief.recommended_page_type}</span>
                  </div>
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
                      Recommended Sections
                    </div>
                    <ol className="list-decimal list-inside text-xs space-y-1 text-[var(--text-secondary)]">
                      {brief.outline.map((sec, i) => (
                        <li key={i}>{sec}</li>
                      ))}
                    </ol>
                  </div>
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1">
                      Entities & Terms to Cover
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {brief.key_entities_to_include.map((ent) => (
                        <span
                          key={ent}
                          className="px-2 py-0.5 text-[11px] rounded bg-violet-500/15 text-violet-300 border border-violet-500/25"
                        >
                          {ent}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {loadingRuns ? (
                <div className="text-xs text-[var(--text-muted)] py-8 text-center">Loading AI answer snapshot...</div>
              ) : !activeRun ? (
                <div className="text-xs text-[var(--text-muted)] py-8 text-center">
                  No AI runs recorded for this prompt yet. Run a live GEO check in Settings once API keys are configured.
                </div>
              ) : (
                <>
                  {/* Run Meta */}
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--text-muted)]">
                    <span>
                      Model: <strong className="text-[var(--text-primary)] font-mono">{activeRun.model}</strong>
                    </span>
                    <span>·</span>
                    <span>
                      Source: <strong className="text-[var(--text-primary)]">{activeRun.source_label}</strong>
                    </span>
                    <span>·</span>
                    <span>Date: {activeRun.run_date}</span>
                    <span>·</span>
                    <span>
                      Sentiment:{' '}
                      <strong
                        className={
                          activeRun.sentiment_label === 'positive'
                            ? 'text-emerald-400'
                            : activeRun.sentiment_label === 'negative'
                              ? 'text-rose-400'
                              : 'text-[var(--text-secondary)]'
                        }
                      >
                        {activeRun.sentiment_label} ({activeRun.sentiment_score >= 0 ? '+' : ''}
                        {activeRun.sentiment_score.toFixed(2)})
                      </strong>
                    </span>
                  </div>

                  {/* Full AI Answer */}
                  <div className="rounded-xl bg-[var(--bg-elevated)] border border-[var(--border-subtle)] p-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                      Full AI Engine Answer
                    </div>
                    <div className="text-xs leading-relaxed whitespace-pre-wrap text-[var(--text-primary)]">
                      {activeRun.answer_text}
                    </div>
                  </div>

                  {/* Mentions */}
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                      Detected Brand Mentions ({activeRun.mentions.filter((m) => m.mentioned).length})
                    </h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {activeRun.mentions.map((m) => (
                        <div
                          key={m.brand_name}
                          className={`p-2.5 rounded-lg border text-xs flex items-center justify-between ${
                            m.mentioned
                              ? m.is_primary_brand
                                ? 'bg-indigo-500/10 border-indigo-500/35'
                                : 'bg-[var(--bg-elevated)] border-[var(--border-subtle)]'
                              : 'opacity-45 bg-[var(--bg-elevated)] border-[var(--border-subtle)]'
                          }`}
                        >
                          <div className="font-medium flex items-center gap-1.5">
                            <span>{m.brand_name}</span>
                            {m.is_primary_brand && (
                              <span className="text-[10px] px-1 rounded bg-indigo-500/20 text-indigo-400">YOU</span>
                            )}
                          </div>
                          {m.mentioned ? (
                            <span className="font-mono text-emerald-400 font-semibold">Rank #{m.position}</span>
                          ) : (
                            <span className="text-[var(--text-muted)]">Not mentioned</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Cited URLs */}
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-2">
                      Cited Sources ({activeRun.citations.length})
                    </h3>
                    <div className="space-y-2">
                      {activeRun.citations.map((c, idx) => (
                        <div
                          key={`${c.url}-${idx}`}
                          className="p-3 rounded-lg bg-[var(--bg-elevated)] border border-[var(--border-subtle)] flex items-start justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className="text-[11px] font-mono text-[var(--text-muted)]">[{c.position}]</span>
                              <span className="text-xs font-medium truncate">{c.title || c.domain}</span>
                              <PageTypeBadge type={c.page_type} />
                            </div>
                            <a
                              href={c.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-[11px] text-indigo-400 hover:underline truncate block mt-1"
                            >
                              {c.url}
                            </a>
                          </div>
                          <a
                            href={c.url}
                            target="_blank"
                            rel="noreferrer"
                            className="p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)] shrink-0"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Add Prompt Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onClick={() => setShowAdd(false)}>
          <form onSubmit={handleCreatePrompt} onClick={(e) => e.stopPropagation()} className="obsidian-card w-full max-w-md p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Add Buyer-Intent Prompt</h3>
              <button type="button" onClick={() => setShowAdd(false)}>
                <X className="w-4 h-4 text-[var(--text-muted)]" />
              </button>
            </div>
            <div>
              <label className="block text-xs text-[var(--text-secondary)] mb-1">Prompt Question</label>
              <input
                type="text"
                required
                value={newText}
                onChange={(e) => setNewText(e.target.value)}
                placeholder="e.g. best waterproof gold bracelets under $80"
                className="obsidian-input w-full px-3 py-2 text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-[var(--text-secondary)] mb-1">Intent</label>
                <select value={newIntent} onChange={(e) => setNewIntent(e.target.value)} className="obsidian-input w-full px-3 py-2 text-xs">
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
                  value={newLine}
                  onChange={(e) => setNewLine(e.target.value)}
                  className="obsidian-input w-full px-3 py-2 text-xs"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowAdd(false)} className="px-3 py-1.5 text-xs rounded-lg bg-[var(--bg-elevated)]">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-500">
                Save Prompt
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Import CSV Modal */}
      {showImport && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onClick={() => setShowImport(false)}>
          <form onSubmit={handleImportCsv} onClick={(e) => e.stopPropagation()} className="obsidian-card w-full max-w-lg p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Import Prompts from CSV</h3>
              <button type="button" onClick={() => setShowImport(false)}>
                <X className="w-4 h-4 text-[var(--text-muted)]" />
              </button>
            </div>
            <p className="text-xs text-[var(--text-muted)]">
              Paste CSV rows with headers <code className="text-indigo-400">text,intent,product_line,tags</code>.
            </p>
            <textarea
              rows={6}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              className="obsidian-input w-full p-3 text-xs font-mono"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setShowImport(false)} className="px-3 py-1.5 text-xs rounded-lg bg-[var(--bg-elevated)]">
                Cancel
              </button>
              <button type="submit" className="px-4 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 text-white hover:bg-indigo-500">
                Import Prompts
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
