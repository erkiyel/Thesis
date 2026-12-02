# Static PHP-to-Python route reviewed for JAC-IT07

- Backend/php/index.php: completedSystemRevenue() selects delivered orders, reads payment_status, filters with paidAndDeliveredOrders(), and emits order total_amount using order created_at.
- Backend/php/index.php: POST /admin/forecasts/run loads only the import owned by the current manager/admin, calls completedSystemRevenue(), and sends records plus systemRevenue into runForecastEngine().
- Backend/php/index.php: runForecastEngine() invokes the configured Python script through the existing process runner.
- Backend/python/revenue_forecast.py: forecast() aggregates imported/system revenue by month. When a month overlaps, it excludes the system aggregate for that month and prefers the imported monthly report to avoid double-counting.
- PHP then inserts forecast_runs and forecast_results; GET /admin/forecasts returns stored results. This was source inspection only, not a live JAC-IT07 execution.

Relevant source locations at commit 6336ba94ac4cc549161f4dfafe8ecbd28b6f6080: Backend/php/index.php around lines 517, 582, 914, 960; Backend/python/revenue_forecast.py around lines 554-575.
