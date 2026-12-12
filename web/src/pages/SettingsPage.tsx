import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Database,
  ExternalLink,
  KeyRound,
  Play,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import type { BrandItem, IntegrationStatus, SettingsResponse } from '../types';

interface SettingsPageProps {
  onModeChanged?: () => void;
}

interface BrandDraftItem extends BrandItem {
  domainsText: string;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ onModeChanged }) => {
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [envDraft, setEnvDraft] = useState<Record<string, string>>({});
  const [brandsDraft, setBrandsDraft] = useState<BrandDraftItem[]>([]);

  const [savingEnv, setSavingEnv] = useState(false);
  const [savingBrands, setSavingBrands] = useState(false);
  const [runningAction, setRunningAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const loadSettings = () => {
    setLoading(true);
    api
      .settings()
      .then((res) => {
        setSettings(res);
        setBrandsDraft(res.brands.map((b) => ({ ...b, domainsText: b.domains.join(', ') })));
        setLoadError(null);
      })
      .catch((err: Error) => {
        setLoadError(err.message || 'Failed to load settings.');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSaveEnv = async (e: React.FormEvent) => {
    e.preventDefault();
    if (Object.keys(envDraft).length === 0) {
      setFeedback({ type: 'err', text: 'Enter at least one API key or endpoint URL to save.' });
      return;
    }
    setSavingEnv(true);
    setFeedback(null);
    try {
      await api.saveEnv(envDraft);
      setEnvDraft({});
      setFeedback({ type: 'ok', text: 'Saved configuration to local .env file (keys are masked on read).' });
      loadSettings();
      onModeChanged?.();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Failed to save .env' });
    } finally {
      setSavingEnv(false);
    }
  };

  const handleClearKey = async (envKey: string) => {
    setSavingEnv(true);
    setFeedback(null);
    try {
      await api.saveEnv({ [envKey]: '' });
      setEnvDraft((prev) => {
        const next = { ...prev };
        delete next[envKey];
        return next;
      });
      setFeedback({ type: 'ok', text: `Removed ${envKey} from local .env.` });
      loadSettings();
      onModeChanged?.();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : `Failed to clear ${envKey}` });
    } finally {
      setSavingEnv(false);
    }
  };

  const handleSaveBrands = async () => {
    const cleaned: BrandItem[] = brandsDraft.map((b) => ({
      id: b.id,
      name: b.name.trim(),
      domains: b.domainsText
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      is_primary: b.is_primary,
      color: b.color,
    }));
    if (cleaned.some((b) => !b.name)) {
      setFeedback({ type: 'err', text: 'Every brand row must have a non-empty brand name.' });
      return;
    }
    setSavingBrands(true);
    setFeedback(null);
    try {
      await api.saveBrands(cleaned);
      setFeedback({ type: 'ok', text: 'Updated tracked brand & competitor list.' });
      loadSettings();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Failed to save brands' });
    } finally {
      setSavingBrands(false);
    }
  };

  const handleRunGeo = async () => {
    setRunningAction('geo');
    setFeedback(null);
    try {
      const res = await api.runGeo(5);
      if (res.status === 'skipped') {
        setFeedback({ type: 'err', text: res.reason || 'No AI engine API keys configured.' });
      } else {
        setFeedback({ type: 'ok', text: `Live GEO check completed: ${res.runs_completed} AI engine runs recorded.` });
        onModeChanged?.();
      }
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Live GEO run failed' });
    } finally {
      setRunningAction(null);
    }
  };

  const handleRunSerp = async () => {
    setRunningAction('serp');
    setFeedback(null);
    try {
      const res = await api.runSerp(10);
      if (res.status === 'skipped') {
        setFeedback({ type: 'err', text: res.reason || 'No SERP provider configured.' });
      } else {
        setFeedback({ type: 'ok', text: `Live SERP rank check completed for ${res.checked} keywords.` });
        onModeChanged?.();
      }
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Live SERP check failed' });
    } finally {
      setRunningAction(null);
    }
  };

  const handleResetDemo = async () => {
    setRunningAction('reset');
    setFeedback(null);
    try {
      const res = await api.resetDemo();
      setFeedback({
        type: 'ok',
        text: `Demo dataset reset (${res.counts.prompts} prompts, ${res.counts.ai_runs} AI runs, ${res.counts.serp_ranks} SERP rows).`,
      });
      loadSettings();
      onModeChanged?.();
    } catch (err) {
      setFeedback({ type: 'err', text: err instanceof Error ? err.message : 'Reset failed' });
    } finally {
      setRunningAction(null);
    }
  };

  const renderCategory = (title: string, subtitle: string, items: IntegrationStatus[]) => (
    <div className="space-y-3">
      <div>
        <h2 className="text-sm font-semibold">{title}</h2>
        <p className="text-xs text-[var(--text-muted)]">{subtitle}</p>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {items.map((item) => (
          <div key={item.id} className="obsidian-card p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold">{item.name}</span>
                  {item.configured ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-semibold rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/25">
                      <CheckCircle2 className="w-3 h-3" />
                      Connected
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-medium rounded bg-[var(--bg-elevated)] text-[var(--text-muted)] border border-[var(--border-subtle)]">
                      <XCircle className="w-3 h-3" />
                      Not Set
                    </span>
                  )}
                </div>
                <p className="text-xs text-[var(--text-secondary)] mt-1">{item.description}</p>
              </div>
              <a
                href={item.docs_url}
                target="_blank"
                rel="noreferrer"
                className="shrink-0 inline-flex items-center gap-1 text-[11px] text-indigo-400 hover:underline"
              >
                Get Key <ExternalLink className="w-3 h-3" />
              </a>
            </div>

            <div className="space-y-2">
              {item.env_keys.map((envKey) => {
                const info = item.keys[envKey];
                return (
                  <div key={envKey}>
                    <div className="flex items-center justify-between gap-2 text-[11px] mb-1">
                      <label className="font-mono text-[var(--text-muted)]">{envKey}</label>
                      {info?.configured && (
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-emerald-400">Saved: {info.masked}</span>
                          <button
                            type="button"
                            onClick={() => handleClearKey(envKey)}
                            disabled={savingEnv}
                            className="text-[10px] text-rose-400 hover:underline disabled:opacity-40"
                          >
                            Clear
                          </button>
                        </div>
                      )}
                    </div>
                    <input
                      type={info?.is_secret ? 'password' : 'text'}
                      value={envDraft[envKey] ?? ''}
                      onChange={(e) => setEnvDraft({ ...envDraft, [envKey]: e.target.value })}
                      placeholder={
                        info?.configured
                          ? 'Enter new value to overwrite...'
                          : info?.default
                            ? `Default: ${info.default}`
                            : `Enter ${envKey}`
                      }
                      className="obsidian-input w-full px-3 py-1.5 text-xs font-mono"
                    />
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  if (loading && !settings) {
    return <div className="obsidian-card p-6 text-xs text-[var(--text-muted)]">Loading settings...</div>;
  }

  if (loadError || !settings) {
    return (
      <div className="obsidian-card p-6 text-xs text-rose-400">
        Failed to load settings: {loadError || 'Unknown error'}
      </div>
    );
  }

  const aiIntegrations = settings.integrations.filter((i) => i.category === 'ai_engine');
  const serpIntegrations = settings.integrations.filter((i) => i.category === 'serp');
  const contentIntegrations = settings.integrations.filter((i) => i.category === 'content');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Settings & Live API Integrations</h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Keys are written strictly to your local <code className="text-indigo-400">.env</code> file and masked on read — zero cloud telemetry
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleRunGeo}
            disabled={runningAction !== null}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {runningAction === 'geo' ? 'Running GEO...' : 'Run Live GEO Check'}
          </button>
          <button
            onClick={handleRunSerp}
            disabled={runningAction !== null}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)] disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {runningAction === 'serp' ? 'Checking SERPs...' : 'Run Live SERP Check'}
          </button>
          <button
            onClick={handleResetDemo}
            disabled={runningAction !== null}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-amber-500/30 bg-amber-500/10 text-amber-400 hover:bg-amber-500/20 disabled:opacity-50"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            {runningAction === 'reset' ? 'Resetting...' : 'Reset Demo Data'}
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`p-3.5 rounded-xl border text-xs ${
            feedback.type === 'ok'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-400'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Environment & Storage Status */}
      <div className="obsidian-card p-4 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
        <div className="flex items-center gap-3">
          <KeyRound className="w-5 h-5 text-indigo-400 shrink-0" />
          <div>
            <div className="text-[var(--text-muted)]">Data Mode</div>
            <div className="font-semibold mt-0.5 uppercase">
              {settings.mode === 'demo' ? (
                <span className="text-amber-400">DEMO DATA (Seeded)</span>
              ) : (
                <span className="text-emerald-400">LIVE MODE</span>
              )}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Database className="w-5 h-5 text-cyan-400 shrink-0" />
          <div className="min-w-0">
            <div className="text-[var(--text-muted)]">Local Database (DuckDB)</div>
            <div className="font-mono text-[11px] truncate mt-0.5">{settings.duckdb_path}</div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
          <div>
            <div className="text-[var(--text-muted)]">Configured Live Connectors</div>
            <div className="font-medium mt-0.5">
              AI: {settings.configured_ai_engines.length ? settings.configured_ai_engines.join(', ') : 'None'} · SERP:{' '}
              {settings.serp_provider || 'None'}
            </div>
          </div>
        </div>
      </div>

      {/* API Keys Form */}
      <form onSubmit={handleSaveEnv} className="space-y-6">
        {renderCategory(
          '1. AI Search Engine Monitors (GEO)',
          'Add one or more keys to query live AI search answers with web citations.',
          aiIntegrations,
        )}
        {renderCategory(
          '2. SERP Rank Tracking Sources',
          'Connect a self-hosted SearXNG / SerpBear instance or a low-cost SERP API.',
          serpIntegrations,
        )}
        {renderCategory(
          '3. Content Intel & Crawlers (Optional)',
          'Direct HTML extraction works out of the box for $0; configure Jina or Crawl4AI for JS-heavy sites.',
          contentIntegrations,
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={savingEnv}
            className="inline-flex items-center gap-2 px-5 py-2 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            {savingEnv ? 'Saving to .env...' : 'Save API Keys to Local .env'}
          </button>
        </div>
      </form>

      {/* Brand & Competitor Configuration */}
      <div className="obsidian-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold">Tracked Brand & Competitors</h2>
            <p className="text-xs text-[var(--text-muted)]">
              Define your primary brand, owned domains, and key DTC competitors tracked across AI answers
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              setBrandsDraft([
                ...brandsDraft,
                {
                  id: `brand-${Date.now()}`,
                  name: '',
                  domains: [],
                  domainsText: '',
                  is_primary: false,
                  color: '#38bdf8',
                },
              ])
            }
            className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)]"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Competitor
          </button>
        </div>

        <div className="space-y-2.5">
          {brandsDraft.map((b, idx) => (
            <div key={b.id || idx} className="grid grid-cols-1 md:grid-cols-12 gap-2 items-center">
              <div className="md:col-span-4">
                <input
                  type="text"
                  value={b.name}
                  placeholder="Brand name"
                  onChange={(e) => {
                    const next = [...brandsDraft];
                    next[idx] = { ...b, name: e.target.value };
                    setBrandsDraft(next);
                  }}
                  className="obsidian-input w-full px-3 py-1.5 text-xs"
                />
              </div>
              <div className="md:col-span-5">
                <input
                  type="text"
                  value={b.domainsText}
                  placeholder="domain.com, blog.domain.com"
                  onChange={(e) => {
                    const next = [...brandsDraft];
                    next[idx] = {
                      ...b,
                      domainsText: e.target.value,
                    };
                    setBrandsDraft(next);
                  }}
                  className="obsidian-input w-full px-3 py-1.5 text-xs font-mono"
                />
              </div>
              <div className="md:col-span-2 flex items-center gap-2 text-xs">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="primaryBrand"
                    checked={b.is_primary}
                    onChange={() => {
                      setBrandsDraft(
                        brandsDraft.map((item, j) => ({ ...item, is_primary: j === idx })),
                      );
                    }}
                    className="accent-indigo-600"
                  />
                  Primary
                </label>
              </div>
              <div className="md:col-span-1 flex justify-end">
                <button
                  type="button"
                  disabled={brandsDraft.length <= 1}
                  aria-label={`Remove ${b.name || 'brand'}`}
                  onClick={() => {
                    const remaining = brandsDraft.filter((_, j) => j !== idx);
                    if (remaining.length > 0 && !remaining.some((item) => item.is_primary)) {
                      remaining[0] = { ...remaining[0], is_primary: true };
                    }
                    setBrandsDraft(remaining);
                  }}
                  className="p-1.5 text-[var(--text-muted)] hover:text-rose-400 disabled:opacity-30"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="flex justify-end">
          <button
            type="button"
            onClick={handleSaveBrands}
            disabled={savingBrands}
            className="inline-flex items-center gap-2 px-4 py-1.5 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            {savingBrands ? 'Saving...' : 'Save Brands'}
          </button>
        </div>
      </div>
    </div>
  );
};
