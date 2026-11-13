export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-zinc-50 dark:bg-zinc-950">
      <h1 className="text-4xl font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
        Receipt Tracker
      </h1>
      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        Hello world - deployed by ArgoCD on EKS from a CI commit
      </p>
    </main>
  );
}
