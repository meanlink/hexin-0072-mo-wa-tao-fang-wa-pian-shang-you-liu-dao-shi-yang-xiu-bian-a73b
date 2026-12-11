CREATE TABLE trim_trials(
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tile_code text NOT NULL,
    channel smallint NOT NULL,
    owner bigint NOT NULL REFERENCES users(id),
    revision smallint NOT NULL DEFAULT 1 CHECK(revision BETWEEN 1 AND 5),
    state text NOT NULL DEFAULT 'recording' CHECK(state IN ('recording','queued','needs_trim','checked','archived')),
    archived_by bigint REFERENCES users(id),
    FOREIGN KEY(tile_code,channel) REFERENCES glaze_channels(tile_code,channel),
    UNIQUE(id,revision)
);
CREATE UNIQUE INDEX active_channel_trial ON trim_trials(tile_code,channel) WHERE state<>'archived';
CREATE TABLE flow_scans(
    trial_id bigint NOT NULL REFERENCES trim_trials(id),
    revision smallint NOT NULL,
    endpoint text NOT NULL CHECK(endpoint IN ('near','far')),
    points_mm double precision[] NOT NULL CHECK(cardinality(points_mm)=6),
    PRIMARY KEY(trial_id,revision,endpoint)
);
