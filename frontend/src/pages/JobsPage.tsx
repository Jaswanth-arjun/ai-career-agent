import { useState } from "react";
import { Briefcase, ExternalLink, Mail, MapPin, Search, ShieldCheck } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, formatDate, prettyStatus, qualityTone, QUALITY_LABELS, recommendationTone, RECOMMENDATION_LABELS, relativeTime, scoreTone, statusTone } from "../lib/format";
import { useNavigate } from "react-router-dom";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageHeader,
  ScoreRing,
  SkeletonCards,
} from "../components/ui";

export default function JobsPage() {
  const toast = useToast();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("verified_active");
  const [remote, setRemote] = useState("any");
  const [recommendation, setRecommendation] = useState("recommended");
  const [matchedOnly, setMatchedOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [detail, setDetail] = useState<any | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [busy, setBusy] = useState("");

  const { data, loading, error, reload } = useApi<any>(
    () =>
      get("/jobs", {
        q: q || undefined,
        status: status || undefined,
        remote: remote === "any" ? undefined : remote === "remote",
        recommendation,
        matched_only: matchedOnly || undefined,
        page,
        page_size: 20,
      }),
    [q, status, remote, recommendation, matchedOnly, page],
  );

  const openDetail = async (id: string) => {
    setLoadingDetail(true);
    try {
      const job = await get<any>(`/jobs/${id}`);
      setDetail(job);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setLoadingDetail(false);
    }
  };

  const draft = async (job: any) => {
    setBusy("email");
    try {
      const res = await post<any>("/emails/generate", {
        startup_id: job.startup_id,
        job_id: job.id,
        mode: "job_opening",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Active Job Openings"
        description="Only roles verified at the source are shown here. Hiring announcements stay clearly labelled as unverified."
      />

      <Card className="p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
          <div className="flex-1">
            <Field label="Search">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                <input
                  className="input pl-9"
                  value={q}
                  onChange={(e) => {
                    setQ(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Title, company or location"
                />
              </div>
            </Field>
          </div>
          <div className="w-full lg:w-52">
            <Field label="Status">
              <select className="input" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
                <option value="verified_active">Verified active</option>
                <option value="hiring_announcement">Hiring announcements</option>
                <option value="all">All statuses</option>
              </select>
            </Field>
          </div>
          <div className="w-full lg:w-40">
            <Field label="Remote">
              <select className="input" value={remote} onChange={(e) => { setRemote(e.target.value); setPage(1); }}>
                <option value="any">Any</option>
                <option value="remote">Remote only</option>
                <option value="onsite">On-site / hybrid</option>
              </select>
            </Field>
          </div>
          <div className="w-full lg:w-56">
            <Field label="Fresher relevance">
              <select
                className="input"
                value={recommendation}
                onChange={(e) => {
                  setRecommendation(e.target.value);
                  setPage(1);
                }}
              >
                <option value="recommended">Recommended only</option>
                <option value="caution">Recommended + caution</option>
                <option value="all">All roles</option>
                <option value="rejected">Rejected (why not)</option>
              </select>
            </Field>
          </div>
          <label className="flex items-center gap-2 pb-2 text-sm text-slate-300">
            <input
              type="checkbox"
              checked={matchedOnly}
              onChange={(e) => { setMatchedOnly(e.target.checked); setPage(1); }}
              className="h-4 w-4 rounded border-ink-600 bg-ink-900"
            />
            Matched only
          </label>
        </div>
      </Card>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Briefcase}
          title="No openings found"
          description="Run discovery to pull live roles from Greenhouse, Lever, Ashby, Remotive and Arbeitnow."
        />
      ) : (
        <>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>{data.total} openings</span>
            <span>Page {data.page} of {data.pages}</span>
          </div>
          <div className="grid gap-3 lg:grid-cols-2">
            {data.items.map((job: any) => (
              <Card key={job.id} className="flex flex-col gap-3">
                <div className="flex items-start gap-3">
                  {job.match ? (
                    <ScoreRing score={job.match.score} size={54} />
                  ) : (
                    <div className="flex h-[54px] w-[54px] items-center justify-center rounded-full border border-ink-700 text-slate-600">
                      <Briefcase className="h-5 w-5" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-100">{job.job_title}</p>
                    <p className="truncate text-xs text-slate-500">{job.company_name}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      {job.location && (
                        <span className="flex items-center gap-1">
                          <MapPin className="h-3 w-3" /> {job.location}
                        </span>
                      )}
                      {job.is_remote && <Badge className="border-brand-500/30 bg-brand-500/10 text-brand-300">Remote</Badge>}
                      {job.employment_type && <span>{job.employment_type}</span>}
                      <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", statusTone(job.status))}>
                        {prettyStatus(job.status)}
                      </span>
                    </div>
                  </div>
                  {job.match && (
                    <span className={cn("text-sm font-bold", scoreTone(job.match.score).text)}>
                      {Math.round(job.match.score)}%
                    </span>
                  )}
                </div>

                <div className="flex flex-wrap gap-1">
                  {(job.required_skills || []).slice(0, 8).map((s: string) => (
                    <span
                      key={s}
                      className={cn(
                        "rounded-full px-2 py-0.5 text-[10px]",
                        job.match?.matched_skills?.includes(s)
                          ? "bg-emerald-500/10 text-emerald-300"
                          : "bg-ink-800 text-slate-300",
                      )}
                    >
                      {s}
                    </span>
                  ))}
                </div>

                {job.match && (
                  <div className="rounded-xl border border-ink-700/60 bg-ink-850/40 p-2.5 text-[11px]">
                    <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                      <span className={cn("rounded-full border px-2 py-0.5", recommendationTone(job.match.recommendation_status))}>
                        {RECOMMENDATION_LABELS[job.match.recommendation_status] || job.match.recommendation_status}
                      </span>
                      <span className={cn("rounded-full border px-2 py-0.5", qualityTone(job.match.quality_tier))}>
                        {QUALITY_LABELS[job.match.quality_tier] || job.match.quality_tier}
                      </span>
                      <span className="rounded-full bg-ink-800 px-2 py-0.5 capitalize">
                        {job.match.role_family?.replace("_", " ")}
                      </span>
                      <span className="rounded-full bg-ink-800 px-2 py-0.5 capitalize">
                        {job.match.seniority_level?.replace("_", " ")}
                      </span>
                      <span className="rounded-full bg-ink-800 px-2 py-0.5">
                        {job.match.required_experience_years != null
                          ? `${job.match.required_experience_years}+ yrs`
                          : "experience not stated"}
                      </span>
                      <span className={cn(
                        "rounded-full border px-2 py-0.5",
                        job.match.graduation_eligible === true
                          ? "border-emerald-500/30 text-emerald-300"
                          : job.match.graduation_eligible === false
                            ? "border-rose-500/30 text-rose-300"
                            : "border-slate-500/30 text-slate-400",
                      )}>
                        {job.match.graduation_eligible === true
                          ? "2027 eligible"
                          : job.match.graduation_eligible === false
                            ? "graduation mismatch"
                            : "graduation not stated"}
                      </span>
                      <span className="rounded-full bg-ink-800 px-2 py-0.5 capitalize">
                        {job.match.employment_category?.replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-slate-400">
                      <span className="text-slate-300">Experience requirement:</span>{" "}
                      {job.experience_required || "not stated"}
                    </p>
                    <p className="text-slate-400">
                      <span className="text-slate-300">Graduation eligibility:</span>{" "}
                      {job.graduation_eligibility || "not stated"}
                    </p>
                    <p className="text-slate-400">
                      <span className="text-slate-300">Location:</span>{" "}
                      {job.match.location_eligible ? "compatible" : "not a preferred location"}
                    </p>
                    <ul className="mt-1 space-y-0.5 text-slate-400">
                      {(job.match.recommendation_status === "rejected"
                        ? job.match.rejection_reasons
                        : job.match.recommendation_reasons
                      )?.slice(0, 4).map((reason: string) => (
                        <li key={reason}>• {reason}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-ink-700/60 pt-3">
                  <Button size="sm" variant="secondary" onClick={() => openDetail(job.id)} loading={loadingDetail && detail?.id !== job.id}>
                    View role
                  </Button>
                  {job.application_url && (
                    <a href={job.application_url} target="_blank" rel="noreferrer">
                      <Button size="sm" variant="outline" icon={ExternalLink}>
                        Apply
                      </Button>
                    </a>
                  )}
                  <Button size="sm" icon={Mail} onClick={() => draft(job)} loading={busy === "email"}>
                    Draft email
                  </Button>
                  <span className="ml-auto flex items-center gap-1 text-[10px] text-slate-600">
                    <ShieldCheck className="h-3 w-3" /> verified {relativeTime(job.last_verified_at)}
                  </span>
                </div>
              </Card>
            ))}
          </div>

          <div className="flex items-center justify-center gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <span className="text-xs text-slate-500">{page} / {data.pages}</span>
            <Button variant="outline" size="sm" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        </>
      )}

      <Modal open={Boolean(detail)} title={detail?.job_title || "Role"} onClose={() => setDetail(null)} wide>
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span className="font-medium text-slate-200">{detail.company_name}</span>
              {detail.location && <span>· {detail.location}</span>}
              {detail.employment_type && <span>· {detail.employment_type}</span>}
              <span className="rounded-full border border-emerald-500/30 px-2 py-0.5 text-[10px] text-emerald-300">
                {prettyStatus(detail.status)}
              </span>
            </div>
            {detail.match && (
              <div className="rounded-xl border border-brand-500/30 bg-brand-500/5 p-3 text-xs text-brand-100">
                <p className="font-semibold">
                  Match: {Math.round(detail.match.score)}% ·{" "}
                  {RECOMMENDATION_LABELS[detail.match.recommendation_status] || detail.match.recommendation_status} ·{" "}
                  {QUALITY_LABELS[detail.match.quality_tier] || detail.match.quality_tier}
                </p>
                <p className="mt-1 whitespace-pre-line text-slate-300">{detail.match.explanation}</p>
                <div className="mt-2 space-y-1 text-slate-300">
                  <p>Experience requirement: {detail.experience_required || "not stated"}</p>
                  <p>Graduation eligibility: {detail.graduation_eligibility || "not stated"}</p>
                  <p>
                    Role family: {detail.match.role_family} · seniority: {detail.match.seniority_level} ·{" "}
                    employment: {detail.match.employment_category}
                  </p>
                  {(detail.match.recommendation_status === "rejected"
                    ? detail.match.rejection_reasons
                    : detail.match.recommendation_reasons
                  )?.map((reason: string) => (
                    <p key={reason}>• {reason}</p>
                  ))}
                </div>
              </div>
            )}
            <div>
              <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Requirements</p>
              <div className="flex flex-wrap gap-1">
                {(detail.required_skills || []).map((s: string) => (
                  <span key={s} className="rounded-full bg-ink-800 px-2 py-0.5 text-[11px] text-slate-300">
                    {s}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Description</p>
              <p className="whitespace-pre-line text-sm leading-relaxed text-slate-300">
                {detail.job_description || "No description captured from the source."}
              </p>
            </div>
            <p className="text-[11px] text-slate-500">
              Last verified {formatDate(detail.last_verified_at, true)} via {detail.verification_method} · source {detail.source}
            </p>
          </div>
        )}
      </Modal>
    </div>
  );
}
