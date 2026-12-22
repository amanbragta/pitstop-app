/*
  Warnings:

  - Made the column `authored_at` on table `commits` required. This step will fail if there are existing NULL values in that column.

*/
-- AlterTable
ALTER TABLE "commits" ALTER COLUMN "authored_at" SET NOT NULL;
