import { FormEvent, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BadgeCheck,
  ExternalLink,
  Eye,
  EyeOff,
    Github,
  Info,
  KeyRound,
  Link2,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  Unlink,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { del, errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { formatDate, cn } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  EmptyState,
  ErrorState,
  Field,
  PageHeader,
  ScoreRing,
  Skeleton,
  SkeletonCards,
} from "../components/ui";

export default function GitHubPage() {
  const toast = useToast();
  const [params] = useSearchParams();
  const status = useApi<any>(() => get("/github/status"), []);
  const analysis = useApi<any>(() => get("/github/analysis"), []);
  const repositories = useApi<any>(() => get("/github/repositories"), []);
  const [username, setUsername] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState("");
  const [repoBusy, setRepoBusy] = useState("");
  const [showExcluded, setShowExcluded] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  if (params.get("connected")) {
    // one-shot toast handled visually below; avoid re-firing
  }

  const anyData = status.data || analysis.data;

  const toggleRepo = async (repo: any) => {
    setRepoBusy(repo.id);
    try {
      const action = repo.is_excluded ? "include" : "exclude";
      const res = await post<any>(`/github/repositories/${repo.id}/${action}`);
      toast.success(res.message);
      setSelected((prev) => prev.filter((id) => id !== repo.id));
      await Promise.all([repositories.reload(), analysis.reload(), status.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setRepoBusy("");
    }
  };

  const bulkToggle = async (excluded: boolean) => {
    const ids = (excluded ? toRemove : toRestore).map((r: any) => r.id);
    if (ids.length === 0) return;
    setBusy(excluded ? "bulk-remove" : "bulk-restore");
    try {
      const res = await post<any>("/github/repositories/bulk-exclude", {
        repository_ids: ids,
        excluded,
      });
      toast.success(res.message);
      setSelected([]);
      await Promise.all([repositories.reload(), analysis.reload(), status.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const connectPublic = async (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim()) return;
    setBusy("connect");
    try {
      const res = await post<any>("/github/public", { username: username.trim() });
      toast.success(res.message);
      setUsername("");
      await Promise.all([status.reload(), analysis.reload(), repositories.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const saveToken = async (e: FormEvent) => {
    e.preventDefault();
    if (!token.trim()) return;
    setBusy("token");
    try {
      const res = await post<any>("/github/token", { token: token.trim() });
      toast.success(res.message || "All repositories imported");
      setToken("");
      await Promise.all([status.reload(), analysis.reload(), repositories.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const startOauth = async () => {
    setBusy("oauth");
    try {
      const res = await get<any>("/github/connect");
      window.location.href = res.auth_url;
    } catch (err) {
      toast.error(errorMessage(err));
      setBusy("");
    }
  };

  const sync = async () => {
    setBusy("sync");
    try {
      const res = await post<any>("/github/sync");
      const detail = res.sync?.detail_synced ?? 0;
      const pending = res.sync?.detail_pending ?? 0;
      toast.success(
        `Synced ${res.sync?.fetched ?? 0} repositories, added evidence for ${detail}, analysed ${res.analysis?.analyzed ?? 0}.` +
          (pending > 0 ? ` ${pending} waiting for a next sync.` : ""),
      );
      await Promise.all([status.reload(), analysis.reload(), repositories.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const disconnect = async () => {
    if (!window.confirm("Disconnect GitHub and delete all repository data?")) return;
    setBusy("disconnect");
    try {
      await del("/github/disconnect");
      toast.info("GitHub disconnected and repository data removed");
      await Promise.all([status.reload(), analysis.reload(), repositories.reload()]);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (status.loading && analysis.loading && !anyData) {
    return (
      <div className="space-y-4">
        <PageHeader title="GitHub Intelligence" />
        <Skeleton className="h-28 w-full" />
        <SkeletonCards count={3} />
      </div>
    );
  }
  if (status.error && analysis.error && !anyData) {
    return <ErrorState message={status.error || analysis.error || "Failed to load GitHub data"} onRetry={status.reload} />;
  }

  const connected = Boolean(status.data?.connected || analysis.data?.connected);
  const summary = analysis.data?.summary || {};
  const projects: any[] = analysis.data?.projects || [];
  const allRepos: any[] = repositories.data?.repositories || [];
  const excludedCount = allRepos.filter((r) => r.is_excluded).length;
  const search = query.trim().toLowerCase();
  const shownRepos = allRepos
    .filter((r) => showExcluded || !r.is_excluded)
    .filter(
      (r) =>
        !search ||
        `${r.name} ${r.description || ""} ${r.language || ""}`.toLowerCase().includes(search),
    )
    .sort((a, b) => (b.stars || 0) - (a.stars || 0) || String(a.name).localeCompare(String(b.name)));
  const selectedRepos = allRepos.filter((r) => selected.includes(r.id));
  const toRemove = selectedRepos.filter((r) => !r.is_excluded);
  const toRestore = selectedRepos.filter((r) => r.is_excluded);
  const allShownSelected = shownRepos.length > 0 && shownRepos.every((r) => selected.includes(r.id));
  const toggleSelected = (id: string) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  const toggleSelectAll = () =>
    setSelected((prev) =>
      allShownSelected
        ? prev.filter((id) => !shownRepos.some((r) => r.id === id))
        : Array.from(new Set([...prev, ...shownRepos.map((r) => r.id)])),
    );

  return (
    <div className="space-y-6">
      <PageHeader
        title="GitHub Intelligence"
        description="Project evidence pulled from public repositories. Forked work is labelled; authorship is never overclaimed."
        actions={
          connected ? (
            <>
              <Button variant="secondary" icon={RefreshCw} onClick={sync} loading={busy === "sync"}>
                Sync repositories
              </Button>
              <Button variant="danger" icon={Unlink} onClick={disconnect} loading={busy === "disconnect"}>
                Disconnect
              </Button>
            </>
          ) : undefined
        }
      />

      {!connected ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardTitle>Connect by username</CardTitle>
            <p className="text-sm text-slate-400">
              Read-only public data. No token is stored, and secret-looking files are never requested.
            </p>
            <form onSubmit={connectPublic} className="mt-4 space-y-3">
              <Field label="GitHub username">
                <div className="relative">
                  <Github className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <input
                    className="input pl-9"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Jaswanth-arjun"
                  />
                </div>
              </Field>
              <Button type="submit" icon={Link2} loading={busy === "connect"} disabled={!username.trim()}>
                Analyse public repositories
              </Button>
            </form>
          </Card>

          <Card>
            <CardTitle>OAuth (optional)</CardTitle>
            {status.data?.oauth_configured ? (
              <>
                <p className="text-sm text-slate-400">
                  Connect with OAuth to read private repositories you own and raise API limits.
                </p>
                <Button className="mt-4" icon={Github} onClick={startOauth} loading={busy === "oauth"}>
                  Continue with GitHub
                </Button>
              </>
            ) : (
              <div className="space-y-2 text-sm text-slate-400">
                <div className="flex items-start gap-2 rounded-xl border border-ink-700 bg-ink-850/60 p-3">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-brand-300" />
                  <p>{status.data?.instructions || "Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to enable OAuth."}</p>
                </div>
              </div>
            )}
          </Card>

          <TokenImportCard
            token={token}
            setToken={setToken}
            onSubmit={saveToken}
            busy={busy === "token"}
          />
        </div>
      ) : (
        <>
          <Card>
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-3">
                {analysis.data?.account?.avatar_url ? (
                  <img src={analysis.data.account.avatar_url} alt="" className="h-12 w-12 rounded-xl" />
                ) : (
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-ink-800 text-brand-300">
                    <Github className="h-6 w-6" />
                  </div>
                )}
                <div>
                  <p className="text-base font-semibold text-slate-100">{analysis.data?.account?.login || status.data?.login}</p>
                  <p className="text-xs text-slate-500">
                    {status.data?.public_mode ? "Public mode (no token stored)" : "OAuth connected"} · last sync{" "}
                    {formatDate(status.data?.last_synced_at, true)}
                  </p>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 text-center sm:grid-cols-4">
                <MiniStat label="Repos" value={summary.repositories ?? 0} />
                <MiniStat label="Analysed" value={summary.analyzed ?? 0} />
                <MiniStat label="Original" value={summary.original ?? 0} />
                <MiniStat label="Stars" value={summary.total_stars ?? 0} />
              </div>
            </div>
            {summary.verified_skills?.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-1.5 border-t border-ink-700/60 pt-4">
                <span className="mr-1 text-xs text-slate-500">Verified skills:</span>
                {summary.verified_skills.map((s: string) => (
                  <Badge key={s} className="border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                    <BadgeCheck className="h-3 w-3" /> {s}
                  </Badge>
                ))}
              </div>
            )}
          </Card>

          {status.data?.public_mode && (
            <TokenImportCard
              token={token}
              setToken={setToken}
              onSubmit={saveToken}
              busy={busy === "token"}
            />
          )}

          <Card>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <CardTitle>Repositories in your portfolio</CardTitle>
                <p className="text-xs text-slate-500">
                  {allRepos.length} synced · {allRepos.length - excludedCount} kept
                  {excludedCount > 0 ? ` · ${excludedCount} removed` : ""}
                </p>
              </div>
              {(excludedCount > 0 || showExcluded) && (
                <Button
                  variant="ghost"
                  size="sm"
                  icon={showExcluded ? EyeOff : Eye}
                  onClick={() => setShowExcluded((v) => !v)}
                >
                  {showExcluded ? "Hide removed" : `Show removed (${excludedCount})`}
                </Button>
              )}
            </div>
            {allRepos.length === 0 ? (
              <EmptyState
                icon={Github}
                title="No repositories imported yet"
                description="Sync to catalogue every repository on the account."
                action={
                  <Button size="sm" icon={RefreshCw} onClick={sync} loading={busy === "sync"}>
                    Sync now
                  </Button>
                }
              />
            ) : (
              <>
                <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center">
                  <div className="relative flex-1">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                    <input
                      className="input pl-9"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="Search by name, description or language"
                    />
                  </div>
                  <Button variant="outline" size="sm" onClick={toggleSelectAll} disabled={shownRepos.length === 0}>
                    {allShownSelected ? "Clear selection" : `Select all shown (${shownRepos.length})`}
                  </Button>
                </div>

                {selected.length > 0 && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl border border-brand-500/40 bg-brand-500/10 px-3 py-2">
                    <span className="text-xs font-medium text-slate-100">{selected.length} selected</span>
                    {toRemove.length > 0 && (
                      <Button
                        size="sm"
                        variant="danger"
                        icon={Trash2}
                        loading={busy === "bulk-remove"}
                        onClick={() => bulkToggle(true)}
                      >
                        Remove {toRemove.length}
                      </Button>
                    )}
                    {toRestore.length > 0 && (
                      <Button
                        size="sm"
                        variant="secondary"
                        icon={RotateCcw}
                        loading={busy === "bulk-restore"}
                        onClick={() => bulkToggle(false)}
                      >
                        Restore {toRestore.length}
                      </Button>
                    )}
                    <button
                      type="button"
                      className="ml-auto text-xs text-slate-400 hover:text-white"
                      onClick={() => setSelected([])}
                    >
                      Clear
                    </button>
                  </div>
                )}

                <div className="mt-3 max-h-[520px] overflow-y-auto rounded-xl border border-ink-700/60">
                  {shownRepos.length === 0 ? (
                    <p className="px-3 py-8 text-center text-xs text-slate-500">
                      {search ? `No repositories match “${query}”.` : "Every repository is currently removed."}
                    </p>
                  ) : (
                    <ul className="divide-y divide-ink-700/50">
                      {shownRepos.map((repo) => (
                        <li
                          key={repo.id}
                          className={cn(
                            "flex items-center gap-3 px-3 py-2.5 transition",
                            selected.includes(repo.id) ? "bg-brand-500/10" : "hover:bg-ink-850/60",
                            repo.is_excluded && "opacity-60",
                          )}
                        >
                          <input
                            type="checkbox"
                            aria-label={`Select ${repo.name}`}
                            className="h-4 w-4 shrink-0 cursor-pointer rounded border-ink-600 bg-ink-800 accent-brand-500"
                            checked={selected.includes(repo.id)}
                            onChange={() => toggleSelected(repo.id)}
                          />
                          <div className="min-w-0 flex-1">
                            <a
                              href={repo.html_url}
                              target="_blank"
                              rel="noreferrer"
                              className="flex items-center gap-1.5 truncate text-sm font-medium text-slate-100 hover:text-brand-300"
                            >
                              {repo.name}
                              <ExternalLink className="h-3 w-3 shrink-0" />
                            </a>
                            <p className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                              <span>{repo.language || "—"}</span>
                              <span className="flex items-center gap-0.5">
                                <Star className="h-3 w-3" /> {repo.stars}
                              </span>
                              <span>
                                {repo.analysis_status === "analyzed"
                                  ? "Analysed"
                                  : repo.detail_synced
                                    ? "Evidence synced"
                                    : "Metadata only"}
                              </span>
                              {repo.is_fork && <span className="text-amber-400">fork</span>}
                              {repo.is_archived && <span>archived</span>}
                              {repo.is_excluded && <span className="text-rose-300">removed</span>}
                            </p>
                          </div>
                          <Button
                            size="sm"
                            variant="ghost"
                            icon={repo.is_excluded ? RotateCcw : Trash2}
                            loading={repoBusy === repo.id}
                            onClick={() => toggleRepo(repo)}
                            title={repo.is_excluded ? "Restore to portfolio" : "Remove from portfolio"}
                            aria-label={repo.is_excluded ? `Restore ${repo.name}` : `Remove ${repo.name}`}
                          />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <p className="mt-2 text-[11px] text-slate-500">
                  Tick the repositories you don't need and remove them together. Removed ones only leave this
                  app's portfolio — nothing is deleted from GitHub, and you can restore them any time.
                </p>
              </>
            )}
          </Card>

          <Card>
            <CardTitle>Project analysis</CardTitle>
            {projects.length === 0 ? (
              <EmptyState
                icon={Github}
                title="No analysed repositories"
                description="Sync to fetch metadata, README content and dependency files."
                action={
                  <Button size="sm" icon={RefreshCw} onClick={sync} loading={busy === "sync"}>
                    Sync now
                  </Button>
                }
              />
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {projects.map(({ repository, intelligence }) => (
                  <div key={repository.id} className="rounded-xl border border-ink-700/70 bg-ink-850/40 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <a
                          href={repository.html_url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center gap-1.5 text-sm font-semibold text-slate-100 hover:text-brand-300"
                        >
                          {repository.name}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                        <p className="mt-1 line-clamp-2 text-xs text-slate-400">{intelligence.description || repository.description}</p>
                      </div>
                      <ScoreRing score={intelligence.quality_score} size={52} />
                    </div>

                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {(intelligence.technologies || []).slice(0, 8).map((t: string) => (
                        <span key={t} className="rounded-full bg-ink-800 px-2 py-0.5 text-[10px] text-slate-300">
                          {t}
                        </span>
                      ))}
                      {repository.is_fork && (
                        <Badge className="border-amber-500/30 bg-amber-500/10 text-amber-300">Fork — authorship not claimed</Badge>
                      )}
                    </div>

                    {intelligence.business_relevance && (
                      <p className="mt-3 text-xs text-slate-400">
                        <span className="font-medium text-slate-300">Relevance:</span> {intelligence.business_relevance}
                      </p>
                    )}

                    <div className="mt-3 grid gap-2 text-[11px] sm:grid-cols-2">
                      <div>
                        <p className="mb-1 font-semibold text-emerald-300">Verified</p>
                        <ul className="space-y-0.5 text-slate-400">
                          {(intelligence.verified_claims || []).slice(0, 4).map((c: string) => (
                            <li key={c}>• {c}</li>
                          ))}
                        </ul>
                      </div>
                      <div>
                        <p className="mb-1 font-semibold text-amber-300">Not verified</p>
                        <ul className="space-y-0.5 text-slate-400">
                          {(intelligence.unverified_claims || []).slice(0, 3).map((c: string) => (
                            <li key={c}>• {c}</li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    <div className="mt-3 flex items-center gap-3 text-[11px] text-slate-500">
                      <span className="flex items-center gap-1">
                        <Star className="h-3 w-3" /> {repository.stars}
                      </span>
                      <span>{repository.language || "—"}</span>
                      <span>updated {formatDate(repository.last_pushed_at)}</span>
                      {intelligence.ai_mode && (
                        <span className="ml-auto flex items-center gap-1">
                          <Sparkles className="h-3 w-3" /> {intelligence.ai_mode}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
            {summary.analysis_note && (
              <p className="mt-4 flex items-start gap-2 border-t border-ink-700/60 pt-3 text-[11px] text-slate-500">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {summary.analysis_note}
              </p>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

function TokenImportCard({
  token,
  setToken,
  onSubmit,
  busy,
}: {
  token: string;
  setToken: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  busy: boolean;
}) {
  return (
    <Card>
      <CardTitle>Import all repositories (access token)</CardTitle>
      <p className="text-sm text-slate-400">
        A public username can only list public repositories, so private ones never appear. Paste a
        GitHub personal access token to import every repository on the account, private included.
      </p>
      <form onSubmit={onSubmit} className="mt-4 space-y-3">
        <Field label="GitHub access token">
          <input
            className="input"
            type="password"
            autoComplete="off"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="ghp_… or github_pat_…"
          />
        </Field>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" icon={KeyRound} loading={busy} disabled={!token.trim()}>
            Import all repositories
          </Button>
          <a
            href="https://github.com/settings/tokens/new?scopes=repo&description=Career%20Agent"
            target="_blank"
            rel="noreferrer"
            className="text-xs text-brand-300 hover:underline"
          >
            Create a token
          </a>
        </div>
        <p className="text-[11px] text-slate-500">
          Classic token: enable the <code>repo</code> scope. Fine-grained token: all repositories,
          Contents and Metadata set to read-only. It is stored encrypted and never shown again.
        </p>
      </form>
    </Card>
  );
}

function MiniStat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-xl bg-ink-800/60 px-3 py-2">
      <p className="text-lg font-bold text-slate-100">{value}</p>
      <p className="text-[10px] uppercase tracking-wide text-slate-500">{label}</p>
    </div>
  );
}
