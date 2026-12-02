# JACDASH Final Adviser Verification

Prepared 2 December 2026. The 313-page manuscript was reviewed but not edited. No application code, Supabase records/schema, production configuration, or deployment was changed. Nothing was committed or pushed.

## Required deliverables

- FINAL_ADVISER_COMPLIANCE_MATRIX.docx
- JAC-IT07_END_TO_END_INTEGRATION_REPORT.docx
- JAC-IT07_EXECUTION_EVIDENCE.zip
- FUNCTIONAL_RETEST_VERIFICATION.docx
- AUTOMATED_TESTING_VERIFICATION.docx
- FORECASTING_REPRODUCIBILITY_EVIDENCE.zip
- DEPLOYMENT_REVISION_VERIFICATION.docx
- MANUSCRIPT_COPY_PASTE_REVISIONS.docx
- EVIDENCE_INDEX.docx
- README.md

## Main results

- Current tested local revision: `6336ba94ac4cc549161f4dfafe8ecbd28b6f6080` on `main`, matching `origin/main`.
- Fresh local checks on Dec 2 passed: 25 Python tests, 21 frontend unit tests, 14 PHP assertions, PHP lint 4/4, Python syntax check, TypeScript check, and Vite build. Vite reports a non-failing chunk-size advisory.
- Workbook-only baseline: 222 included records, 19 observed months, PHP 12,425,321.50; original workbook SHA-256 `b6999879c2afac6e43d19ed68e2cf59baaba2ff22269c12df34a59161745876d`. Unreported months remain missing.
- The supplied manuscript contains five December 2 retest records and genuine embedded screenshots. The original 78-case result stays 73 passed, 2 failed, 3 blocked. JAC-TC12.6 proves a reused-link path, not timed expiry. Appendix F's reviewer sign-off is dated Dec 1, before those retests.
- JAC-IT07 is NOT VERIFIED. No separate staging/local Supabase environment was found; the existing Backend/.env was not used for writes. Only the workbook baseline and code-path inspection were completed.
- Cloudflare source revision is PARTIALLY VERIFIED from Nov 28 screenshots in the manuscript (short SHA 6336ba9, matching local full SHA). Render PHP and Python deployment revisions are NOT VERIFIED. Read-only public GETs from this workstation failed DNS resolution.
- Manuscript corrections are proposals. The stale Table 9 narrative, Vite version note, Appendix F sign-off chronology, contents page numbers, and Supabase screenshot placeholders require author action.

## Folder contents

`evidence/` contains the fresh test log, sanitized JAC-IT07 baseline, package-build scripts, and legacy reconstruction output. The forecasting ZIP contains source, data, diagnostics, scripts, and logs. No source workbook, client-level transaction rows, or secrets are included.

## Required human actions

1. Obtain an isolated staging Supabase/API environment and authorized test users before executing JAC-IT07.
2. Obtain the Render deploy/revision record and deployed Python source or image hash.
3. Ask the actual reviewer to review the Dec 2 evidence and issue an accurately dated sign-off; verify the tester identity from original records.
4. Confirm the revised Pending-to-Processing status with the stakeholder; the old Confirmed value was not retested.
5. Obtain the official UB Research Ethics Committee determination. The manuscript says final clearance was not established; do not state approval without the official record.
6. Preserve Appendix G's signed acknowledgment and obtain the original and signatory/supporting records; do not replace it.
7. Apply copy-ready changes only after adviser review, remove screenshot placeholders, refresh fields/contents, and render the final manuscript.

See EVIDENCE_INDEX.docx for detailed provenance and statuses. The exact adviser comment sheet was not separately supplied; the compliance matrix maps the seven task workstreams in the request.
