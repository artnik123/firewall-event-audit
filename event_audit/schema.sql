CREATE TABLE IF NOT EXISTS qa_runs (
    run_id text PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS qa_expected (
    run_id text NOT NULL REFERENCES qa_runs(run_id) ON DELETE CASCADE,
    case_id text NOT NULL,
    action text NOT NULL CHECK (action IN ('allow', 'drop')),
    PRIMARY KEY (run_id, case_id)
);

CREATE TABLE IF NOT EXISTS qa_events (
    run_id text NOT NULL REFERENCES qa_runs(run_id) ON DELETE CASCADE,
    event_id text NOT NULL,
    case_id text NOT NULL,
    action text NOT NULL CHECK (action IN ('allow', 'drop')),
    PRIMARY KEY (run_id, event_id)
);

CREATE INDEX IF NOT EXISTS qa_events_run_case ON qa_events (run_id, case_id);
