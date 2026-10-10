SELECT COUNT(*) AS new_clients
FROM clients c
JOIN businesses b ON b.business_id = c.business_id
WHERE c.business_id = 42
  AND datetime(c.first_visit_at, printf('%+d minutes', b.utc_offset)) >= '2026-07-01'
  AND datetime(c.first_visit_at, printf('%+d minutes', b.utc_offset)) < '2026-10-01';
