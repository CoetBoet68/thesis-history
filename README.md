# Thesis history

[Reproduce the thesis results](evaluation/README.md)

The history service stores chats and messages for the meeting workspace.
Keep this service private. The authenticated frontend resolves the account
from its server-side session and supplies one `X-Workspace-Owner` header
on every history request. Strip any browser-supplied value. The history
service trusts the frontend's HTTP Basic identity to assert any account.

## Account boundaries

- Each owner is a nonzero, hyphenated UUID. Malformed, blank, combined or
  repeated owner headers fail with HTTP 400. Missing or invalid service
  authentication fails with HTTP 401.
- A missing header selects the legacy owner
  `00000000-0000-0000-0000-000000000001` for pre-login service clients.
  Reserve this account for the original owner's existing conversation
  history. A signed-in frontend must send an explicit header even for this
  account.
- Chat creation takes the owner from the header. Listing, reading, renaming
  and deleting resolve chats within that owner. The chat determines access
  to its embedded history, message list and new messages. Request bodies
  cannot transfer ownership or override the target chat. A foreign chat
  and a missing chat both return the same HTTP 404.
- Successful requests echo an explicitly supplied owner header, including
  HTTP 204 deletes. Responses to requests without the header and error
  responses omit it. The JSON schemas stay unchanged.

## Upgrade and rollback

1. Back up PostgreSQL and confirm that the history database user can alter
   the `chats` table and create an index. Deploy history before enabling
   multi-account traffic. Keep access limited to the original owner until
   all old history and pre-login frontend replicas have stopped.
2. Startup runs transactional schema initialization under an advisory lock.
   It adds `chats.owner_id UUID NOT NULL` with the legacy UUID as its
   constant default, then creates `ix_chats_owner_activity` over owner,
   last activity and creation date. Existing IDs and message rows stay
   intact. The first upgrade holds a table lock through index creation.
   Schedule a quiet window for large histories. A lock wait over five
   seconds fails startup and rolls back that transaction. Investigate
   contention before restarting.
3. Use an authenticated, read-only `GET /chats` with the expected owner
   header before enabling writes. Verify the echoed header on each
   successful request. An old binary would silently ignore the header,
   including on a write. Test separate accounts against the upgraded
   service before reopening access.

If a rollout fails, pause traffic and keep the added column and index.
The old binary ignores ownership and exposes every chat. Once another
account has stored data, use an owner-aware release for recovery. Keep
the frontend login boundary in place as well. The legacy default only
supports older writers during the single-owner transition.

## Local checks

Run `tests/run-postgres` from this repository with Python 3 and a local
Docker daemon. The script builds the service from the repository root,
adds a test-only HTTP client, then runs FastAPI integration tests against
an isolated PostgreSQL 16 container with temporary storage and no published
ports. It removes its containers, network and temporary image tags on exit.
Tests cover fresh and upgraded schemas, simultaneous starts, authorization,
response headers, cross-account reads and writes, and cascading deletion.
