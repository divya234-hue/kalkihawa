-- KalKiHawa live record (PostgreSQL 17). Safe to run again: everything is "IF NOT EXISTS" / "OR REPLACE".
-- The rules live IN the database, so the job cannot break them even by mistake:
--   * every table is insert-only (UPDATE, DELETE and TRUNCATE raise an error)
--   * the database sets created_at itself, from public.kalkihawa_now()
--   * a prediction is refused unless its bulletin date is today in IST (no backfilling)
--   * is_live is decided by the database: created before 21:00 IST on the bulletin date
-- The job's own database user can only SELECT and INSERT (see scripts/db_setup.py).

-- The only clock the rules use. Tests replace it with a fixed time; the job user cannot (only the owner can).
CREATE OR REPLACE FUNCTION public.kalkihawa_now() RETURNS timestamptz
LANGUAGE sql STABLE AS $$ SELECT now() $$;

CREATE TABLE IF NOT EXISTS job_runs (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id           uuid NOT NULL UNIQUE,
    github_run_id    text,
    bulletin_date    date NOT NULL,
    started_at       timestamptz NOT NULL,
    finished_at      timestamptz NOT NULL,
    final_run        boolean NOT NULL,
    status           text NOT NULL CHECK (status IN ('ok', 'incomplete', 'error')),
    cities_predicted int NOT NULL,
    cities_already   int NOT NULL,
    cities_skipped   int NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS predictions (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 uuid NOT NULL,
    city                   text NOT NULL,
    bulletin_date          date NOT NULL,
    target_date            date NOT NULL CHECK (target_date = bulletin_date + 1),
    model_version          text NOT NULL,
    predicted_aqi          double precision NOT NULL CHECK (predicted_aqi BETWEEN 0 AND 500),
    predicted_change       double precision NOT NULL,
    aqi_today              int NOT NULL CHECK (aqi_today BETWEEN 0 AND 500),
    persistence_aqi        int NOT NULL CHECK (persistence_aqi = aqi_today),
    warning_level          text NOT NULL CHECK (warning_level IN ('none', 'Caution', 'Alert')),
    shap_base              double precision NOT NULL,
    shap_values            jsonb NOT NULL,
    features               jsonb NOT NULL,
    weather_hours_not_day1 int NOT NULL CHECK (weather_hours_not_day1 BETWEEN 0 AND 21),
    sources                jsonb NOT NULL,
    created_at             timestamptz NOT NULL DEFAULT now(),
    is_live                boolean NOT NULL DEFAULT false,
    UNIQUE (city, target_date, model_version)
);

CREATE TABLE IF NOT EXISTS actuals (
    city                  text NOT NULL,
    date                  date NOT NULL,
    aqi                   int NOT NULL CHECK (aqi BETWEEN 0 AND 500),
    category              text NOT NULL,
    prominent_pollutant   text,
    stations_participated int,
    stations_total        int,
    source                text NOT NULL,
    pdf_sha256            text NOT NULL,
    run_id                uuid NOT NULL,
    created_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (city, date)
);

-- A later bulletin that disagrees with a stored actual is recorded here; the stored actual is never changed.
CREATE TABLE IF NOT EXISTS actual_conflicts (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city        text NOT NULL,
    date        date NOT NULL,
    stored_aqi  int NOT NULL,
    new_aqi     int NOT NULL,
    pdf_sha256  text NOT NULL,
    run_id      uuid NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Every time a city gets no prediction, and why. Never a guessed value instead.
CREATE TABLE IF NOT EXISTS skipped (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      uuid NOT NULL,
    city        text NOT NULL,
    target_date date NOT NULL,
    reason      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------- rules ----------
CREATE OR REPLACE FUNCTION public.set_created_at() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
    NEW.created_at := public.kalkihawa_now();  -- the database sets the time, never the job
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION public.check_new_prediction() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
DECLARE
    now_ist timestamp := public.kalkihawa_now() AT TIME ZONE 'Asia/Kolkata';
BEGIN
    NEW.created_at := public.kalkihawa_now();
    IF NEW.bulletin_date <> now_ist::date THEN
        RAISE EXCEPTION 'prediction refused: bulletin date % is not today (% IST); predictions are never backfilled',
            NEW.bulletin_date, now_ist::date;
    END IF;
    NEW.is_live := now_ist < NEW.bulletin_date + time '21:00';
    RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION public.refuse_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% on % is not allowed: this table is insert-only', TG_OP, TG_TABLE_NAME;
END $$;

CREATE OR REPLACE TRIGGER predictions_check BEFORE INSERT ON predictions
    FOR EACH ROW EXECUTE FUNCTION public.check_new_prediction();

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['job_runs', 'predictions', 'actuals', 'actual_conflicts', 'skipped'] LOOP
        IF t <> 'predictions' THEN
            EXECUTE format('CREATE OR REPLACE TRIGGER %I_created_at BEFORE INSERT ON %I
                            FOR EACH ROW EXECUTE FUNCTION public.set_created_at()', t, t);
        END IF;
        -- statement level: refused even when no row would be touched
        EXECUTE format('DROP TRIGGER IF EXISTS %I_no_truncate ON %I', t, t);
        EXECUTE format('CREATE OR REPLACE TRIGGER %I_insert_only BEFORE UPDATE OR DELETE OR TRUNCATE ON %I
                        FOR EACH STATEMENT EXECUTE FUNCTION public.refuse_change()', t, t);
    END LOOP;
END $$;

-- ---------- live accuracy (live predictions only, once the actual is known) ----------
CREATE OR REPLACE VIEW live_accuracy_by_city AS
SELECT p.model_version, p.city, count(*) AS days,
       avg(abs(p.predicted_aqi - a.aqi))   AS model_mae,
       avg(abs(p.persistence_aqi - a.aqi)) AS persistence_mae
FROM predictions p
JOIN actuals a ON a.city = p.city AND a.date = p.target_date
WHERE p.is_live
GROUP BY p.model_version, p.city;

CREATE OR REPLACE VIEW live_accuracy AS
SELECT model_version, sum(days) AS days, count(*) AS cities,
       avg(model_mae) AS avg_city_model_mae, avg(persistence_mae) AS avg_city_persistence_mae
FROM live_accuracy_by_city
GROUP BY model_version;
