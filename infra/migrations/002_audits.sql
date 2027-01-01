CREATE TABLE audits (
    id uuid PRIMARY KEY,
    owner_digest text NOT NULL,
    key_digest text NOT NULL,
    url text NOT NULL,
    locale text NOT NULL,
    page_limit integer NOT NULL CHECK (page_limit BETWEEN 1 AND 5),
    state text NOT NULL DEFAULT 'queued'
        CHECK (state IN ('queued', 'running', 'complete', 'partial', 'failed')),
    reason text,
    version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    deadline timestamptz NOT NULL,
    lease uuid,
    lease_until timestamptz,
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 2),
    dispatched boolean NOT NULL DEFAULT false,
    cursor_pos integer NOT NULL DEFAULT 0,
    skips jsonb NOT NULL DEFAULT '{}',
    UNIQUE (owner_digest, key_digest)
);
CREATE INDEX audit_expiry ON audits (expires_at);
CREATE INDEX audit_owner_created ON audits (owner_digest, created_at);
CREATE INDEX audit_pending ON audits (deadline, lease_until) WHERE state IN ('queued','running');

CREATE TABLE audit_outbox (
    audit_id uuid PRIMARY KEY REFERENCES audits ON DELETE CASCADE,
    due_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX outbox_due ON audit_outbox (due_at);

CREATE TABLE audit_pages (
    id uuid PRIMARY KEY,
    audit_id uuid NOT NULL REFERENCES audits ON DELETE CASCADE,
    position integer NOT NULL,
    url text NOT NULL,
    status integer,
    skip text,
    observed_at timestamptz NOT NULL,
    evidence jsonb NOT NULL,
    UNIQUE (audit_id, url),
    UNIQUE (audit_id, position)
);

-- A deletion cannot reset abuse limits. Keep no report ID or plaintext identifiers.
CREATE TABLE audit_charges (
    bucket text NOT NULL,
    charged_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_bucket ON audit_charges (bucket, charged_at);
CREATE INDEX charge_expiry ON audit_charges (charged_at);
