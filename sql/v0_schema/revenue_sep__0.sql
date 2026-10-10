WITH local_payments AS (
SELECT p.payment_id, p.service_amount, p.cancellation_fee, p.refunded, s.is_test,
datetime(p.paid_at_utc, printf('%+d hours', CASE WHEN ABS(b.utc_offset) > 24 THEN b.utc_offset / 60 ELSE b.utc_offset END)) AS paid_local
FROM payments p
JOIN businesses b ON b.business_id = p.business_id
JOIN appointments a ON a.appointment_id = p.appointment_id
JOIN staff s ON s.staff_id = a.staff_id
WHERE p.business_id = 42
)
SELECT ROUND(SUM(COALESCE(service_amount, 0) + COALESCE(cancellation_fee, 0)), 2) AS september_2026_revenue
FROM local_payments
WHERE is_test = 0
AND COALESCE(refunded, 0) = 0
AND paid_local >= '2026-09-01'
AND paid_local < '2026-10-01'
