-- Existing version 1 reports keep their original evidence and no analysis.
ALTER TABLE audit_pages ADD COLUMN analysis jsonb;
