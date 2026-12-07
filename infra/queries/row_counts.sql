SELECT 'team_season_metrics' AS table_name, count(*) AS row_count
FROM team_season_metrics
UNION ALL
SELECT 'midfielder_season_metrics' AS table_name, count(*) AS row_count
FROM midfielder_season_metrics;
