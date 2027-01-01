<?php
declare(strict_types=1);

/**
 * Keep orders whose most recent payment record is paid.
 * The payments array must be ordered newest first (created_at desc).
 */
function paidOrders(array $orders, array $payments): array {
    $latestPayments = [];
    foreach ($payments as $payment) {
        $orderId = (string)($payment['order_id'] ?? '');
        if ($orderId === '' || isset($latestPayments[$orderId])) continue;
        $latestPayments[$orderId] = $payment;
    }

    $accepted = [];
    foreach ($orders as $order) {
        $orderId = (string)($order['id'] ?? '');
        $payment = $latestPayments[$orderId] ?? [];
        if (strtolower(trim((string)($payment['payment_status'] ?? ''))) !== 'paid') continue;
        $accepted[] = [...$order, 'paid_at' => $payment['paid_at'] ?? null];
    }
    return $accepted;
}

function paidOrderRevenueDate(array $order, ?DateTimeImmutable $start = null, ?DateTimeImmutable $end = null): ?string {
    if (empty($order['paid_at'])) return null;
    $paidAt = new DateTimeImmutable($order['paid_at']);
    if (($start !== null && $paidAt < $start) || ($end !== null && $paidAt >= $end)) return null;
    return $paidAt->setTimezone(new DateTimeZone('Asia/Manila'))->format('Y-m-d');
}

/**
 * Reconcile sales and return one revenue total per observed month.
 * An explicit system order ID links an import to the paid order total.
 */
function reconcileForecastRevenue(array $imports, array $system, bool $workbookOnly = false): array {
    $monthlyCents = [];
    $entries = [];
    $audit = ['imports' => [], 'systemRowsIncluded' => count($system), 'duplicatesExcluded' => 0, 'linkedImportRowsExcluded' => 0];
    $covered = [];
    $monthlyOnly = [];
    $unreferenced = [];
    $testHashes = [];
    $seenHashes = [];
    foreach ($imports as $import) {
        if (($import['review_status'] ?? '') === 'test_only' && !empty($import['source_sha256'])) {
            $testHashes[$import['source_sha256']] = true;
        }
    }
    $audit['workbookCopiesExcluded'] = 0;
    $orders = [];
    $sales = [];
    $invoiceProductKinds = [];
    foreach ($system as $row) {
        $orders[strtolower((string)$row['systemOrderId'])] = $row;
        $month = substr((string)$row['date'], 0, 7);
        $covered[$month] = true;
        $cents = (int)round($row['salesAmount'] * 100);
        $monthlyCents[$month] = ($monthlyCents[$month] ?? 0) + $cents;
        $entries[] = ['date' => $row['date'], 'cents' => $cents, 'system' => true, 'monthOnly' => false];
    }

    foreach ($imports as $import) {
        if (($import['review_status'] ?? '') !== 'approved') continue;
        $hash = $import['source_sha256'] ?? '';
        if ($hash !== '' && (isset($testHashes[$hash]) || isset($seenHashes[$hash]))) {
            ++$audit['workbookCopiesExcluded'];
            continue;
        }
        if ($hash !== '') $seenHashes[$hash] = true;
        $cleaned = ($import['source_columns']['kind'] ?? '') === 'clean_jacdash_sales_workbook';
        $transactions = $import['transaction_records'] ?? [];
        $rows = $cleaned && $transactions ? $transactions : ($import['forecast_records'] ?? []);
        $included = 0;
        $linked = [];
        $sourceMonths = [];
        $sourceUnreferenced = [];
        foreach ($rows as $row) {
            $date = (string)($row['revenueDate'] ?? $row['transactionDate'] ?? $row['date'] ?? '');
            $month = substr($date, 0, 7);
            $summary = ($cleaned && !$transactions) || ($row['source'] ?? '') === 'Monthly Revenue worksheet';
            if (isset($monthlyOnly[$month]) || !empty($sourceMonths[$month])
                || ($summary && (isset($covered[$month]) || isset($sourceMonths[$month])))) {
                throw new DomainException("Monthly-only workbook data overlaps another source in {$month}. Reconcile it to transaction rows before forecasting.");
            }
            $sourceMonths[$month] = $summary;
            $amount = (float)$row['salesAmount'];
            $orderId = strtolower(trim((string)($row['systemOrderId'] ?? '')));
            $reference = strtolower(trim((string)($row['invoiceReference'] ?? $row['siNumber'] ?? '')));
            if ($orderId === '' && isset($orders[$reference])) $orderId = $reference;
            if (!$workbookOnly && $orderId !== '') {
                if (!isset($orders[$orderId])) throw new DomainException("A workbook references an ineligible system order in {$month}.");
                // Linked workbooks can contain one order total or several order lines.
                $linked[$orderId] = ($linked[$orderId] ?? 0) + (int)round($amount * 100);
                ++$audit['linkedImportRowsExcluded'];
                continue;
            }

            if ($reference === '' && !empty($row['drNumber'])) {
                $reference = 'delivery receipt:' . strtolower(trim((string)$row['drNumber']));
            }
            if (!$summary && ($reference === '' && isset($covered[$month]) || isset($unreferenced[$month]))) {
                throw new DomainException("Workbook transactions without references overlap another source in {$month}. Add verified references or reconcile the month before forecasting.");
            }
            if (!$summary && $reference === '') $sourceUnreferenced[$month] = true;
            if ($reference !== '') {
                $product = strtolower(trim((string)($row['productDescription'] ?? '')));
                $line = strtolower(trim((string)($row['invoiceLineId'] ?? '')));
                $hasLine = $line !== '';
                $productKey = json_encode([$reference, $product], JSON_THROW_ON_ERROR);
                if (isset($invoiceProductKinds[$productKey]) && $invoiceProductKinds[$productKey] !== $hasLine) {
                    throw new DomainException("Workbook rows in {$month} mix tagged and untagged lines for the same invoice and product. Use consistent invoice line IDs.");
                }
                $invoiceProductKinds[$productKey] = $hasLine;
                $key = json_encode([$reference, $hasLine ? ['line', $line] : ['product', $product]], JSON_THROW_ON_ERROR);
                $identity = [$date, (int)round($amount * 100), $product];
                if (isset($sales[$key])) {
                    if ($sales[$key] !== $identity) {
                        throw new DomainException("Conflicting workbook rows share an invoice and line identifier in {$month}. Verify the sales records or provide invoice line IDs.");
                    }
                    ++$audit['duplicatesExcluded'];
                    continue;
                }
                $sales[$key] = $identity;
            }
            $cents = (int)round($amount * 100);
            $monthlyCents[$month] = ($monthlyCents[$month] ?? 0) + $cents;
            $entries[] = ['date' => $summary ? $month . '-01' : $date, 'cents' => $cents, 'system' => false, 'monthOnly' => $summary];
            ++$included;
        }
        foreach ($linked as $orderId => $cents) {
            if ($cents !== (int)round($orders[$orderId]['salesAmount'] * 100)) {
                throw new DomainException('Workbook lines linked to a system order must reconcile to its paid order total.');
            }
        }
        foreach ($sourceMonths as $month => $summary) {
            $covered[$month] = true;
            if ($summary) $monthlyOnly[$month] = true;
        }
        $unreferenced += $sourceUnreferenced;
        $audit['imports'][] = [
            'id' => $import['id'], 'fileName' => $import['file_name'],
            'sourceRows' => count($rows), 'rowsIncluded' => $included,
            'months' => array_map('strval', array_keys($sourceMonths)),
        ];
    }
    ksort($monthlyCents);
    $monthlyRecords = [];
    foreach ($monthlyCents as $month => $cents) {
        $monthlyRecords[] = ['date' => $month . '-01', 'salesAmount' => $cents / 100.0];
    }
    return ['monthlyRecords' => $monthlyRecords, 'entries' => $entries, 'audit' => $audit];
}

function salesReport(string $period, DateTimeImmutable $date, array $entries, bool $workbooksAvailable): array {
    $start = match ($period) {
        'daily' => $date,
        'weekly' => $date->modify('monday this week'),
        'monthly' => $date->modify('first day of this month'),
        'yearly' => $date->setDate((int)$date->format('Y'), 1, 1),
    };
    $end = $start->modify(match ($period) {
        'daily' => '+1 day',
        'weekly' => '+1 week',
        'monthly' => '+1 month',
        'yearly' => '+1 year',
    });
    $step = $period === 'yearly' ? '+1 month' : '+1 day';
    $keyFormat = $period === 'yearly' ? 'Y-m' : 'Y-m-d';
    $buckets = [];
    for ($bucket = $start; $bucket < $end; $bucket = $bucket->modify($step)) {
        $buckets[$bucket->format($keyFormat)] = [
            'date' => $bucket->format('Y-m-d'), 'orderCount' => 0, 'totalSales' => 0, 'workbookSales' => 0,
        ];
    }
    $orderCount = 0;
    $systemCents = 0;
    $workbookCents = 0;
    $monthOnlyCents = 0;
    $startDate = $start->format('Y-m-d');
    $endDate = $end->format('Y-m-d');
    foreach ($entries as $sale) {
        if ($sale['date'] < $startDate || $sale['date'] >= $endDate) continue;
        $cents = $sale['cents'];
        if ($sale['monthOnly'] && $period !== 'yearly') {
            if ($period === 'monthly') $monthOnlyCents += $cents;
            continue;
        }
        $key = $period === 'yearly' ? substr($sale['date'], 0, 7) : $sale['date'];
        $buckets[$key]['totalSales'] += $cents;
        if ($sale['system']) {
            $buckets[$key]['orderCount']++;
            $orderCount++;
            $systemCents += $cents;
        } else {
            $buckets[$key]['workbookSales'] += $cents;
            $workbookCents += $cents;
        }
    }
    foreach ($buckets as &$bucket) {
        $bucket['totalSales'] /= 100;
        $bucket['workbookSales'] /= 100;
    }
    unset($bucket);

    return [
        'startDate' => $startDate,
        'endDate' => $end->modify('-1 day')->format('Y-m-d'),
        'orderCount' => $orderCount,
        'totalSales' => ($systemCents + $workbookCents + $monthOnlyCents) / 100,
        'systemSales' => $systemCents / 100,
        'workbookSales' => ($workbookCents + $monthOnlyCents) / 100,
        'monthOnlySales' => $monthOnlyCents / 100,
        'workbooksAvailable' => $workbooksAvailable,
        'averageOrderValue' => $orderCount ? round($systemCents / $orderCount) / 100 : 0,
        'breakdown' => array_values($buckets),
    ];
}
