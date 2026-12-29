import { ArchitectureMap } from "@/components/ArchitectureMap";

export default function SystemPage() {
  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <p className="font-heading text-xs tracking-[0.25em] text-primary uppercase">Live topology</p>
      <h1 className="font-heading text-4xl tracking-tight">System</h1>
      <p className="max-w-2xl text-sm text-muted-foreground">
        Boxes and arrows come from the real mesh topology. Green is healthy, red is failing,
        amber is a caller of something that is failing. Click a box for purpose, errors, and logs.
      </p>
      <ArchitectureMap />
    </div>
  );
}
