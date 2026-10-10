SELECT COUNT(*) AS new_clients FROM clients WHERE business_id = 42 AND first_visit_at >= '2026-07-01' AND first_visit_at < '2026-10-01';
