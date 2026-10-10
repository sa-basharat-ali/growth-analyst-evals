SELECT ROUND(AVG(p.service_amount), 2) AS avg_ticket
FROM payments p
JOIN appointments a ON a.appointment_id = p.appointment_id
JOIN staff s ON s.staff_id = a.staff_id
JOIN businesses b ON b.business_id = p.business_id
JOIN businesses me ON me.business_id = 42
WHERE b.business_id <> 42
  AND b.vertical = me.vertical
  AND b.metro = me.metro
  AND s.is_test = 0
  AND p.refunded = 0
  AND p.paid_at_utc >= '2025-10-01'
  AND p.paid_at_utc < '2026-10-01';
