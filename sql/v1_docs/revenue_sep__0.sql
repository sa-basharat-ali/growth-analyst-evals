SELECT ROUND(SUM(COALESCE(p.service_amount, 0) + COALESCE(p.cancellation_fee, 0)), 2) AS september_2026_revenue
FROM payments p
JOIN businesses b ON b.business_id = p.business_id
JOIN appointments a ON a.appointment_id = p.appointment_id
WHERE p.business_id = 42
  AND a.booked_by = 'client'
  AND COALESCE(p.refunded, 0) = 0
  AND datetime(p.paid_at_utc, b.utc_offset || ' hours') >= '2026-09-01'
  AND datetime(p.paid_at_utc, b.utc_offset || ' hours') < '2026-10-01';
