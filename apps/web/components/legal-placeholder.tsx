export function LegalPlaceholder({ title }: { title: string }) {
  return (
    <main className="legal">
      <p className="kicker">Placeholder · needs legal review</p>
      <h1>{title}</h1>
      <p>This page has not been written yet. It must be completed and reviewed before Ledgerline opens to the public.</p>
      <p>Ledgerline is a research tool. Nothing in it is investment advice.</p>
      <p><a href="/sign-in">Back to sign in</a></p>
    </main>
  );
}
