SELECT
  1.0 * SUM(COALESCE(p.cancellation_fee, 0))
    / SUM(COALESCE(p.service_amount, 0) + COALESCE(p.cancellation_fee, 0)) AS cancellation_fee_share
FROM payments p
JOIN appointments a ON a.appointment_id = p.appointment_id
JOIN businesses b ON b.business_id = p.business_id
WHERE p.business_id = 42
  AND p.refunded = 0
  AND a.booked_by <> 'staff_test'
  AND date(datetime(p.paid_at_utc, b.utc_offset || ' hours')) BETWEEN '2026-07-01' AND '2026-09-30'
