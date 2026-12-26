-- Phase 3 foundation: read-only historical catalog for the API runtime.
BEGIN;
GRANT SELECT ON stp.source_catalog TO stp_runtime;
COMMIT;
