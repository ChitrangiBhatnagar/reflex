import { Badge } from "@/components/ui/badge";
import { labelService } from "@/lib/labels";

export type ProposedFixParams = {
  diff?: string;
  patch_ok?: boolean;
  summary?: string;
  error?: string;
  pr_title?: string;
  pr_body?: string;
  test?: { ok?: boolean; stdout?: string; stderr?: string };
};

function diffLineClass(line: string): string {
  if (line.startsWith("+++") || line.startsWith("---")) return "text-muted-foreground";
  if (line.startsWith("+")) return "text-healthy";
  if (line.startsWith("-")) return "text-destructive";
  if (line.startsWith("@@")) return "text-anomaly";
  return "text-muted-foreground";
}

export function proposedPrTitle(service: string, params?: ProposedFixParams | null): string {
  return params?.pr_title || `Fix ${labelService(service)} HTTP errors`;
}

export function proposedPrBody(
  incidentId: string,
  service: string,
  params?: ProposedFixParams | null,
): string {
  if (params?.pr_body) return params.pr_body;
  const summary = (params?.summary || "").trim();
  const tests = params?.patch_ok
    ? "Tests were run on this patch and passed."
    : params?.patch_ok === false
      ? "Tests were run on this patch and did not pass. Medic will not open a PR until they pass."
      : "Tests have not been recorded on this patch.";
  return [
    summary || "Proposed by Reflex Strategist. Review the diff before approval.",
    "",
    `Service: ${service}`,
    `Incident: ${incidentId}`,
    tests,
    "This pull request is not merged automatically.",
  ].join("\n");
}

export function ProposedFix({
  incidentId,
  service,
  actionType,
  params,
  incidentSummary,
}: {
  incidentId: string;
  service: string;
  actionType: string;
  params?: ProposedFixParams | null;
  incidentSummary?: string;
}) {
  const isPatch = actionType === "apply_code_patch";
  const title = proposedPrTitle(service, params);
  const body = proposedPrBody(incidentId, service, params);
  const diff = (params?.diff || "").trim();
  const connectionOutage =
    /connection attempts failed|unreachable|connecterror|name or service not known/i.test(
      `${params?.error || ""} ${params?.summary || ""} ${params?.pr_body || ""} ${incidentSummary || ""}`,
    );

  if (!isPatch) {
    return null;
  }

  return (
    <section className="space-y-3 border border-border bg-background/40 p-4">
      {!diff || params?.patch_ok !== true ? (
        <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {connectionOutage
            ? "This incident looks like catalog-svc was unreachable (connection failed), not a code change. A GitHub PR cannot fix an outage, and no patch was produced."
            : "There is no applyable diff, or tests did not pass. Approve is blocked until Medic has a real passing patch."}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-heading text-base">Proposed pull request</h3>
        {params?.patch_ok === true ? (
          <Badge variant="outline" className="text-healthy">
            Tests passed
          </Badge>
        ) : (
          <Badge variant="outline" className="text-destructive">
            Tests did not pass
          </Badge>
        )}
      </div>
      <div>
        <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Title</p>
        <p className="font-heading text-lg">{title}</p>
      </div>
      <div>
        <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Description</p>
        <pre className="mt-1 whitespace-pre-wrap font-sans text-sm text-muted-foreground">{body}</pre>
      </div>
      {params?.error ? (
        <p className="font-mono text-xs text-destructive">{params.error}</p>
      ) : null}
      <div>
        <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Diff</p>
        {diff ? (
          <pre className="mt-2 max-h-[28rem] overflow-auto bg-black/40 p-3 font-mono text-[11px] leading-5">
            {diff.split("\n").map((line, i) => (
              <span key={`${i}-${line.slice(0, 24)}`} className={`block ${diffLineClass(line)}`}>
                {line || " "}
              </span>
            ))}
          </pre>
        ) : (
          <p className="mt-2 text-sm text-destructive">
            No patch was produced. Do not approve a GitHub PR until a real diff is here.
          </p>
        )}
      </div>
      {params?.test?.stdout || params?.test?.stderr ? (
        <details>
          <summary className="cursor-pointer text-xs text-muted-foreground">Test output</summary>
          <pre className="mt-2 max-h-40 overflow-auto font-mono text-[11px] text-muted-foreground">
            {params.test?.stdout || params.test?.stderr}
          </pre>
        </details>
      ) : null}
    </section>
  );
}
