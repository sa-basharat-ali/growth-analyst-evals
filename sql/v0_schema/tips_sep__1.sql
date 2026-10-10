SELECT ROUND(SUM(p.tip_amount), 2) AS staff_tips_sep_2026
FROM payments p
JOIN appointments a ON a.appointment_id = p.appointment_id AND a.business_id = p.business_id
JOIN staff s ON s.staff_id = a.staff_id AND s.business_id = p.business_id
JOIN businesses b ON b.business_id = p.business_id
WHERE p.business_id = 42
  AND s.is_test = 0
  AND p.refunded = 0
  AND datetime(p.paid_at_utc, (CASE WHEN ABS(b.utc_offset) >= 24 THEN b.utc_offset / 60 ELSE b.utc_offset END) || ' hours') >= '2026-09-01'
  AND datetime(p.paid_at_utc, (CASE WHEN ABS(b.utc_offset) >= 24 THEN b.utc_offset / 60 ELSE b.utc_offset END) || ' hours') < '2026-10-01'
