import { firstSentence, labelAgent, labelService, labelStep } from "@/lib/labels";
import type { AgentEvent } from "@/lib/types";

export type StoryKind = "llm" | "rules";

export function storyKind(ev: AgentEvent): StoryKind {
  const evidence = (ev.evidence || {}) as Record<string, unknown>;
  const llm = evidence.llm;
  if (llm && typeof llm === "object") {
    const source = (llm as { source?: string }).source;
    if (source === "model") return "llm";
  }
  return "rules";
}

export function examinedService(ev: AgentEvent): string | null {
  const evidence = (ev.evidence || {}) as Record<string, unknown>;
  const output = (ev.output || {}) as Record<string, unknown>;
  const fromOut = output.service;
  if (typeof fromOut === "string") return fromOut;
  const fromEv = evidence.service;
  if (typeof fromEv === "string") return fromEv;
  return null;
}

export function storyLookedAt(ev: AgentEvent): string {
  const evidence = (ev.evidence || {}) as Record<string, unknown>;
  if (typeof evidence.http_status === "number") {
    return `HTTP ${evidence.http_status} from the shop path`;
  }
  if (Array.isArray(evidence.http_errors) && evidence.http_errors[0]) {
    return "A real HTTP error from a mesh service (not a chaos status page)";
  }
  if (typeof evidence.log_excerpt === "string" && evidence.log_excerpt.trim()) {
    return "Container logs for the blamed service";
  }
  if (typeof evidence.commits === "string" && evidence.commits.trim()) {
    return "Recent git commits on that service";
  }
  if (evidence.patch_ok === true || evidence.patch_ok === false) {
    return "A proposed code diff and the service tests";
  }
  return "Live signals from the mesh";
}

export function storyConcluded(ev: AgentEvent): string {
  const text = firstSentence(ev.reasoning, 220);
  if (text) return text;
  return `${labelAgent(ev.agent_name)} ${labelStep(ev.step_type).toLowerCase()}.`;
}

export function storyNext(ev: AgentEvent): string {
  const step = ev.step_type;
  if (step === "signal") return "Group those signals into one incident.";
  if (step === "correlation") return "Name the failing component.";
  if (step === "diagnosis") return "Pick a fix and test it if it is a code change.";
  if (step === "plan") return "A human must approve risky work.";
  if (step === "approval_request") return "Approve or reject in this demo.";
  if (step === "approval_decided") return "Medic carries out the approved action.";
  if (step === "action") return "Auditor checks whether the shop recovered.";
  if (step === "verification") return "If it is still broken, plan again.";
  return "Watch the next agent.";
}

export function highlightFromEvents(events: AgentEvent[]): string | null {
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const svc = examinedService(events[i]);
    if (svc) return svc;
  }
  return null;
}
