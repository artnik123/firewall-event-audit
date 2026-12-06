WITH expected AS (
    SELECT case_id, action
    FROM qa_expected
    WHERE run_id = %(run_id)s
), observed AS (
    SELECT case_id, array_agg(action ORDER BY event_id) AS actions
    FROM qa_events
    WHERE run_id = %(run_id)s
    GROUP BY case_id
)
SELECT
    case_id,
    expected.action AS expected_action,
    COALESCE(observed.actions, ARRAY[]::text[]) AS observed_actions,
    array_remove(ARRAY[
        CASE WHEN observed.actions IS NULL THEN 'missing' END,
        CASE WHEN expected.action IS NULL THEN 'unexpected' END,
        CASE WHEN cardinality(observed.actions) > 1 THEN 'duplicate' END,
        CASE WHEN expected.action IS NOT NULL AND EXISTS (
            SELECT 1 FROM unnest(observed.actions) AS event(action)
            WHERE event.action <> expected.action
        ) THEN 'wrong_action' END
    ], NULL) AS issues
FROM expected FULL OUTER JOIN observed USING (case_id)
ORDER BY case_id;
