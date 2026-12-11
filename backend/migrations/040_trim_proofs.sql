CREATE TABLE flow_predictions(
    trial_id bigint NOT NULL REFERENCES trim_trials(id),
    revision smallint NOT NULL,
    shape text NOT NULL CHECK(shape IN ('joined','stepped')),
    measured_gap double precision NOT NULL CHECK(measured_gap>=0),
    embedding_x double precision NOT NULL,
    embedding_y double precision NOT NULL,
    PRIMARY KEY(trial_id,revision)
);
CREATE TABLE trimming_notes(
    trial_id bigint NOT NULL,
    original_revision smallint NOT NULL,
    trim_tag text NOT NULL UNIQUE,
    residual_limit double precision NOT NULL CHECK(residual_limit BETWEEN 0.1 AND 3),
    PRIMARY KEY(trial_id,original_revision),
    FOREIGN KEY(trial_id,original_revision) REFERENCES flow_predictions(trial_id,revision)
);
