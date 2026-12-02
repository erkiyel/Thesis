<?php
declare(strict_types=1);

/**
 * Keep only delivered orders whose most recent payment record is paid.
 * The payments array must be ordered newest first (created_at desc).
 */
function paidAndDeliveredOrders(array $orders, array $payments): array {
    $latestPaymentStatus = [];
    foreach ($payments as $payment) {
        $orderId = (string)($payment['order_id'] ?? '');
        if ($orderId === '' || array_key_exists($orderId, $latestPaymentStatus)) continue;
        $latestPaymentStatus[$orderId] = strtolower(trim((string)($payment['payment_status'] ?? '')));
    }

    return array_values(array_filter($orders, static function (array $order) use ($latestPaymentStatus): bool {
        $orderId = (string)($order['id'] ?? '');
        $deliveryStatus = strtolower(trim((string)($order['order_status'] ?? '')));
        return $orderId !== ''
            && $deliveryStatus === 'delivered'
            && ($latestPaymentStatus[$orderId] ?? '') === 'paid';
    }));
}

/**
 * Build the transaction ledger before monthly aggregation.
 * An explicit system order ID links an import to the paid order total.
 */
function reconcileForecastRevenue(array $imports, array $system): array {
    $records = [];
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
        $covered[substr((string)$row['date'], 0, 7)] = true;
        $records[] = ['date' => $row['date'], 'salesAmount' => $row['salesAmount']];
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
            $date = (string)($row['transactionDate'] ?? $row['date'] ?? '');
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
            if ($orderId !== '') {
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
            $records[] = ['date' => $date, 'salesAmount' => $amount];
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
    return ['records' => $records, 'audit' => $audit];
}
