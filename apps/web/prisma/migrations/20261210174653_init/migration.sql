-- CreateEnum
CREATE TYPE "incident_source" AS ENUM ('revert');

-- CreateTable
CREATE TABLE "deployments" (
    "sha" TEXT NOT NULL,
    "deployed_at" TIMESTAMPTZ(3) NOT NULL,
    "author" TEXT NOT NULL,
    "message" TEXT NOT NULL,
    "web_tag" TEXT NOT NULL,
    "worker_tag" TEXT NOT NULL,

    CONSTRAINT "deployments_pkey" PRIMARY KEY ("sha")
);

-- CreateTable
CREATE TABLE "commits" (
    "sha" TEXT NOT NULL,
    "committed_at" TIMESTAMPTZ(3) NOT NULL,
    "author" TEXT NOT NULL,
    "message" TEXT NOT NULL,
    "first_deployment_sha" TEXT,

    CONSTRAINT "commits_pkey" PRIMARY KEY ("sha")
);

-- CreateTable
CREATE TABLE "incidents" (
    "id" SERIAL NOT NULL,
    "source" "incident_source" NOT NULL,
    "failed_deployment_sha" TEXT NOT NULL,
    "resolved_by_deployment_sha" TEXT,

    CONSTRAINT "incidents_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "deployments_deployed_at_idx" ON "deployments"("deployed_at");

-- CreateIndex
CREATE INDEX "commits_first_deployment_sha_idx" ON "commits"("first_deployment_sha");

-- CreateIndex
CREATE UNIQUE INDEX "incidents_failed_deployment_sha_key" ON "incidents"("failed_deployment_sha");

-- AddForeignKey
ALTER TABLE "commits" ADD CONSTRAINT "commits_first_deployment_sha_fkey" FOREIGN KEY ("first_deployment_sha") REFERENCES "deployments"("sha") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "incidents" ADD CONSTRAINT "incidents_failed_deployment_sha_fkey" FOREIGN KEY ("failed_deployment_sha") REFERENCES "deployments"("sha") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "incidents" ADD CONSTRAINT "incidents_resolved_by_deployment_sha_fkey" FOREIGN KEY ("resolved_by_deployment_sha") REFERENCES "deployments"("sha") ON DELETE SET NULL ON UPDATE CASCADE;
