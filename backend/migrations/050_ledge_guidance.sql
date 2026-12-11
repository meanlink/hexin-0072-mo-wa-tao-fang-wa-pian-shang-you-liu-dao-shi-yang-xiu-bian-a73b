-- 倒坎（反向齿阶）判读与“磨哪一端”的工签
-- 近端应一路升、远端应一路降；相邻两齿逆着方向超过 0.10 mm 即挂釉，判为倒坎。
-- 判分时把两端倒坎快照落库；待修边时按规则为师傅指定一端并出签。

ALTER TABLE flow_predictions ADD COLUMN near_ledges jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE flow_predictions ADD COLUMN far_ledges jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE flow_predictions ADD COLUMN ledge_count smallint NOT NULL DEFAULT 0;
ALTER TABLE flow_predictions ADD COLUMN grind_end text;
ALTER TABLE flow_predictions ADD CONSTRAINT flow_predictions_grind_end_check
    CHECK (grind_end IS NULL OR grind_end IN ('near', 'far'));

-- 试样最近一次实际磨过的一端（按原试样即可查回上一回磨的是哪一头）
ALTER TABLE trim_trials ADD COLUMN last_ground_end text;
ALTER TABLE trim_trials ADD CONSTRAINT trim_trials_last_ground_end_check
    CHECK (last_ground_end IS NULL OR last_ground_end IN ('near', 'far'));

-- 修边完工记录：记下实际磨的一端与该端倒坎齿位，供复测与查样追溯
ALTER TABLE trimming_notes ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY;
ALTER TABLE trimming_notes ADD COLUMN ground_end text;
ALTER TABLE trimming_notes ADD COLUMN ground_teeth jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE trimming_notes ADD COLUMN work_tag text;
ALTER TABLE trimming_notes ADD CONSTRAINT trimming_notes_ground_end_check
    CHECK (ground_end IS NULL OR ground_end IN ('near', 'far'));

-- 一个槽位可同时有十二片试样各录各的两端；旧的“每槽位仅一条活动 trial”
-- 唯一索引与整批送评冲突，改为普通索引，trial 主键与状态机仍保证每条记录独立。
DROP INDEX IF EXISTS active_channel_trial;
CREATE INDEX IF NOT EXISTS trim_trials_tile_channel_idx ON trim_trials(tile_code, channel);

-- 工签：每次待修边修订只出一张，签上写明本次磨哪端、该端哪些齿位有倒坎。
-- 一个修订一张签，重复出签幂等；完工后置 completed，旧签重交不再新增修边次数。
CREATE TABLE trim_work_tags(
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trial_id bigint NOT NULL REFERENCES trim_trials(id),
    revision smallint NOT NULL CHECK (revision BETWEEN 1 AND 5),
    tag text NOT NULL UNIQUE,
    side text NOT NULL CHECK (side IN ('near', 'far')),
    teeth jsonb NOT NULL DEFAULT '[]'::jsonb,
    tooth_indices jsonb NOT NULL DEFAULT '[]'::jsonb,
    ledges jsonb NOT NULL DEFAULT '[]'::jsonb,
    other_side_ledges jsonb NOT NULL DEFAULT '[]'::jsonb,
    ledges_by_end jsonb NOT NULL DEFAULT '{}'::jsonb,
    state text NOT NULL DEFAULT 'issued' CHECK (state IN ('issued', 'completed')),
    note_id bigint,
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (trial_id, revision)
);
CREATE INDEX trim_work_tags_trial_idx ON trim_work_tags(trial_id);
