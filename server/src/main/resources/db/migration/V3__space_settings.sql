-- Per-space settings, such as a faster decay for a chat space than for a coding project.
CREATE TABLE IF NOT EXISTS space_settings (
    space_id           VARCHAR(255) PRIMARY KEY,
    half_life_seconds  DOUBLE PRECISION NOT NULL,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);
