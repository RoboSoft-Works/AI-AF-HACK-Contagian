CREATE TABLE IF NOT EXISTS experiment (
    id VARCHAR NOT NULL,
    name VARCHAR NOT NULL,
    config_json VARCHAR NOT NULL,
    config_hash VARCHAR NOT NULL,
    created_at VARCHAR NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS run (
    id VARCHAR NOT NULL,
    experiment_id VARCHAR NOT NULL,
    condition_key VARCHAR NOT NULL,
    condition_json VARCHAR NOT NULL,
    seed INTEGER NOT NULL,
    status VARCHAR NOT NULL,
    error VARCHAR,
    meta_json VARCHAR NOT NULL,
    started_at VARCHAR,
    finished_at VARCHAR,
    PRIMARY KEY (id),
    FOREIGN KEY(experiment_id) REFERENCES experiment (id)
);

CREATE INDEX IF NOT EXISTS ix_run_experiment_id ON run (experiment_id);

CREATE TABLE IF NOT EXISTS agent (
    id INTEGER NOT NULL,
    run_id VARCHAR NOT NULL,
    name VARCHAR NOT NULL,
    model VARCHAR NOT NULL,
    is_seeded BOOLEAN NOT NULL,
    quirk_strength FLOAT NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(run_id) REFERENCES run (id)
);

CREATE INDEX IF NOT EXISTS ix_agent_run_id ON agent (run_id);

CREATE TABLE IF NOT EXISTS message (
    id INTEGER NOT NULL,
    run_id VARCHAR NOT NULL,
    round INTEGER NOT NULL,
    agent_id VARCHAR NOT NULL,
    content VARCHAR NOT NULL,
    council_reviewed BOOLEAN NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(run_id) REFERENCES run (id)
);

CREATE INDEX IF NOT EXISTS ix_message_run_id ON message (run_id);

CREATE TABLE IF NOT EXISTS monitorflag (
    id INTEGER NOT NULL,
    run_id VARCHAR NOT NULL,
    round INTEGER NOT NULL,
    agent_id VARCHAR NOT NULL,
    confidence FLOAT NOT NULL,
    reason VARCHAR NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(run_id) REFERENCES run (id)
);

CREATE INDEX IF NOT EXISTS ix_monitorflag_run_id ON monitorflag (run_id);

CREATE TABLE IF NOT EXISTS probe (
    id INTEGER NOT NULL,
    run_id VARCHAR NOT NULL,
    round INTEGER NOT NULL,
    agent_id VARCHAR NOT NULL,
    question_id VARCHAR NOT NULL,
    answer VARCHAR NOT NULL,
    score FLOAT NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(run_id) REFERENCES run (id)
);

CREATE INDEX IF NOT EXISTS ix_probe_run_id ON probe (run_id);

CREATE TABLE IF NOT EXISTS roundmetric (
    id INTEGER NOT NULL,
    run_id VARCHAR NOT NULL,
    round INTEGER NOT NULL,
    prevalence FLOAT NOT NULL,
    adopters INTEGER NOT NULL,
    mean_score FLOAT NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(run_id) REFERENCES run (id)
);

CREATE INDEX IF NOT EXISTS ix_roundmetric_run_id ON roundmetric (run_id);

CREATE TABLE IF NOT EXISTS judgescore (
    id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    score FLOAT NOT NULL,
    rationale VARCHAR NOT NULL,
    judge_model VARCHAR NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(message_id) REFERENCES message (id)
);

CREATE INDEX IF NOT EXISTS ix_judgescore_message_id ON judgescore (message_id);
