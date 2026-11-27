# NammaNaadi — Data, Sharding and Low Latency

How the platform stores data so ingest, the AI engine and the family app stay fast as the number of elders grows.

Code: [`platform/app/db.py`](../platform/app/db.py) (shard router), [`main.py`](../platform/app/main.py) (routes).

---

## 1. Shard key: one elder = one shard

Almost every query is "this elder, this time range": a device upload, an engine run, a chart, an alert list. So the shard key is **`elder_id`**. All of one elder's time series sit on one shard:

- an upload locks **only that elder's shard**, never the whole database;
- the engine reads one small file per elder;
- shards never need cross-shard joins on the hot path.

```text
                        ┌──────────────────────── global.db ─────────────────────────┐
  login, accounts,      │ users · sessions · login_attempts · invites                │
  family access   ───►  │ elders (profile + SHARD MAP: elders.shard) · memberships   │
                        └────────────────────────────────────────────────────────────┘
                                 │ shard_of(elder_id)  (cached in memory)
          ┌──────────────────────┼──────────────────────┬──────────────────────┐
          ▼                      ▼                      ▼                      ▼
   shard_00.db            shard_01.db            shard_02.db            shard_03.db
   readings · rollups · alerts · assessments · model_state      (for the elders on that shard)
```

| Data | Where | Why |
|---|---|---|
| Users, sessions, login attempts, invites | global | Small; needed before we know any elder |
| Elders (profile, home, device key, **shard number**), memberships | global | Access control and the shard map |
| Readings, hourly rollups, alerts, assessments, model state | **shard of that elder** | 99 % of rows and all hot writes |

---

## 2. How routing works (prototype, implemented)

| Step | Code |
|---|---|
| New elder | `shard = elder_id mod N_SHARDS` (`db.pick_shard`), **stored in `elders.shard`** |
| Find shard | `db.shard_of(elder_id)`: read once from `elders.shard`, then served from an in-memory cache |
| Write | `with db.tx(shard)`: a write lock **per shard** — 4 shards = 4 uploads written in parallel |
| Read many elders | `db.group_by_shard(ids)` ⇒ **one query per shard** (elder list, alert feed), never one per elder |
| Delete (right to erasure) | `db.delete_elder_data`: shard rows first, then the global profile and memberships |
| Rebalance (later) | copy an elder's rows to the new shard, update `elders.shard`, clear the cache entry. No rehash of everyone (directory-based sharding) |

Settings: `NN_SHARDS` (default 4), `NN_DATA_DIR` (folder for `global.db` and `shard_XX.db`).

---

## 3. Latency optimisations (implemented)

| Optimisation | Effect |
|---|---|
| **Per-thread reused connections** | No connect + PRAGMA cost per request |
| **WAL journal + `synchronous=NORMAL`** | Readers never block the writer; fast commits |
| `mmap_size` 256 MB, `cache_size` 20 MB, `temp_store=MEMORY` | Hot pages served from memory |
| **Composite index `(elder_id, ts)`** on readings and alerts | Every range query is an index range scan |
| **Hourly rollups** (`WITHOUT ROWID`, primary key `(elder_id, hour)`) updated on every upload with one UPSERT | 14-day charts read ~336 rows instead of ~1,350+; API picks raw (≤ 72 h) or hourly automatically |
| Ingest = 1 indexed lookup (device key) + 2 writes on one shard | Upload returns in milliseconds; the AI runs afterwards in a background worker |
| Debounced job queue + several workers | Bursts of uploads for one elder run the engine once; different shards process in parallel |
| Per-elder model cache (retrained daily or when a new population model lands) | Engine runs don't retrain the AI every time |
| Batched per-shard queries for lists and feeds | The dashboard home screen costs (1 + number of shards) queries |

---

## 4. Production design (same key, managed database)

| Layer | Choice | Notes |
|---|---|---|
| Database | **PostgreSQL + Citus** | Distribute `readings`, `rollups`, `alerts`, `assessments`, `model_state` by **`elder_id`** (co-located); `users`, `memberships`, `elders` as reference / local tables on the coordinator |
| Time partitioning | Native Postgres partitions on `readings.ts` (daily) via `pg_partman` | Cheap retention: drop old partitions instead of `DELETE` |
| Compression | Citus columnar (or TimescaleDB compression on a single-node tier) for partitions older than 7 days | ~10× smaller history, faster scans for training |
| Rollups | Materialised hourly and daily rollups refreshed incrementally | Charts and model features |
| Cache | **Redis**: latest assessment per elder, open-alert counts, session lookups | Home screen < 50 ms |
| Ingest | MQTT (TLS) broker ⇒ queue (e.g. Redis Streams / Kafka) ⇒ ingest workers | Absorbs morning upload bursts; back-pressure |
| Engine | Separate worker pool, partitioned by shard | Scales independently of the web API |
| Region | Indian cloud region (Mumbai / Hyderabad) | DPDP data localisation, low latency for Karnataka |
| Backups | Point-in-time recovery, daily snapshots, restore drill monthly | |

### Capacity estimate (planning numbers)
| Item | Per elder | 100,000 elders |
|---|---|---|
| Readings | 96 / day | 9.6 M rows / day |
| Raw storage (≈ 80 B/row) | ≈ 7.7 KB / day | ≈ 0.77 GB / day ≈ 280 GB / year before compression |
| Upload rate | 1 per 15 min | ≈ 110 / s average, plan for 1,000 / s bursts |

Rule of thumb: start with **32 Citus shards** (logical) on 2–4 worker nodes; logical shards move between nodes later without changing the key.

### Latency targets
| Path | Target (p95) |
|---|---|
| Device upload accepted | < 100 ms |
| SOS from device to every family phone (server path) | < 5 s (the band also SMSes directly, independent of the server) |
| Dashboard home screen | < 300 ms |
| 14-day trend chart | < 500 ms |
| Engine run per elder | < 1 s |

---

## 5. Data protection built into the layout
- Device keys and personal profile only in `global`; shards hold no names, phones or emails.
- Model training and external model APIs receive only person-normalised features and a salted hash ID (see [07-MODELS-AND-TRAINING.md](07-MODELS-AND-TRAINING.md)).
- Deleting an elder removes their rows on the shard and in global (tested).
- Production: encryption at rest, TLS everywhere, row-level access checks in the API, audit log of who viewed what.
