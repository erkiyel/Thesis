<?php
declare(strict_types=1);

require_once dirname(__DIR__) . '/forecast-sales.php';

function workbook(string $id, string $status, array $rows, ?string $hash = null): array {
    return [
        'id' => $id, 'file_name' => $id . '.xlsx', 'review_status' => $status,
        'source_sha256' => $hash, 'forecast_records' => $rows,
    ];
}

function checkSame(mixed $expected, mixed $actual): void {
    if ($expected !== $actual) {
        throw new RuntimeException('Unexpected result: ' . var_export($actual, true));
    }
}

function checkConflict(array $imports, array $system, string $message): void {
    try {
        reconcileForecastRevenue($imports, $system);
    } catch (DomainException $error) {
        if (str_contains($error->getMessage(), $message)) return;
        throw $error;
    }
    throw new RuntimeException('Expected reconciliation conflict: ' . $message);
}

$old = ['date' => '2024-02-01', 'salesAmount' => 200, 'invoiceReference' => 'INV-OLD'];
$line = ['date' => '2025-04-05', 'salesAmount' => 40, 'invoiceReference' => 'INV-1', 'invoiceLineId' => '1'];
$secondLine = array_replace($line, ['invoiceLineId' => '2']);
$linked = ['date' => '2025-04-05', 'salesAmount' => 100, 'systemOrderId' => 'order-1'];
$test = ['date' => '2026-11-01', 'salesAmount' => 99999];
$system = [['date' => '2025-04-05', 'salesAmount' => 100, 'systemOrderId' => 'order-1']];
$first = workbook('first', 'approved', [$old, $line]);
$second = workbook('second', 'approved', [$line, $secondLine, $linked], 'second-hash');
$clean = workbook('clean', 'approved', [
    ['date' => '2025-04-01', 'salesAmount' => 25, 'source' => 'Monthly Revenue worksheet'],
]);
$clean['source_columns'] = ['kind' => 'clean_jacdash_sales_workbook'];
$clean['transaction_records'] = [['transactionDate' => '2025-04-06', 'salesAmount' => 25, 'siNumber' => 'INV-CLEAN']];

$result = reconcileForecastRevenue([
    $first, $second, $clean,
    workbook('copy', 'approved', [$line], 'second-hash'),
    workbook('pending', 'pending', [$test]),
    workbook('test', 'test_only', [$test], 'test-hash'),
    workbook('test-copy', 'approved', [$test], 'test-hash'),
], $system);
$months = [];
foreach ($result['records'] as $row) {
    $month = substr($row['date'], 0, 7);
    $months[$month] = ($months[$month] ?? 0.0) + $row['salesAmount'];
}
ksort($months);
checkSame(['2024-02' => 200.0, '2025-04' => 205.0], $months);
checkSame(['first', 'second', 'clean'], array_column($result['audit']['imports'], 'id'));
checkSame(1, $result['audit']['systemRowsIncluded']);
checkSame(1, $result['audit']['duplicatesExcluded']);
checkSame(1, $result['audit']['linkedImportRowsExcluded']);
checkSame(2, $result['audit']['workbookCopiesExcluded']);

$summary = $clean;
unset($summary['transaction_records']);
checkConflict([$summary], $system, 'Monthly-only');
checkConflict([$summary, $second], [], 'Monthly-only');
checkConflict([$first, workbook('conflict', 'approved', [array_replace($line, ['salesAmount' => 41])])], [], 'Conflicting workbook rows');
checkConflict([workbook('unpaid', 'approved', [$linked])], [], 'ineligible system order');
checkConflict([workbook('partial', 'approved', [array_replace($linked, ['salesAmount' => 99])])], $system, 'must reconcile');

checkConflict([$first, workbook('untagged', 'approved', [array_replace($line, ['invoiceLineId' => null])])], [], 'tagged and untagged');

$anonymous = workbook('anonymous', 'approved', [['date' => '2025-04-05', 'salesAmount' => 100]]);
checkConflict([$anonymous], $system, 'without references');
checkConflict([$anonymous, $second], [], 'without references');

echo "Forecast sales reconciliation passed 14 checks.\n";
