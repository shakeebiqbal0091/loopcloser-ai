# Backup and Recovery — LoopCloser AI (local development)

**Milestone:** M2 deliverable "Backup/restore procedure" (DEVELOPMENT_ROADMAP M2; SECURITY "Regular backups and restore tests")\
**Version:** 1.1.0\
**Scope:** the local PostgreSQL 17 database run by `docker-compose.yml` (container `loopcloser-postgres`, volume `loopcloser-ai_loopcloser-pgdata`). Production backup, retention and off-site storage are decided before M8 (open decisions #4 and #5).

All commands are PowerShell, run from the repository root, with Docker Desktop running. They work inside the container, so no database password is typed or shown.

## 1. What is and is not backed up

| Backed up | Not backed up |
|---|---|
| The whole `loopcloser` database: every table and row, the Alembic version, constraints, triggers (including the append-only history protections) and indexes | `loopcloser_test`: disposable; the test suite rebuilds it |
| | Database roles and passwords: recreated by Docker Compose from the git-ignored root `.env` |
| | `.env` files: secrets; keep the password in a password manager |

A backup contains personal data (emails, commitment text, audit history). It is not encrypted. Keep it out of Git (the `backups/` folder and `*.dump` files are git-ignored) and never share it.

## 2. Create a backup

```powershell
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$name = "loopcloser-$stamp.dump"
docker exec loopcloser-postgres pg_dump -U loopcloser -d loopcloser --format=custom --file="/tmp/$name"
New-Item -ItemType Directory -Force backups | Out-Null
docker cp "loopcloser-postgres:/tmp/$name" "backups/$name"
docker exec loopcloser-postgres rm "/tmp/$name"
(Get-FileHash "backups/$name" -Algorithm SHA256).Hash | Set-Content "backups/$name.sha256"
```

`pg_dump` takes a consistent snapshot while the database stays usable. The file is written inside the container and then copied out, so PowerShell never alters its bytes. Copy important backups to a second location (another disk); `backups/` on this computer is lost if the computer is.

## 3. Check a backup's integrity

```powershell
$name = "loopcloser-<stamp>.dump"
(Get-FileHash "backups/$name" -Algorithm SHA256).Hash -eq (Get-Content "backups/$name.sha256").Trim()
docker cp "backups/$name" "loopcloser-postgres:/tmp/$name"
docker exec loopcloser-postgres pg_restore --list "/tmp/$name" | Out-Null; $LASTEXITCODE
```

The first line must print `True` (the file is unchanged since it was made) and the last `0` (PostgreSQL can read the whole archive). A backup is trusted only after a test restore (section 4).

## 4. Test restore (never touches the development database)

Restore into a new, separate database, then compare it with the source.

```powershell
docker exec loopcloser-postgres createdb -U loopcloser loopcloser_restore_check
docker exec loopcloser-postgres pg_restore -U loopcloser -d loopcloser_restore_check --exit-on-error --single-transaction "/tmp/$name"
$LASTEXITCODE   # must be 0
```

Verify with the read-only fingerprint script `backend/docker/verify_backup.sql` (row count and content checksum of every table, plus constraints, triggers and indexes):

```powershell
$sql = Get-Content backend/docker/verify_backup.sql -Raw
$restored = $sql | docker exec -i loopcloser-postgres psql -U loopcloser -d loopcloser_restore_check -At -F "|" -q
$source   = $sql | docker exec -i loopcloser-postgres psql -U loopcloser -d loopcloser -At -F "|" -q
@(Compare-Object $source $restored).Count   # must be 0
```

`0` differences means the copy is identical to the source. If the source changed after the backup was made, differences in the changed tables are expected; to prove a backup exactly, fingerprint the source immediately before creating it.

Clean up the verification copy afterwards (it is a copy made by this test, never the development database):

```powershell
docker exec loopcloser-postgres dropdb -U loopcloser loopcloser_restore_check
docker exec loopcloser-postgres rm "/tmp/$name"
```

## 5. Recover after data loss

Recovery replaces the development database, so it is done only on the owner's decision. Never drop the damaged database during recovery; keep it until the recovered one is verified.

**A. The database is damaged but the container works.** Restore and verify into `loopcloser_restore_check` (section 4, without the clean-up step), then swap names so the damaged copy is kept (stop the API first; renaming fails while anything is connected):

```powershell
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
docker exec loopcloser-postgres psql -U loopcloser -d postgres -c "ALTER DATABASE loopcloser RENAME TO loopcloser_damaged_$stamp"
docker exec loopcloser-postgres psql -U loopcloser -d postgres -c "ALTER DATABASE loopcloser_restore_check RENAME TO loopcloser"
```

**B. The Docker volume is lost.** `docker compose up -d --wait` creates a new empty `loopcloser` database (and `loopcloser_test`) using the password in the root `.env`. Restore into it with the `pg_restore` command of section 4, using `-d loopcloser`, then run the fingerprint script and `uv run alembic current` in `backend/` (expected: the head revision).

After either case, run `uv run alembic check` and `uv run pytest` in `backend/`.

## 6. If a restore fails

`--single-transaction` makes a restore all-or-nothing: on any error nothing is kept, and the target database stays empty (verified in the recovery test, 2026-12-18). Then:

1. Leave the original database untouched.
2. Read the first `pg_restore: error` line.
3. Check the backup's integrity (section 3); if it fails, use the next-newest backup.
4. Drop only the failed, empty target database and try again.

## 7. Limitations

- Manual. Data created after the latest backup is lost in a recovery; there is no continuous (point-in-time) backup.
- Backups are stored on the same computer unless copied elsewhere.
- Backups are unencrypted and contain personal data.
- No retention or deletion schedule yet (open decision #4); delete old backups manually.
- A backup restores to PostgreSQL 17 or newer (the dump comes from `pg_dump` 17).

## 8. Recovery test record

| Date | Backup | Result |
|---|---|---|
| 2026-12-18 | `loopcloser-20261218-134933.dump` (59,315 bytes, Alembic `0003`) | Checksum matched; archive readable (115 entries); restore exit 0; fingerprint identical to the source (15 tables, 86 constraints, 7 triggers, 43 indexes; 0 differences); append-only protection active in the copy; source unchanged by the backup. A deliberately damaged copy failed to restore (exit 1) and left 0 tables. Verification databases removed afterwards. |
| 2026-12-18 | `loopcloser-20261218-141915.dump` (63,089 bytes, Alembic `0004`) | Repeated after migration `0004`. Checksum matched; archive readable (123 entries, including `user_identities` and its guard trigger); restore exit 0 into `loopcloser_restore_check`; restored copy at Alembic `0004`; fingerprint identical to the source (16 tables, 91 constraints, 8 triggers, 46 indexes; 0 differences); append-only protection on `audit_events` active in the copy; development database unchanged. Verification database removed afterwards. This backup was taken before the owner linked an Auth0 identity later the same day: it contains 0 identity records, and the identity link and its `identity_linked` audit event are not in it. |
