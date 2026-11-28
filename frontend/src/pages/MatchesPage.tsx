import { useState } from "react";
import { Link } from "react-router-dom";
import { Briefcase, RefreshCw, Sparkles } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { StartupMatchCard, JobMatchCard } from "../components/MatchCards";
import {
  Button,
  EmptyState,
  ErrorState,
  PageHeader,
  SkeletonCards,
  Tabs,
} from "../components/ui";

export default function MatchesPage() {
  const toast = useToast();
  const [type, setType] = useState("all");
  const [minScore, setMinScore] = useState(20);
  const [quality, setQuality] = useState("moderate");
  const [recommendedOnly, setRecommendedOnly] = useState(true);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  const { data, loading, error, reload } = useApi<any>(
    () => get("/matches", { type, min_score: minScore, quality, recommended_only: recommendedOnly, status: status || undefined }),
    [type, minScore, quality, recommendedOnly, status],
  );

  const recalculate = async () => {
    setBusy(true);
    try {
      const stats = await post<any>("/matches/recalculate");
      toast.success(
        `Recalculated ${stats.startup_matches} startup fits and ${stats.job_matches} job matches (${stats.new_strong} strong new).`,
      );
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const startupMatches = data?.startup_matches || [];
  const jobMatches = data?.job_matches || [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Best Matches"
        description="Weighted, interpretable fit scores. A score is a fit indicator — never a probability of being hired."
        actions={
          <Button icon={RefreshCw} onClick={recalculate} loading={busy}>
            Recalculate
          </Button>
        }
      />

      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <Tabs
          items={[
            { key: "all", label: "All" },
            { key: "startup", label: "Startup fits", count: startupMatches.length },
            { key: "job", label: "Job matches", count: jobMatches.length },
          ]}
          value={type}
          onChange={setType}
        />
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
          <label className="flex items-center gap-2">
            Min score
            <input
              type="range"
              min={0}
              max={90}
              step={5}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="accent-brand-500"
            />
            <span className="w-8 text-slate-200">{minScore}</span>
          </label>
          <select className="input h-8 w-36 py-1 text-xs" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Any status</option>
            <option value="new">New</option>
            <option value="saved">Saved</option>
            <option value="contacted">Contacted</option>
            <option value="dismissed">Dismissed</option>
          </select>
          <label className="flex items-center gap-2">
            Fit quality
            <select className="input h-8 w-36 py-1 text-xs" value={quality} onChange={(e) => setQuality(e.target.value)}>
              <option value="moderate">Moderate or better</option>
              <option value="strong">Strong or better</option>
              <option value="excellent">Excellent only</option>
              <option value="weak">Include weak</option>
              <option value="not_relevant">Everything</option>
            </select>
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={recommendedOnly}
              onChange={(e) => setRecommendedOnly(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-ink-600 bg-ink-900"
            />
            Fresher-relevant jobs only
          </label>
        </div>
      </div>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : startupMatches.length === 0 && jobMatches.length === 0 ? (
        <EmptyState
          icon={Sparkles}
          title="No matches yet"
          description="Make sure your profile has skills, then run discovery and recalculate. Matches are generated for every tracked startup."
          action={
            <div className="flex gap-2">
              <Link to="/profile">
                <Button variant="secondary">Update profile</Button>
              </Link>
              <Button icon={RefreshCw} onClick={recalculate} loading={busy}>
                Calculate matches
              </Button>
            </div>
          }
        />
      ) : (
        <div className="space-y-6">
          {startupMatches.length > 0 && (
            <section>
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-400">
                <Sparkles className="h-4 w-4 text-brand-300" /> Startup fits
              </h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {startupMatches.map((m: any) => (
                  <StartupMatchCard key={m.id} match={m} onChanged={reload} />
                ))}
              </div>
            </section>
          )}

          {jobMatches.length > 0 && (
            <section>
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-400">
                <Briefcase className="h-4 w-4 text-violet-300" /> Verified job matches
              </h2>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {jobMatches.map((m: any) => (
                  <JobMatchCard key={m.id} match={m} onChanged={reload} />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
