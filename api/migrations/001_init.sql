CREATE TABLE IF NOT EXISTS solves (
  id               bigserial PRIMARY KEY,
  site             text        NOT NULL CHECK (site IN ('leetcode','neetcode')),
  submission_id    text        NOT NULL,
  user_name        text        NOT NULL,
  site_slug        text        NOT NULL,
  problem_key      text        NOT NULL,
  problem_number   int,
  title            text,
  difficulty       text        NOT NULL CHECK (difficulty IN ('Easy','Medium','Hard')),
  site_difficulty  text        CHECK (site_difficulty IN ('Easy','Medium','Hard')),
  lang             text,
  started_at       timestamptz,
  solved_at        timestamptz NOT NULL,
  active_seconds   int         NOT NULL CHECK (active_seconds >= 0),
  wall_seconds     int,
  attempt_count    int,
  solo_solve       boolean,
  used_hints       boolean,
  opened_solutions boolean,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (site, submission_id)
);
CREATE INDEX IF NOT EXISTS solves_user_diff_time ON solves (user_name, difficulty, solved_at);
CREATE INDEX IF NOT EXISTS solves_user_key ON solves (user_name, problem_key);

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_ro') THEN
    GRANT SELECT ON solves TO grafana_ro;
  END IF;
END $$;
