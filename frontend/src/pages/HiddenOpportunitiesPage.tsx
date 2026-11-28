import { useState } from "react";
import { Link } from "react-router-dom";
import { Eye, Info, RefreshCw, Rocket } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { errorMessage, get, post } from "../lib/api";
import { useToast } from "../context/ToastContext";
import { StartupMatchCard } from "../components/MatchCards";
import { Button, EmptyState, ErrorState, PageHeader, SkeletonCards } from "../components/ui";

export default function HiddenOpportunitiesPage() {
  const toast = useToast();
  const [minScore, setMinScore] = useState(30);
  const [quality, setQuality] = useState("moderate");
  const [busy, setBusy] = useState(false);

  const { data, loading, error, reload } = useApi<any>(
    () => get("/matches/hidden-opportunities", { min_score: minScore, quality }),
    [minScore, quality],
  );

  const recalculate = async () => {
    setBusy(true);
    try {
      const stats = await post<any>("/matches/recalculate");
      toast.success(`Recalculated ${stats.startup_matches} startup fits.`);
      await reload();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Hidden Opportunities"
        description="Companies with no verified published vacancy that still look like a strong fit for your profile."
        actions={
          <Button variant="secondary" icon={RefreshCw} onClick={recalculate} loading={busy}>
            Recalculate
          </Button>
        }
      />

      <div className="flex items-start gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/5 px-4 py-3 text-sm text-amber-100">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
        <p>
          {data?.disclaimer ||
            "These companies have no verified published vacancy. Recommendations describe a potential fit only and never claim that the company is hiring."}
        </p>
      </div>

      <label className="flex items-center gap-3 text-xs text-slate-400">
        Minimum fit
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

      <label className="flex items-center gap-2 text-xs text-slate-400">
        Evidence quality
        <select className="input h-8 w-48 py-1 text-xs" value={quality} onChange={(e) => setQuality(e.target.value)}>
          <option value="moderate">Moderate or better</option>
          <option value="strong">Strong or better</option>
          <option value="excellent">Excellent only</option>
          <option value="weak">Include weak</option>
        </select>
      </label>

      {loading && !data ? (
        <SkeletonCards count={6} />
      ) : error && !data ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items?.length ? (
        <EmptyState
          icon={Eye}
          title="No hidden opportunities at this threshold"
          description="Lower the minimum score, run discovery to add more companies, or recalculate after updating your profile."
          action={
            <div className="flex gap-2">
              <Link to="/startups">
                <Button variant="secondary" icon={Rocket}>
                  Discover startups
                </Button>
              </Link>
              <Button icon={RefreshCw} onClick={recalculate} loading={busy}>
                Recalculate
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.items.map((m: any) => (
            <StartupMatchCard key={m.id} match={m} onChanged={reload} />
          ))}
        </div>
      )}
    </div>
  );
}
