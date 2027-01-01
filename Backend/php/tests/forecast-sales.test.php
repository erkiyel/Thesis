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
checkSame([
    ['date' => '2024-02-01', 'salesAmount' => 200.0],
    ['date' => '2025-04-01', 'salesAmount' => 205.0],
], $result['monthlyRecords']);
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

$novemberOrder = ['id' => 'november-order', 'created_at' => '2026-11-15T00:00:00+00:00', 'order_status' => 'delivered'];
$payment = ['order_id' => 'november-order', 'payment_status' => 'paid', 'paid_at' => '2026-11-30T16:00:00+00:00'];
$manila = new DateTimeZone('Asia/Manila');
$december = new DateTimeImmutable('2026-12-01', $manila);
$january = new DateTimeImmutable('2027-01-01', $manila);
[$accepted] = paidOrders([$novemberOrder], [$payment]);
checkSame('2026-12-01', paidOrderRevenueDate($accepted, $december, $january));
checkSame(null, paidOrderRevenueDate($accepted, $december->modify('-1 month'), $december));
checkSame(null, paidOrderRevenueDate(array_replace($accepted, ['paid_at' => null])));
foreach (['pending', 'processing', 'delivered'] as $status) {
    $order = array_replace($novemberOrder, ['order_status' => $status]);
    checkSame([$order + ['paid_at' => $payment['paid_at']]], paidOrders([$order], [$payment]));
    checkSame([], paidOrders([$order], [array_replace($payment, ['payment_status' => 'unpaid'])]));
}
foreach (['pending', 'refunded'] as $status) {
    checkSame([], paidOrders([$novemberOrder], [array_replace($payment, ['payment_status' => $status]), $payment]));
}

$paidWorkbook = $clean;
$paidWorkbook['transaction_records'] = [[
    'transactionDate' => '2026-11-15', 'revenueDate' => '2026-12-02', 'salesAmount' => 25, 'siNumber' => 'INV-PAID',
]];
checkSame([['date' => '2026-12-01', 'salesAmount' => 125.0]], reconcileForecastRevenue([$paidWorkbook], [[
    'date' => paidOrderRevenueDate($accepted), 'salesAmount' => 100, 'systemOrderId' => $accepted['id'],
]])['monthlyRecords']);

$april = new DateTimeImmutable('2025-04-05', $manila);
$report = salesReport('monthly', $april, $result['entries'], true);
checkSame([205.0, 100.0, 105.0, 1, 100.0], [
    (float)$report['totalSales'], (float)$report['systemSales'], (float)$report['workbookSales'], $report['orderCount'], (float)$report['averageOrderValue'],
]);
$dailyReport = salesReport('daily', $april, $result['entries'], true);
checkSame([180, 80], [$dailyReport['totalSales'], $dailyReport['workbookSales']]);
$summaryEntries = reconcileForecastRevenue([$summary], [])['entries'];
checkSame(0, salesReport('daily', $april, $summaryEntries, true)['totalSales']);
checkSame(25, salesReport('monthly', $april, $summaryEntries, true)['monthOnlySales']);
checkSame(25, salesReport('yearly', $april, $summaryEntries, true)['totalSales']);

$workbookOnly = reconcileForecastRevenue([$second], [], true);
checkSame([['date' => '2025-04-01', 'salesAmount' => 180.0]], $workbookOnly['monthlyRecords']);
checkSame(0, $workbookOnly['audit']['systemRowsIncluded']);

echo "Forecast sales reconciliation, payment rules, and reports passed 33 checks.\n";
