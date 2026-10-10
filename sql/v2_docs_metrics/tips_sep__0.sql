SELECT ROUND(SUM(p.tip_amount), 2) AS september_2026_tips
FROM payments p
JOIN appointments a ON a.appointment_id = p.appointment_id
JOIN businesses b ON b.business_id = p.business_id
WHERE p.business_id = 42
  AND p.refunded = 0
  AND a.booked_by <> 'staff_test'
  AND strftime('%Y-%m', datetime(p.paid_at_utc, b.utc_offset || ' hours')) = '2026-09'
