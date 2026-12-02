# JAC-IT07 evidence package

This package records the workbook-only baseline and the stage-by-stage verification status. JAC-IT07 was not executed end to end because no isolated staging Supabase environment was available. The configured backend environment was not used. No test transaction was created and no production database changes were made.

Contents: stage_matrix.csv, baseline_monthly_revenue.csv (aggregate-only), php-python-static-trace.md, and blocker_record.md. The baseline CSV contains no customer, invoice, PO, SI, or DR identifiers. The cleaned workbook itself is not included.

The baseline describes the authorized cleaned workbook, not current Supabase totals. It contains 222 included transactions, 19 observed months, and PHP 12,425,321.50 reconciled revenue. It must not be presented as the before-total for a live system order.
