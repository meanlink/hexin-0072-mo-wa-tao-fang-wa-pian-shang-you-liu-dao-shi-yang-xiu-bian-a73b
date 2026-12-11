CREATE TABLE teaching_tiles(
    code text PRIMARY KEY, label text NOT NULL, channel_count smallint NOT NULL CHECK(channel_count BETWEEN 1 AND 8)
);
CREATE TABLE glaze_channels(
    tile_code text REFERENCES teaching_tiles(code),
    channel smallint NOT NULL,
    groove_width_mm double precision NOT NULL CHECK(groove_width_mm BETWEEN 1 AND 12),
    target_gap_mm double precision NOT NULL CHECK(target_gap_mm BETWEEN 0.1 AND 3),
    PRIMARY KEY(tile_code,channel)
);
