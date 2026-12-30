export function PageHeader({
  title,
  children,
}: {
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <header className="space-y-1">
      <h1 className="font-heading text-pretty text-2xl tracking-tight sm:text-3xl">{title}</h1>
      {children ? <p className="max-w-2xl text-pretty text-sm text-muted-foreground">{children}</p> : null}
    </header>
  );
}
