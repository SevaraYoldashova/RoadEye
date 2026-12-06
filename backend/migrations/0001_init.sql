-- RoadEye initial schema. Image bytes are never stored in the database, only paths and metadata.

CREATE TABLE users (
    id            bigserial PRIMARY KEY,
    email         text        NOT NULL UNIQUE CHECK (email = lower(email) AND length(email) BETWEEN 3 AND 254),
    password_hash text        NOT NULL,
    display_name  text        NOT NULL CHECK (length(display_name) BETWEEN 1 AND 100),
    role          text        NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'reviewer', 'admin')),
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE reports (
    id                   bigserial PRIMARY KEY,
    user_id              bigint REFERENCES users (id) ON DELETE SET NULL,
    image_path           text,
    annotated_image_path text,
    image_original_name  text,
    image_mime           text,
    image_size_bytes     bigint  CHECK (image_size_bytes IS NULL OR image_size_bytes >= 0),
    image_width          integer CHECK (image_width IS NULL OR image_width > 0),
    image_height         integer CHECK (image_height IS NULL OR image_height > 0),
    damage_category      text    NOT NULL CHECK (damage_category IN
        ('pothole', 'longitudinal_crack', 'transverse_crack', 'alligator_crack', 'other_damage')),
    confidence           numeric(5, 4) CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    latitude             double precision NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude            double precision NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    location_description text    NOT NULL DEFAULT '' CHECK (length(location_description) <= 300),
    description          text    NOT NULL DEFAULT '' CHECK (length(description) <= 2000),
    verification_status  text    NOT NULL DEFAULT 'unverified' CHECK (verification_status IN
        ('unverified', 'verified', 'rejected')),
    source               text    NOT NULL CHECK (source IN ('ai_model', 'ai_demo', 'manual', 'seed_demo')),
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_reports_created_at      ON reports (created_at);
CREATE INDEX idx_reports_category        ON reports (damage_category);
CREATE INDEX idx_reports_status          ON reports (verification_status);
CREATE INDEX idx_reports_lat_lng         ON reports (latitude, longitude);
CREATE INDEX idx_reports_user_id         ON reports (user_id);
CREATE INDEX idx_reports_source          ON reports (source);

CREATE TABLE detections (
    id            bigserial PRIMARY KEY,
    report_id     bigint NOT NULL REFERENCES reports (id) ON DELETE CASCADE,
    category      text   NOT NULL CHECK (category IN
        ('pothole', 'longitudinal_crack', 'transverse_crack', 'alligator_crack', 'other_damage')),
    raw_label     text   NOT NULL DEFAULT '',
    confidence    numeric(5, 4) NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    bbox_x        double precision NOT NULL CHECK (bbox_x BETWEEN 0 AND 1),
    bbox_y        double precision NOT NULL CHECK (bbox_y BETWEEN 0 AND 1),
    bbox_w        double precision NOT NULL CHECK (bbox_w BETWEEN 0 AND 1),
    bbox_h        double precision NOT NULL CHECK (bbox_h BETWEEN 0 AND 1),
    is_demo       boolean NOT NULL DEFAULT false,
    model_name    text,
    model_version text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_detections_report_id ON detections (report_id);

CREATE TABLE report_notes (
    id         bigserial PRIMARY KEY,
    report_id  bigint NOT NULL REFERENCES reports (id) ON DELETE CASCADE,
    user_id    bigint REFERENCES users (id) ON DELETE SET NULL,
    body       text   NOT NULL CHECK (length(body) BETWEEN 1 AND 2000),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_report_notes_report_id ON report_notes (report_id);

-- Server-side record of every /detections/analyze result, so that saving a report
-- never has to trust detections sent back by the client.
CREATE TABLE analyses (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id              bigint REFERENCES users (id) ON DELETE SET NULL,
    image_path           text   NOT NULL,
    annotated_image_path text   NOT NULL,
    image_original_name  text,
    image_mime           text   NOT NULL,
    image_format         text   NOT NULL,
    image_size_bytes     bigint NOT NULL,
    image_width          integer NOT NULL,
    image_height         integer NOT NULL,
    mode                 text   NOT NULL CHECK (mode IN ('model', 'demo')),
    is_demo              boolean NOT NULL,
    model_name           text,
    model_version        text,
    confidence_threshold double precision NOT NULL CHECK (confidence_threshold BETWEEN 0 AND 1),
    processing_ms        integer NOT NULL CHECK (processing_ms >= 0),
    result               jsonb  NOT NULL,
    consumed_report_id   bigint REFERENCES reports (id) ON DELETE CASCADE,
    created_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_analyses_user_id    ON analyses (user_id);
CREATE INDEX idx_analyses_created_at ON analyses (created_at) WHERE consumed_report_id IS NULL;
