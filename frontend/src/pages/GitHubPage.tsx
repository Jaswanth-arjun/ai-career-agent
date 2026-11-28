import { FormEvent, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BadgeCheck,
  ExternalLink,
  Github,
  Info,
  Link2,
  RefreshCw,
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
  const [username, setUsername] = useState("");
  const [busy, setBusy] = useState("");

  if (params.get("connected")) {
    // one-shot toast handled visually below; avoid re-firing
  }

  const anyData = status.data || analysis.data;

  const connectPublic = async (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim()) return;
    setBusy("connect");
    try {
      const res = await post<any>("/github/public", { username: username.trim() });
      toast.success(res.message);
      setUsername("");
      await Promise.all([status.reload(), analysis.reload()]);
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
      toast.success(`Synced ${res.sync?.fetched ?? 0} repositories and analysed ${res.analysis?.analyzed ?? 0}.`);
      await Promise.all([status.reload(), analysis.reload()]);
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
      await Promise.all([status.reload(), analysis.reload()]);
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

function MiniStat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl bg-ink-800/60 px-3 py-2">
      <p className="text-lg font-bold text-slate-100">{value}</p>
      <p className="text-[10px] uppercase tracking-wide text-slate-500">{label}</p>
    </div>
  );
}
