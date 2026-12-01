import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Briefcase, Eye, Mail, Radar, X } from "lucide-react";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { cn, prettyStatus, qualityTone, QUALITY_LABELS, recommendationTone, RECOMMENDATION_LABELS, relativeTime, scoreTone } from "../lib/format";
import type { JobMatch, StartupMatch } from "../lib/types";
import { Badge, Button, ScoreRing } from "./ui";

export function StartupMatchCard({ match, onChanged }: { match: StartupMatch; onChanged?: () => void }) {
  const toast = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState("");

  const setStatus = async (status: "saved" | "dismissed" | "new") => {
    setBusy(status);
    try {
      if (status === "saved") await post(`/matches/${match.id}/save`);
      else await post(`/matches/${match.id}/status`, { status });
      toast.success(status === "saved" ? "Saved to your shortlist" : `Marked ${status}`);
      onChanged?.();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const draft = async (founderId?: string) => {
    setBusy(founderId ? `email-${founderId}` : "email");
    try {
      const res = await post<any>("/emails/generate", {
        startup_id: match.startup_id,
        founder_id: founderId,
        mode: founderId ? "founder_outreach" : match.has_active_job ? "job_opening" : "founder_outreach",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
      else navigate("/email-studio");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const findFounders = async () => {
    setBusy("research");
    try {
      const res = await get<any>(`/startups/${match.startup_id}/research`, { refresh: true });
      toast.success(
        `Found ${res.founders?.founders ?? 0} founder(s)${res.startup?.public_email ? ` & ${res.startup.public_email}` : ""}.`,
      );
      onChanged?.();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const contacts = match.contacts;
  const founders = contacts?.founders || [];

  return (
    <div className="surface flex flex-col gap-3 p-4">
      <div className="flex items-start gap-3">
        <ScoreRing score={match.score} size={58} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Link to={`/startups/${match.startup_id}`} className="truncate text-sm font-semibold text-slate-100 hover:text-brand-300">
              {match.startup?.name || "Startup"}
            </Link>
            {match.status !== "new" && <Badge>{prettyStatus(match.status)}</Badge>}
            {match.is_new && <Badge className="border-brand-500/30 bg-brand-500/10 text-brand-300">New</Badge>}
          </div>
          <p className="truncate text-xs text-slate-500">
            {match.potential_role || "Potential fit"} · {match.startup?.industry || "technology"}
            {match.startup?.location ? ` · ${match.startup.location}` : ""}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px]">
            <span className={cn("font-semibold", scoreTone(match.score).text)}>{Math.round(match.score)}% fit</span>
            <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", qualityTone(match.quality_tier))}>
              {QUALITY_LABELS[match.quality_tier] || match.quality_tier}
            </span>
            <span className="text-slate-500">confidence {(match.confidence * 100).toFixed(0)}%</span>
            {match.has_active_job ? (
              <span className="flex items-center gap-1 text-emerald-400">
                <Briefcase className="h-3 w-3" /> {match.active_job_count} verified opening(s)
              </span>
            ) : (
              <span className="flex items-center gap-1 text-amber-400">
                <Eye className="h-3 w-3" /> potential fit
              </span>
            )}
          </div>
        </div>
      </div>

      <p className="line-clamp-3 text-xs leading-relaxed text-slate-400">{match.explanation}</p>

      {match.quality_reasons?.length > 0 && (
        <ul className="space-y-0.5 text-[11px] text-slate-400">
          {match.quality_reasons.slice(0, 3).map((reason) => (
            <li key={reason}>• {reason}</li>
          ))}
        </ul>
      )}
      {match.evidence_gaps?.length > 0 && (
        <p className="text-[10px] text-amber-300">Evidence gaps: {match.evidence_gaps.slice(0, 3).join("; ")}</p>
      )}

      {match.relevant_skills?.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {match.relevant_skills.slice(0, 7).map((s) => (
            <span key={s} className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">
              {s}
            </span>
          ))}
          {match.skill_gaps?.slice(0, 3).map((s) => (
            <span key={s} className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
              gap: {s}
            </span>
          ))}
        </div>
      )}

      <div className="rounded-xl border border-ink-700/60 bg-ink-850/40 px-3 py-2 text-[11px]">
        <div className="mb-1 flex items-center justify-between gap-2">
          <span className="font-semibold uppercase tracking-wide text-slate-400">Founders &amp; emails</span>
          {(!founders.length || !contacts?.has_contact) && (
            <button
              type="button"
              onClick={findFounders}
              disabled={busy === "research"}
              className="inline-flex items-center gap-1 text-[10px] font-medium text-brand-300 hover:text-brand-200 disabled:opacity-50"
            >
              <Radar className="h-3 w-3" />
              {busy === "research" ? "Scanning…" : founders.length ? "Refresh contacts" : "Find founders"}
            </button>
          )}
        </div>
        {founders.length > 0 ? (
          <div className="space-y-1.5">
            {founders.slice(0, 3).map((f) => (
              <div key={f.id} className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-slate-200">
                    {f.name}
                    {f.designation ? <span className="text-slate-500"> · {f.designation}</span> : null}
                  </p>
                  <p className={cn("truncate text-[10px]", f.email ? "text-emerald-300" : "text-slate-500")}>
                    {f.email || "No public email"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => draft(f.id)}
                  disabled={busy === `email-${f.id}`}
                  className="shrink-0 rounded-md border border-ink-700 px-2 py-0.5 text-[10px] text-slate-200 hover:border-brand-500/50 hover:text-brand-200"
                >
                  {busy === `email-${f.id}` ? "…" : "Email"}
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-[10px] text-slate-500">No founders scanned yet for this startup.</p>
        )}
        {contacts?.company_email && (
          <p className="mt-1.5 truncate border-t border-ink-700/50 pt-1 text-[10px] text-emerald-300">
            Company mail: {contacts.company_email}
          </p>
        )}
      </div>

      <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-ink-700/60 pt-3">
        <Link to={`/startups/${match.startup_id}`}>
          <Button size="sm" variant="secondary">
            Details
          </Button>
        </Link>
        <Button size="sm" icon={Mail} onClick={() => draft()} loading={busy === "email"}>
          Draft email
        </Button>
        <Button
          size="sm"
          variant={match.status === "saved" ? "success" : "outline"}
          onClick={() => setStatus("saved")}
          loading={busy === "saved"}
        >
          Save
        </Button>
        <Button
          size="sm"
          variant="ghost"
          icon={X}
          onClick={() => setStatus("dismissed")}
          loading={busy === "dismissed"}
          className="ml-auto text-slate-500 hover:text-rose-300"
        >
          Dismiss
        </Button>
      </div>
      <p className="text-[10px] text-slate-600">Calculated {relativeTime(match.calculated_at)} · {match.ai_mode}</p>
    </div>
  );
}

export function JobMatchCard({ match, onChanged }: { match: JobMatch; onChanged?: () => void }) {
  const toast = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState("");

  const draft = async () => {
    setBusy("email");
    try {
      const res = await post<any>("/emails/generate", {
        startup_id: match.startup_id,
        job_id: match.job_id,
        mode: "job_opening",
      });
      if (res.draft) navigate(`/email-studio/${res.draft.id}`);
      else navigate("/email-studio");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div className="surface flex flex-col gap-3 p-4">
      <div className="flex items-start gap-3">
        <ScoreRing score={match.score} size={58} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-slate-100">{match.job?.job_title || "Role"}</p>
          <p className="truncate text-xs text-slate-500">
            {match.job?.company_name} · {match.job?.location || "Location unlisted"}
            {match.job?.is_remote ? " · Remote" : ""}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px]">
            <span className={cn("font-semibold", scoreTone(match.score).text)}>{Math.round(match.score)}% fit</span>
            <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", recommendationTone(match.recommendation_status))}>
              {RECOMMENDATION_LABELS[match.recommendation_status] || match.recommendation_status}
            </span>
            <span className={cn("rounded-full border px-2 py-0.5 text-[10px]", qualityTone(match.quality_tier))}>
              {QUALITY_LABELS[match.quality_tier] || match.quality_tier}
            </span>
            {match.has_vacancy ? (
              <span className="text-emerald-400">verified vacancy</span>
            ) : (
              <span className="text-amber-400">announcement only</span>
            )}
            <span className="text-slate-500">{match.job?.employment_type}</span>
          </div>
        </div>
      </div>

      <p className="line-clamp-2 text-xs text-slate-400">{match.explanation}</p>

      <div className="flex flex-wrap gap-1">
        {match.matched_skills?.slice(0, 7).map((s) => (
          <span key={s} className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">
            {s}
          </span>
        ))}
        {match.missing_skills?.slice(0, 3).map((s) => (
          <span key={s} className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
            gap: {s}
          </span>
        ))}
      </div>

      <div className="flex flex-wrap gap-2 text-[10px] text-slate-500">
        <span>experience: {match.required_experience_years != null ? `${match.required_experience_years}+ yrs` : "not stated"}</span>
        <span>graduation: {match.graduation_eligible === true ? "2027 eligible" : match.graduation_eligible === false ? "mismatch" : "not stated"}</span>
        <span>location: {match.location_eligible ? "compatible" : "not preferred"}</span>
        <span>role: {match.role_family}</span>
      </div>

      <ul className="space-y-0.5 text-[10px] text-slate-400">
        {(match.recommendation_status === "rejected" ? match.rejection_reasons : match.recommendation_reasons)
          ?.slice(0, 3)
          .map((reason) => (
            <li key={reason}>• {reason}</li>
          ))}
      </ul>

      <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-ink-700/60 pt-3">
        {match.job?.application_url && (
          <a href={match.job.application_url} target="_blank" rel="noreferrer">
            <Button size="sm" variant="secondary">
              Apply at source
            </Button>
          </a>
        )}
        <Button size="sm" icon={Mail} onClick={draft} loading={busy === "email"}>
          Draft email
        </Button>
      </div>
    </div>
  );
}
