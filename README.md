# pitstop

**pitstop is a DORA dashboard that measures its own delivery pipeline.**

It reads the git history of this repo and of its deployment repo. From that history it works out:
- every deploy
- which commits each deploy shipped
- which deploys failed, and how long they took to fix

It then shows the four [DORA metrics](https://dora.dev/guides/dora-metrics-four-keys/). The pipeline it measures is the one that builds and ships pitstop itself: GitHub Actions → GHCR → a GitOps config repo → ArgoCD on EKS.

![The pitstop dashboard: four DORA cards and the list of deploys](docs/dashboard.png)

## What the numbers say

These are the numbers on 23 Dec 2026: 11 deploys and 46 measured commits since 7 Oct.

| Deploy frequency | Lead time for changes | Change failure rate | Recovery time |
|---|---|---|---|
| 1.0 / week | 4d 19h (median) | 9% (1 in 11) | 24m 26s |

The numbers are small, and each one has a real story behind it.

- **Lead time went from minutes to days, and that was real.** Until November, changes went straight from `main` to production, with a median of about 4 minutes.
  - In December, a Trivy scan found HIGH vulnerabilities in the base images and blocked every build for two weeks. That's working as intended, because nothing unscanned ships. But it meant 5 commits sat on `main` for 12–18 days without being deployed.
  - At the same time, the dashboard itself was being built on a branch.
  - When both shipped, one deploy carried 27 commits, and the median lead time rose to days. pitstop counts a build blocked by a scan as a delay, not as a failure.
- **The one failed deploy was deliberate.** I pushed an image tag that doesn't exist, to see what a failed deploy looks like. The revert went out 24 minutes later. That revert is how pitstop recognises an incident: a deploy that is later reverted counts as failed.
- **A rebase changed the definition of lead time.** Four commits written over three days were rebased just before merging. A rebase gives commits a new *committer* time, so their measured lead time shrank to 2 hours.
  - Lead time is now measured from the commit's *author* time, which survives rebases, amends and GitHub's "Rebase and merge".
  - The switch was itself a small expand–contract migration: add a nullable column, write to it, backfill it, make it `NOT NULL`, switch the query. Each step is a separate commit in #3.

## How it works

```mermaid
flowchart LR
    subgraph app["pitstop-app (this repo)"]
        merge["merge to main"] --> ci["GitHub Actions<br/>lint · typecheck · tests on Postgres<br/>build · Trivy scan"]
    end
    subgraph eks["EKS (built by pitstop-infra with Terraform)"]
        argocd["ArgoCD"] --> pods["web + worker"]
    end
    ci -- "push sha-tagged images" --> ghcr[("GHCR")]
    ci -- "commit new tags to<br/>envs/prod/images.yaml" --> config["pitstop-config<br/>Helm charts · ArgoCD apps"]
    argocd -- "pulls desired state" --> config
    pods -- "pull images" --> ghcr
```

**CI never talks to the cluster.** It builds, scans and pushes the images, then commits the new image tags to the config repo. ArgoCD notices the change and pulls it into the cluster. This is pull-based GitOps: the config repo is the record of what should run, and **every deploy is a git commit**. That's also what makes the metrics possible.

**Terraform owns AWS, and ArgoCD owns everything inside the cluster.** Terraform stops at the cluster boundary: VPC, IAM and EKS. ArgoCD installs the platform components (the AWS load balancer controller, Envoy Gateway for the Gateway API, cert-manager, storage) and the app.

```mermaid
flowchart LR
    gh["GitHub API<br/>both repos' history"] --> worker["worker (Python)<br/>worker backfill"]
    worker --> pg[("Postgres<br/>deployments · commits · incidents")]
    pg --> web["web (Next.js)<br/>four metrics, one SQL query"]
```

- **The worker** (`apps/worker`, Python) reads both repos through the GitHub API and decides what counts as a deploy, a shipped commit or an incident. These rules are pure functions in `history.py`. It writes the result to Postgres in one transaction, using `ON CONFLICT`, so it is safe to run again.
  - It is **incremental**: it reads only the deploys and commits that are new since the last run. A run with nothing new makes 2 GitHub requests.
  - `worker backfill --full` re-reads everything.
  - A test checks that two incremental runs give exactly the same result as one full run, on a history that includes a merge commit.
- **The web app** (`apps/web`, Next.js 16, Prisma 7, shadcn/ui) computes all four metrics in one SQL query and checks the result with zod.
  - Deploy times are shown in the viewer's time zone.
  - There are proper loading and error states.

## How the metrics are defined

| Term | Definition |
|---|---|
| **Deploy** | A commit to `pitstop-config` that changes `envs/prod/images.yaml`, whether CI or a person made it. Its time is that commit's committer time. |
| **Shipped by** | A commit is shipped by the *first* deploy whose image tag contains it. Both parents of a merge commit are followed. |
| **Lead time** | That first deploy's time minus the commit's **author** time. The value shown is the median. |
| **Failed deploy** | A deploy that is later reverted in the config repo (`This reverts commit <sha>`). |
| **Recovery time** | The time of the reverting deploy minus the time of the failed deploy. The value shown is the median. |
| **Change failure rate** | Failed deploys ÷ all deploys. |
| **Deploy frequency** | Deploys ÷ weeks since the first deploy, counting at least one week. |

The first deploy is a **baseline**. It counts as a deploy, but the commits it shipped are left out of lead time, because they were written before the pipeline existed. A build blocked by Trivy is **not** a failure: no deploy happened, so the wait shows up in lead time instead.

## The three repos

| Repo | What it holds |
|---|---|
| **pitstop-app** (this repo) | The web app, the worker, their Dockerfiles, and CI |
| [pitstop-config](https://github.com/amanbragta/pitstop-config) | Helm charts, ArgoCD Applications, and `envs/prod/images.yaml`, the file CI writes and ArgoCD reads |
| [pitstop-infra](https://github.com/amanbragta/pitstop-infra) | Terraform for the VPC, IAM and EKS, plus scripts that start and tear down a working session |

## Run it locally

You need Docker, Node 22, Python 3.13 with [uv](https://docs.astral.sh/uv/), and a GitHub token with read-only access to both repos (fine-grained, **Contents: read**).

```sh
docker compose up -d db                     # Postgres 18 on localhost:5435

cd apps/web
cp .env.example .env
npm ci
npx prisma migrate deploy                   # create the tables

cd ../worker
cp .env.example .env                        # then add GITHUB_TOKEN
uv sync
uv run --env-file .env worker backfill      # read both repos into Postgres

cd ../web
npm run dev                                 # http://localhost:3000
```

Tests run against a real Postgres in a separate database:
- `npm test` in `apps/web` (31 tests)
- `uv run pytest` in `apps/worker` (53 tests)

CI runs the same tests against a Postgres service container.

## Known limitations

- **Only image changes count as deploys.** A change to Helm values, such as replica counts or environment variables, also changes what runs, but it isn't counted.
- **Rewritten history isn't deleted from the database.** If you force-push to `main`, the rows for the old commits stay.
- **Lead time uses author time.** A cherry-pick of old work shows the full wait since it was first written. A squash merge would create one new commit with a new time. This repo uses merge commits.
- **Only reverts count as failures.** A failed deploy that's fixed by a later commit instead of a revert isn't counted yet.

## Status

**Working today:**
- CI runs lint, typecheck, tests on Postgres, image builds, a Trivy scan, and a push to GHCR on every merge to `main`, then commits the deploy to the config repo.
- ArgoCD on EKS has synced the app from the config repo through this pipeline.
- The cluster is torn down between working sessions to keep costs down.
- The dashboard runs against real history; for now it runs locally.

**Next: pitstop live on EKS.**
- RDS for production Postgres.
- Secrets from AWS Secrets Manager through External Secrets Operator.
- Database migrations as an ArgoCD PreSync Job, so a failed migration stops the sync.
- The worker as a PostSync Job after every sync, plus an hourly CronJob as a catch-up.

**After that:**
- A preview environment per pull request, each with its own seeded Postgres.
- Application-level metrics in Prometheus and Grafana.
- Deliberate failure tests, written up.
