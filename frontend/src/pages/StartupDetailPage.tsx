import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BadgeCheck,
  Briefcase,
  Building2,
  ExternalLink,
  Globe,
  Mail,
  MapPin,
  Radar,
  Rocket,
  Save,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import { useApi } from "../hooks/useApi";
import { del, errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, formatDate, hiringTone, HIRING_STATUS_LABELS, prettyStatus, relativeTime, scoreTone, statusTone } from "../lib/format";
import {
  Badge,
  Button,
  Card,
  CardTitle,
  EmptyState,
  ErrorState,
  PageHeader,
  Progress,
  ScoreRing,
  Skeleton,
} from "../components/ui";

const SUBSCORE_LABELS: Record<string, string> = {
  skills: "Skills",
  projects: "Projects",
  product: "Product relevance",
  contribution: "Potential contribution",
  experience: "Experience",
  location: "Location",
  role: "Role fit",
  semantic: "Semantic similarity",
};

export default function StartupDetailPage() {
  const { id = "" } = useParams();
  const toast = useToast();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi<any>(() => get(`/startups/${id}`), [id]);
  const [busy, setBusy] = useState("");

  const research = async () => {
    setBusy("research");
    try {
      const res = await get<any>(`/startups/${id}/research`, { refresh: true });
      toast.success(
        `Research complete: ${res.research?.ok ? "site analysed" : "site unavailable"}, ${res.jobs?.created ?? 0} new jobs, ${res.founders?.founders ?? 0} founders.`,
      );
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const toggleSave = async () => {
    setBusy("save");
    try {
      if (data.saved) {
        await del(`/startups/${id}/save`);
        toast.info("Removed from saved startups");
      } else {
        await post(`/startups/${id}/save`);
        toast.success("Saved");
      }
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const generateEmail = async (payload: { founder_id?: string; job_id?: string; mode?: string }) => {
    setBusy("email");
    try {
      const res = await post<any>("/emails/generate", { startup_id: id, ...payload });
      toast.success("Draft generated — review it before sending");
      navigate(`/email-studio/${res.draft.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return null;

  const match = data.match;
  const jobs: any[] = data.jobs || [];
  const founders: any[] = data.founders || [];

  return (
    <div className="space-y-6">
      <Link to="/startups" className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-100">
        <ArrowLeft className="h-4 w-4" /> Back to startups
      </Link>

      <Card>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="flex gap-4">
            {data.logo_url ? (
              <img src={data.logo_url} alt="" className="h-16 w-16 rounded-2xl bg-ink-800 object-contain p-2" />
            ) : (
              <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-violet-600 text-xl font-bold text-white">
                {data.name?.slice(0, 2).toUpperCase()}
              </div>
            )}
            <div>
              <h1 className="text-2xl font-bold text-slate-50">{data.name}</h1>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                {data.industry && <Badge>{data.industry}</Badge>}
                {data.company_stage && <Badge>{data.company_stage}</Badge>}
                {data.location && (
                  <span className="flex items-center gap-1">
                    <MapPin className="h-3 w-3" /> {data.location}
                  </span>
                )}
                <span className={cn("rounded-full border px-2 py-0.5", statusTone(data.verification_status === "verified_live" ? "verified_active" : "new"))}>
                  {data.verification_status}
                </span>
                <span className={cn("rounded-full border px-2 py-0.5", hiringTone(data.hiring_status))}>
                  {HIRING_STATUS_LABELS[data.hiring_status] || data.hiring_status}
                </span>
              </div>
              {data.website && (
                <a href={data.website} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-xs text-brand-300 hover:text-brand-200">
                  <Globe className="h-3 w-3" /> {data.domain || data.website}
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" icon={Radar} onClick={research} loading={busy === "research"}>
              Research / refresh
            </Button>
            <Button variant={data.saved ? "success" : "outline"} icon={Save} onClick={toggleSave} loading={busy === "save"}>
              {data.saved ? "Saved" : "Save"}
            </Button>
            <Button icon={Mail} onClick={() => generateEmail({ mode: "founder_outreach" })} loading={busy === "email"}>
              Draft outreach
            </Button>
          </div>
        </div>

        <p className="mt-4 max-w-4xl text-sm leading-relaxed text-slate-300">{data.description || data.product || "No description captured yet."}</p>

        {data.technologies?.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-1.5">
            {data.technologies.map((t: string) => (
              <span key={t} className="rounded-full bg-ink-800 px-2.5 py-1 text-[11px] text-slate-300">
                {t}
              </span>
            ))}
          </div>
        )}

        <div className="mt-4 flex flex-wrap gap-4 border-t border-ink-700/60 pt-3 text-xs text-slate-500">
          <span className="flex items-center gap-1">
            <Briefcase className="h-3.5 w-3.5" /> {data.active_job_count} verified openings
          </span>
          <span className="flex items-center gap-1">
            <Users className="h-3.5 w-3.5" /> {data.verified_contact_count} verified contacts
          </span>
          <span>Discovered via {data.discovery_source}</span>
          <span>Researched {relativeTime(data.last_researched_at)}</span>
          <span>Jobs checked {relativeTime(data.last_job_check_at)}</span>
          <span>{data.website_verified ? "Website validated" : "Website not independently validated"}</span>
        </div>

        {data.source_urls?.length > 0 && (
          <div className="mt-3 border-t border-ink-700/60 pt-3">
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Original sources</p>
            <div className="flex flex-col gap-1">
              {data.source_urls.slice(0, 6).map((url: string) => (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate text-[11px] text-brand-300 hover:text-brand-200"
                >
                  {url} <ExternalLink className="inline h-2.5 w-2.5" />
                </a>
              ))}
            </div>
          </div>
        )}

        {data.opening_checks?.length > 0 && (
          <div className="mt-3 border-t border-ink-700/60 pt-3">
            <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              No-opening verification checks
            </p>
            <div className="space-y-1">
              {data.opening_checks.slice(-6).reverse().map((check: any, index: number) => (
                <div key={`${check.source}-${check.checked_at}-${index}`} className="rounded-lg bg-ink-850/50 px-2.5 py-1.5 text-[10px]">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-slate-300">{check.source}</span>
                    <span className="rounded-full border border-ink-600 px-1.5 py-0.5 text-slate-400">
                      {check.outcome}
                    </span>
                    <span className="text-slate-500">{formatDate(check.checked_at, true)}</span>
                  </div>
                  {check.detail && <p className="mt-0.5 text-slate-500">{check.detail}</p>}
                  {check.url && (
                    <a href={check.url} target="_blank" rel="noreferrer" className="truncate text-brand-300">
                      {check.url}
                    </a>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardTitle action={match ? <Badge className="border-brand-500/30 bg-brand-500/10 text-brand-300">{prettyStatus(match.opportunity_type)}</Badge> : undefined}>
            Fit analysis
          </CardTitle>
          {!match ? (
            <p className="text-sm text-slate-500">
              No match calculated yet. Open Best Matches and recalculate to score this company against your profile.
            </p>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-4">
                <ScoreRing score={match.score} size={76} />
                <div>
                  <p className="text-sm font-semibold text-slate-100">{match.potential_role || "Potential role"}</p>
                  <p className="text-xs text-slate-500">
                    Confidence {(match.confidence * 100).toFixed(0)}% · {match.has_active_job ? "verified vacancy present" : "no published vacancy"}
                  </p>
                </div>
              </div>

              <div className="grid gap-2 sm:grid-cols-2">
                {Object.entries(match.subscores || {}).map(([key, value]) => (
                  <div key={key}>
                    <div className="mb-1 flex items-center justify-between text-[11px]">
                      <span className="text-slate-400">{SUBSCORE_LABELS[key] || key}</span>
                      <span className="text-slate-300">{Math.round(Number(value) * 100)}%</span>
                    </div>
                    <Progress value={Number(value) * 100} />
                  </div>
                ))}
              </div>

              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Why this fits</p>
                <p className="whitespace-pre-line text-sm leading-relaxed text-slate-300">{match.explanation}</p>
              </div>

              {match.relevant_projects?.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Evidence projects</p>
                  <div className="space-y-2">
                    {match.relevant_projects.map((p: any) => (
                      <div key={p.name} className="rounded-xl border border-ink-700/70 px-3 py-2">
                        <a href={p.url} target="_blank" rel="noreferrer" className="text-sm font-medium text-slate-100 hover:text-brand-300">
                          {p.name}
                        </a>
                        <p className="text-xs text-slate-400">{p.why}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
                {match.relevant_skills?.length > 0 && (
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Matching skills</p>
                    <div className="flex flex-wrap gap-1.5">
                      {match.relevant_skills.map((s: string) => (
                        <span key={s} className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300">
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {match.skill_gaps?.length > 0 && (
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Gaps</p>
                    <div className="flex flex-wrap gap-1.5">
                      {match.skill_gaps.map((s: string) => (
                        <span key={s} className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300">
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </Card>

        <Card>
          <CardTitle>Signals</CardTitle>
          <div className="space-y-3 text-sm">
            <SignalBlock label="Recent launches" values={data.recent_launches} icon={Rocket} />
            <SignalBlock label="Growth signals" values={data.growth_signals} icon={TrendingUp} />
            <SignalBlock label="Hiring signals" values={data.hiring_signals} icon={Users} />
            <SignalBlock label="Funding" values={data.funding_information} icon={Building2} />
            {data.verification_notes && (
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Verification notes</p>
                <p className="text-xs text-slate-400">{data.verification_notes}</p>
              </div>
            )}
            {!data.recent_launches?.length && !data.growth_signals?.length && !data.funding_information?.length && (
              <p className="text-xs text-slate-500">No signals captured yet. Run research to enrich from the company website.</p>
            )}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle action={<Badge>{jobs.length}</Badge>}>Verified openings</CardTitle>
          {jobs.length === 0 ? (
            <EmptyState
              icon={Briefcase}
              title="No published vacancy"
              description="This is a potential-fit company only. Outreach would be speculative and is labelled as such."
            />
          ) : (
            <div className="space-y-2">
              {jobs.map((job) => (
                <div key={job.id} className="rounded-xl border border-ink-700/70 px-3 py-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-medium text-slate-100">{job.job_title}</p>
                      <p className="text-xs text-slate-500">
                        {job.location || "Location unlisted"} · {job.employment_type || "type unlisted"}
                      </p>
                    </div>
                    <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", statusTone(job.status))}>
                      {prettyStatus(job.status)}
                    </span>
                  </div>
                  {job.required_skills?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {job.required_skills.slice(0, 8).map((s: string) => (
                        <span key={s} className="rounded bg-ink-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                          {s}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="mt-2 flex flex-wrap gap-2">
                    {job.application_url && (
                      <a href={job.application_url} target="_blank" rel="noreferrer">
                        <Button size="sm" variant="outline" icon={ExternalLink}>
                          Apply
                        </Button>
                      </a>
                    )}
                    <Button
                      size="sm"
                      icon={Mail}
                      onClick={() => generateEmail({ job_id: job.id, mode: "job_opening" })}
                      loading={busy === "email"}
                    >
                      Draft email for this role
                    </Button>
                  </div>
                  <p className="mt-1.5 text-[10px] text-slate-600">
                    Verified {formatDate(job.last_verified_at)} · {job.verification_method}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardTitle action={<Badge>{founders.length}</Badge>}>Founders & contacts</CardTitle>
          {data.public_email && (
            <p className="mb-2 rounded-xl border border-ink-700/70 px-3 py-2 text-[11px] text-slate-300">
              Company contact address:{" "}
              <a href={`mailto:${data.public_email}`} className="text-brand-300 hover:text-brand-200">
                {data.public_email}
              </a>
              <span className="text-slate-500">
                {" "}— published address found by discovery, not a personal founder email.
              </span>
            </p>
          )}
          {founders.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No founders discovered"
              description="Run research to look for public team pages. Emails are only stored when publicly listed."
            />
          ) : (
            <div className="space-y-2">
              {founders.length === 0 && data.founder_discovery_status === "NOT_FOUND" && (
                <p className="mb-2 rounded-xl border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-[11px] leading-relaxed text-amber-200">
                  Founder discovery checked this company's public pages and found no founder
                  information (NOT_FOUND). No names were generated to fill the gap.
                </p>
              )}
              {founders.map((f) => (
                <div key={f.id} className="flex items-center gap-3 rounded-xl border border-ink-700/70 px-3 py-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-ink-800 text-xs font-bold text-brand-300">
                    {f.name?.slice(0, 2).toUpperCase()}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-100">{f.name}</p>
                    <p className="truncate text-xs text-slate-500">
                      {f.designation}
                      <span className="ml-1.5 text-[9px] uppercase tracking-wide text-slate-500">
                        · {(f.verification_status || "UNVERIFIED").replace("_", " ")}
                      </span>
                    </p>
                    <p className="truncate text-[10px] text-slate-600">
                      {f.email_available ? f.public_email : "No public email — you can add a personally verified one"}
                    </p>
                    {f.evidence_url && (
                      <a
                        href={f.evidence_url}
                        target="_blank"
                        rel="noreferrer"
                        className="truncate text-[10px] text-brand-300 hover:text-brand-200"
                        title={f.evidence_excerpt || ""}
                      >
                        {f.evidence_url.replace(/^https?:\/\//, "").slice(0, 46)}
                      </a>
                    )}
                  </div>
                  {f.email_available && <BadgeCheck className="h-4 w-4 text-emerald-400" />}
                  <Button
                    size="sm"
                    variant="outline"
                    icon={Mail}
                    onClick={() => generateEmail({ founder_id: f.id, mode: "founder_outreach" })}
                    loading={busy === "email"}
                  >
                    Email
                  </Button>
                </div>
              ))}
              <Link to="/founders" className="mt-2 inline-flex items-center gap-1 text-xs text-brand-300 hover:text-brand-200">
                Manage founder contacts <Sparkles className="h-3 w-3" />
              </Link>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

function SignalBlock({ label, values, icon: Icon }: { label: string; values?: any[]; icon: any }) {
  if (!values?.length) return null;
  return (
    <div>
      <p className="mb-1 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
        <Icon className="h-3 w-3" /> {label}
      </p>
      <ul className="space-y-0.5 text-xs text-slate-400">
        {values.slice(0, 4).map((v: any, i: number) => (
          <li key={i}>• {typeof v === "string" ? v : JSON.stringify(v)}</li>
        ))}
      </ul>
    </div>
  );
}
