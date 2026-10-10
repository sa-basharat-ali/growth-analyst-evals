SELECT COUNT(*) AS completed_saturday_appointments
FROM appointments a
JOIN businesses b ON b.business_id = a.business_id
WHERE a.business_id = 42
  AND a.status = 'completed'
  AND a.booked_by IS NOT 'staff_test'
  AND strftime('%Y-%m', datetime(a.starts_at_utc, b.utc_offset || ' hours')) = '2026-09'
  AND strftime('%w', datetime(a.starts_at_utc, b.utc_offset || ' hours')) = '6'
