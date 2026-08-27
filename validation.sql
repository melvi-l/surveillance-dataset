SELECT COUNT(*) AS cameras FROM camera;
SELECT COUNT(*) AS rtree_entries FROM camera_rtree;
SELECT COUNT(*) AS operators FROM operator;
SELECT COUNT(*) AS zones FROM zone;

SELECT COUNT(*)
FROM camera AS c
LEFT JOIN camera_rtree AS r ON r.id = c.id
WHERE r.id IS NULL;

SELECT COUNT(*)
FROM camera_rtree AS r
LEFT JOIN camera AS c ON c.id = r.id
WHERE c.id IS NULL;

SELECT
    c.id,
    c.source_id,
    c.lon,
    c.lat,
    c.angle,
    c.direction,
    c.apparence,
    z.name AS zone,
    c.operator_type AS operator_type,
    o.normalized_name AS operator_name
FROM camera AS c
LEFT JOIN zone AS z ON z.id = c.zone_id
LEFT JOIN operator AS o ON o.id = c.operator_id
LIMIT 20;
