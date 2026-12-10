CREATE TABLE IF NOT EXISTS incidents (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
    description text NOT NULL CHECK (char_length(description) BETWEEN 1 AND 2000),
    severity text NOT NULL CHECK (severity IN ('Low', 'Medium', 'High', 'Critical')),
    status text NOT NULL DEFAULT 'New' CHECK (status IN ('New', 'In Progress', 'Resolved')),
    created_at timestamptz NOT NULL DEFAULT now()
);
