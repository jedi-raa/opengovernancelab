/* ---- How AI weighs the improvements (AGENTS.md rule 4): the numbers it chose, with its name on them. What is weighed is counted from the sources, in forbedring-sak.js.
   The build stops when the marks here are gone (ogl_publish/tvilling/check.py), and what a reader takes along carries them. ---- */
const WEIGHTS = {
  generated_by: { model: "Claude Opus", version: "5.6" },
  written_on: "2026-12-29",
  review_status: "unreviewed",
  /* The most each part can give. Together they are 100. */
  most: { tid: 40, org: 20, feil: 25, vidt: 15 },
  /* How many tenfolds it takes to get all of it */
  tenfolds: { tid: 6, org: 7, vidt: 3.3 },
  /* What one possible error gives: the heaviest, the noticeable and the rest */
  error: { 1: 8, 2: 3, 3: 1 },
  /* What a service and an event count for in the reach, where a document under a rule counts for one */
  reach: { service: 5, event: 20 },
};
