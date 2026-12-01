import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Briefcase,
  Eye,
  Mail,
  RefreshCw,
  Rocket,
  Sparkles,
  Users,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Github,
  Send,
  Save,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import type { Overview } from "../lib/types";
import { useToast } from "../context/ToastContext";
import { statusTone, prettyStatus, relativeTime, scoreTone, cn } from "../lib/format";
import {
  Button,
  Card,
  CardTitle,
  EmptyState,
  ErrorState,
  PageHeader,
  Progress,
  ScoreRing,
  Skeleton,
  SkeletonCards,
  StatCard,
} from "../components/ui";

export default function OverviewPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi<Overview>(() => get("/dashboard/overview"), []);
  const [busy, setBusy] = useState<string>("");
  const [drafting, setDrafting] = useState<string>("");

  const draftToFounder = async (startupId: string, founderId?: string) => {
    setDrafting(founderId || startupId);
    try {
      const res = await post<{ draft?: { id: string } }>("/emails/generate", {
        startup_id: startupId,
        founder_id: founderId,
        mode: "founder_outreach",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
      else navigate("/email-studio");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setDrafting("");
    }
  };

  const runDiscovery = async () => {
    setBusy("discover");
    try {
      const res = await post<{ run_id: string; status: string }>("/startups/discover");
      toast.success(`Discovery started (run ${res.run_id.slice(0, 8)}). New companies appear as sources respond.`);
      window.setTimeout(() => void reload(), 4000);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const recalculate = async () => {
    setBusy("recalc");
    try {
      const stats = await post<any>("/matches/recalculate");
      toast.success(
        `Recalculated: ${stats.startup_matches} startup fits, ${stats.job_matches} job matches, ${stats.new_strong} strong new fits.`,
      );
      void reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-6">
        <PageHeader title="Overview" description="Your daily opportunity digest." />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
        <SkeletonCards count={3} />
      </div>
    );
  }

  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const s = data.stats;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description="Startup discovery, verified openings and outreach — computed from real data only."
        actions={
          <>
            <Button variant="secondary" icon={RefreshCw} onClick={recalculate} loading={busy === "recalc"}>
              Recalculate matches
            </Button>
            <Button icon={Rocket} onClick={runDiscovery} loading={busy === "discover"}>
              Run discovery
            </Button>
          </>
        }
      />

      {data.ai.mode === "heuristic" && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-100">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
          <div>
            <span className="font-semibold">Deterministic rules mode.</span> {data.ai.note}
          </div>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Startups tracked" value={s.total_startups} icon={Rocket} hint={`${s.new_startups_this_week} new this week`} />
        <StatCard label="Strong fits" value={s.strong_matches} icon={Sparkles} accent="emerald" hint="Score ≥ 65" />
        <StatCard label="Verified openings" value={s.active_jobs} icon={Briefcase} accent="violet" hint={`${s.matched_jobs} matched`} />
        <StatCard label="Hidden opportunities" value={s.potential_opportunities} icon={Eye} accent="amber" hint="No published vacancy" />
        <StatCard label="Verified contacts" value={s.verified_contacts} icon={Users} accent="emerald" hint="Public emails only" />
        <StatCard label="Awaiting approval" value={s.emails_awaiting_approval} icon={Clock} accent="amber" hint="Nothing sends without you" />
        <StatCard label="Emails sent" value={s.emails_sent} icon={Send} hint={`${s.recent_replies} replies`} />
        <StatCard label="Saved startups" value={s.saved_startups} icon={Save} accent="violet" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardTitle>Profile readiness</CardTitle>
          <div className="flex items-center justify-between">
            <span className="text-3xl font-bold text-slate-100">{data.profile.completeness}%</span>
            <span className="text-xs text-slate-500">{data.profile.skills} skills</span>
          </div>
          <Progress value={data.profile.completeness} className="mt-3" />
          <div className="mt-4 space-y-2 text-sm">
            <StatusRow ok={data.profile.has_resume} label="Resume uploaded" />
            <StatusRow ok={data.profile.github_connected} label="GitHub connected" icon={Github} />
            <StatusRow ok={data.profile.gmail_connected} label="Gmail connected" icon={Mail} />
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {data.profile.preferred_roles.slice(0, 4).map((role) => (
              <span key={role} className="rounded-full bg-ink-800 px-2.5 py-1 text-[11px] text-slate-300">
                {role}
              </span>
            ))}
          </div>
          <Link to="/profile" className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-brand-300 hover:text-brand-200">
            Complete profile <ArrowRight className="h-3 w-3" />
          </Link>
        </Card>

        <Card className="lg:col-span-2">
          <CardTitle
            action={
              <Link to="/matches" className="text-xs font-medium text-brand-300 hover:text-brand-200">
                View all
              </Link>
            }
          >
            Top startup fits
          </CardTitle>
          {data.top_startup_matches.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No matches yet"
              description="Add skills and run discovery to generate interpretable startup fit scores."
              action={
                <Button size="sm" icon={Sparkles} onClick={recalculate} loading={busy === "recalc"}>
                  Calculate matches
                </Button>
              }
            />
          ) : (
            <div className="space-y-2">
              {data.top_startup_matches.map((match) => {
                const founderEmail = match.contacts?.verified_emails?.[0] || "";
                const companyEmail = match.contacts?.company_email || "";
                return (
                  <Link
                    key={match.id}
                    to={`/startups/${match.startup_id}`}
                    className="flex items-center gap-3 rounded-xl border border-ink-700/60 bg-ink-850/50 px-3 py-2.5 transition hover:border-brand-500/40 hover:bg-ink-800/60"
                  >
                    <ScoreRing score={match.score} size={48} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-semibold text-slate-100">{match.startup?.name}</p>
                      <p className="truncate text-xs text-slate-500">
                        {match.potential_role || "Potential fit"} · {match.has_active_job ? `${match.active_job_count} verified opening(s)` : "No published vacancy"}
                      </p>
                      <p className={cn("truncate text-[11px]", founderEmail || companyEmail ? "text-emerald-300" : "text-slate-500")}>
                        {founderEmail || (companyEmail ? `Company: ${companyEmail}` : "No published email yet")}
                      </p>
                    </div>
                    <span className={cn("text-sm font-bold", scoreTone(match.score).text)}>{Math.round(match.score)}%</span>
                  </Link>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {!!data.contactable_startups?.length && (
        <Card>
          <CardTitle
            action={
              <Link to="/founders" className="text-xs font-medium text-brand-300 hover:text-brand-200">
                All founders
              </Link>
            }
          >
            Founders you can email
          </CardTitle>
          <div className="grid gap-2 sm:grid-cols-2">
            {data.contactable_startups.map((match) => {
              const founder =
                match.contacts?.founders?.find((f) => f.email_available) || match.contacts?.founders?.[0];
              const email = founder?.email || match.contacts?.company_email || "";
              return (
                <div
                  key={match.id}
                  className="flex items-center gap-3 rounded-xl border border-ink-700/60 bg-ink-850/50 px-3 py-2.5"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-300">
                    <Users className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <Link
                      to={`/startups/${match.startup_id}`}
                      className="truncate text-sm font-semibold text-slate-100 hover:text-brand-300"
                    >
                      {match.startup?.name}
                    </Link>
                    <p className="truncate text-xs text-emerald-300">
                      {founder ? `${founder.name}${founder.designation ? ` · ${founder.designation}` : ""}` : "Company contact"}
                    </p>
                    <p className="truncate text-[11px] text-slate-400">{email || "No published email"}</p>
                  </div>
                  <Button
                    size="sm"
                    icon={Mail}
                    onClick={() => draftToFounder(match.startup_id, founder?.email_available ? founder.id : undefined)}
                    loading={drafting === (founder?.email_available ? founder.id : match.startup_id)}
                  >
                    Draft
                  </Button>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle
            action={
              <Link to="/jobs" className="text-xs font-medium text-brand-300 hover:text-brand-200">
                Browse jobs
              </Link>
            }
          >
            Verified job matches
          </CardTitle>
          {data.top_job_matches.length === 0 ? (
            <p className="text-sm text-slate-500">No verified job matches yet. Run discovery, then recalculate.</p>
          ) : (
            <div className="space-y-2">
              {data.top_job_matches.map((m) => (
                <div key={m.id} className="flex items-center gap-3 rounded-xl border border-ink-700/60 px-3 py-2">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-500/10 text-brand-300">
                    <Briefcase className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-100">{m.job?.job_title}</p>
                    <p className="truncate text-xs text-slate-500">
                      {m.job?.company_name} · {m.job?.location || "Location unlisted"}
                    </p>
                  </div>
                  <span className={cn("text-sm font-bold", scoreTone(m.score).text)}>{Math.round(m.score)}%</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardTitle
            action={
              <Link to="/email-studio" className="text-xs font-medium text-brand-300 hover:text-brand-200">
                Open studio
              </Link>
            }
          >
            Recent emails
          </CardTitle>
          {data.recent_emails.length === 0 ? (
            <p className="text-sm text-slate-500">No drafts yet. Generate personalised outreach from a match.</p>
          ) : (
            <div className="space-y-2">
              {data.recent_emails.map((email) => (
                <Link
                  key={email.id}
                  to={`/email-studio/${email.id}`}
                  className="flex items-center gap-3 rounded-xl border border-ink-700/60 px-3 py-2 transition hover:border-brand-500/40"
                >
                  <Mail className="h-4 w-4 shrink-0 text-slate-400" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm text-slate-200">{email.subject}</p>
                    <p className="truncate text-xs text-slate-500">{email.company_name} · {relativeTime(email.created_at)}</p>
                  </div>
                  <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", statusTone(email.status))}>
                    {prettyStatus(email.status)}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle
            action={
              <Button variant="ghost" size="sm" icon={RefreshCw} onClick={reload}>
                Refresh
              </Button>
            }
          >
            Latest discovery run
          </CardTitle>
          {data.latest_discovery ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                <span className={cn("rounded-full border px-2 py-0.5", statusTone(data.latest_discovery.status))}>
                  {prettyStatus(data.latest_discovery.status)}
                </span>
                <span>{relativeTime(data.latest_discovery.started_at)}</span>
                {data.latest_discovery.duration_seconds != null && <span>· {data.latest_discovery.duration_seconds}s</span>}
                <span>· {data.latest_discovery.triggered_by}</span>
              </div>
              <p className="text-sm text-slate-300">{data.latest_discovery.log_excerpt || "No log recorded."}</p>
              {data.latest_discovery.source_summary?.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {data.latest_discovery.source_summary.map((src: any) => (
                    <span
                      key={src.source}
                      className={cn(
                        "rounded-full border px-2 py-0.5 text-[10px]",
                        src.ok ? "border-emerald-500/30 text-emerald-300" : src.skipped ? "border-slate-500/30 text-slate-400" : "border-rose-500/30 text-rose-300",
                      )}
                    >
                      {src.source}: {src.ok ? `${src.companies}c / ${src.jobs}j` : src.skipped ? "skipped" : "error"}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No discovery run yet. Trigger one to populate startups and jobs.</p>
          )}
        </Card>

        <Card>
          <CardTitle>Integrations</CardTitle>
          <div className="space-y-2">
            {data.integrations.map((i) => (
              <div key={i.name} className="flex items-center justify-between gap-2 text-xs">
                <span className="capitalize text-slate-300">{i.name.replace(/_/g, " ")}</span>
                <span
                  className={cn(
                    "rounded-full border px-2 py-0.5 text-[10px]",
                    i.state === "ok" || i.state === "ready"
                      ? "border-emerald-500/30 text-emerald-300"
                      : i.state === "error"
                        ? "border-rose-500/30 text-rose-300"
                        : "border-slate-500/30 text-slate-400",
                  )}
                >
                  {i.state}
                </span>
              </div>
            ))}
          </div>
          <div className="mt-4 border-t border-ink-700/60 pt-3 text-[11px] text-slate-500">
            Scheduler: {data.scheduler.timezone} at {String(data.scheduler.hour).padStart(2, "0")}:00 ·{" "}
            {data.scheduler.celery_enabled ? "Celery active" : "thread fallback"}
          </div>
        </Card>
      </div>
    </div>
  );
}

function StatusRow({ ok, label, icon: Icon }: { ok: boolean; label: string; icon?: any }) {
  return (
    <div className="flex items-center gap-2">
      {ok ? (
        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
      ) : (
        <span className="h-4 w-4 rounded-full border border-slate-600" />
      )}
      <span className={ok ? "text-slate-200" : "text-slate-500"}>{label}</span>
      {Icon && <Icon className="ml-auto h-3.5 w-3.5 text-slate-500" />}
    </div>
  );
}
