-- Extra indexes, applied by backend/seeds/run.py after db/schema.sql (idempotent; db/schema.sql stays untouched).
-- Each one is here because EXPLAIN (with enable_seqscan = off) still chose a sequential scan for a hot query.

-- Worker outbox (app/outbox.py): every tick claims queued WhatsApp / SMS / push rows, oldest first, FOR UPDATE SKIP LOCKED.
create index if not exists ix_notification_outbox on core.notification (created_at) where status = 'queued';

-- POST /api/platform/devices: a push token moves to whoever signs in with it (lookup by token across users).
create index if not exists ix_device_push_token on core.device (push_token) where push_token is not null;
