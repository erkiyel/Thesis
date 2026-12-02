# Screenshot evidence index

These are genuine screenshots extracted/copied unchanged from existing project evidence. No screenshot was fabricated, and no database record was created or changed.

| File | Source/date | What it proves | Limits |
|---|---|---|---|
| cloudflare-production-deployment-detail-from-manuscript-p310.png | Existing manuscript PDF, p. 310; deployment detail visible as Nov. 28, 2026 | Cloudflare production deployment details; visible source branch/revision prefix `6336ba9` and success state | The screenshot is manuscript evidence, not a fresh capture. It does not itself prove current live state. |
| cloudflare-deployment-list-from-manuscript-p310.png | Existing manuscript PDF, p. 310; Nov. 28, 2026 | Cloudflare deployment list and visible main-branch revision prefix | No full commit hash in the screenshot. |
| render-health-response-2026-12-01.png | Existing project evidence; Dec. 1, 2026 | Render API health endpoint returned `{"status":"ok"}` at capture time | Does not identify deployed PHP commit or Python artifact/revision. |

## Not captured / still required

No genuine Supabase table screenshots were present in the evidence directories. A Supabase dashboard session was visible, but this delivery does not include saved screenshots of actual rows for orders, order_items, payments, order_tracking_events, forecast_runs, or forecast_results. Obtain them from an authorized, read-only staging/test project or have the programmer capture them from the authorized project while redacting client identifiers and credentials. Do not represent production order `18685fee-68c2-468e-a8d4-5692ee2dfac6` (status `processing`, total ₱215) as a completed paid-and-delivered integration test; it is not evidence that JAC-IT07 passed.

For Render/Python deployment revision proof, request a genuine Render deploy/build log or dashboard image showing service identity and exact commit SHA/image digest, plus the deployed Python forecast source/artifact SHA-256 or build identifier. Current health screenshot is not revision evidence.

JAC-IT07 remains **NOT VERIFIED** pending safe isolated end-to-end execution and connected evidence for one same test transaction.
