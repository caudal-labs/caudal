# Configuring Caudal

Most installs need four settings: the database, the API key, how fast to forget, and which clock decides an event's age. Everything else has a default that works.

- [The four settings to look at](#the-four-settings-to-look-at)
- [Recipes](#recipes)
- [How to set a setting](#how-to-set-a-setting)
- [How fast to forget](#how-fast-to-forget)
- [All settings](#all-settings)
- [Don't change these on a server with data](#dont-change-these-on-a-server-with-data)
- [Memory and limits](#memory-and-limits)
- [Health and metrics](#health-and-metrics)

## The four settings to look at

| Setting | Environment variable | Default | Change it when |
|---|---|---|---|
| Database | `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD` | `jdbc:postgresql://localhost:5432/caudal`, `caudal`, `caudal` | Always, outside local development. Caudal needs PostgreSQL; it creates its tables itself on start (Flyway). |
| API key | `CAUDAL_API_KEY` | `changeme` | Always, before anyone else can reach the server. Clients send it as `Authorization: Bearer <key>`. |
| Half-life | `CAUDAL_HALF_LIFE` | 13.5 minutes | Your agents work at another pace, such as chat (2 minutes). Each space can also have its own: see [How fast to forget](#how-fast-to-forget). |
| Decay clock | `CAUDAL_DECAY_CLOCK` | `arrival` | You send events late or replay old history: set `event`. |

## Recipes

**A chat assistant.** Users switch topics and come back within minutes.

```bash
CAUDAL_HALF_LIFE=2m
```

Or keep the server default and give each user's space its own half-life, if the same server also serves slower work:

```bash
curl -X PUT "$CAUDAL_URL/api/v1/spaces/user:123/settings" \
  -H "Authorization: Bearer $CAUDAL_API_KEY" -H "Content-Type: application/json" \
  -d '{"halfLifeSeconds": 120}'
```

**A coding agent, the MCP server or the Claude Code hooks.** The defaults suit a working session. Nothing to change beyond the database and the key.

**Replaying past conversations or sending events in batches later.** Set `CAUDAL_DECAY_CLOCK=event` and send each event's `timestamp`. Caudal then decays each event from when it happened, not from when it arrived. Timestamps in the future count as the arrival time, so a client can't make an event look newer than it is.

**Production.**

```bash
SPRING_DATASOURCE_URL=jdbc:postgresql://db.internal:5432/caudal
SPRING_DATASOURCE_USERNAME=caudal
SPRING_DATASOURCE_PASSWORD=...          # from your secret store
CAUDAL_API_KEY=...                      # from your secret store, long and random
```

Then check `CAUDAL_AUTH_DISABLED` is not `true`, put the server behind TLS (a load balancer or a reverse proxy: Caudal itself serves plain HTTP), and keep `/actuator` reachable only from inside your network (see [Health and metrics](#health-and-metrics)).

## How to set a setting

Every setting has a property name, such as `caudal.half-life`, and an environment variable: upper case, with `.` and `-` replaced by `_`, such as `CAUDAL_HALF_LIFE`. Pick one way:

- **Environment variables**, the usual way with Docker: `docker run -e CAUDAL_HALF_LIFE=2m ...`, or under `environment:` in `docker/docker-compose.yml`, which already lists the four main settings.
- **Command-line arguments**: `java -jar caudal-server.jar --caudal.half-life=2m`.
- **A file**: put an `application.yml` next to the jar, or point to one with `SPRING_CONFIG_ADDITIONAL_LOCATION=/etc/caudal/`. The defaults are in [server/src/main/resources/application.yml](../server/src/main/resources/application.yml).

When the same setting is set twice, command-line arguments win over environment variables, which win over files.

Durations, such as `caudal.half-life`, take a number and a unit: `90s`, `2m`, `1h`, `1d`. A number without a unit counts as milliseconds, so always write the unit.

## How fast to forget

Every edge has a score. Each event adds its `intensity` to the score, and the score halves every half-life. That one number decides most of how Caudal behaves.

| Use | Half-life | Why |
|---|---|---|
| Chat | 2 minutes | Best in the [benchmark](../benchmark/RESULTS.md): the agent found the item the user meant in 86% of cases, against 59% at 13.5 minutes |
| A working session: coding, research, a support ticket | 13.5 minutes (default) | A topic from earlier in the session still counts; one from yesterday doesn't |
| A project or an account over days | 1 day or more | Long-running interests should stay |

There are three places to set it. The most specific one wins:

1. **A space's own half-life**: `PUT /api/v1/spaces/{id}/settings` with `{"halfLifeSeconds": 120}`. It's saved in the database and survives restarts. Send `{"halfLifeSeconds": null}` to go back to the server default, and `GET` the same path to see which value a space uses and where it comes from (`"source": "space"` or `"server"`). It must be between 1 second and 1 year.
2. **The server default as a time**: `CAUDAL_HALF_LIFE`, such as `2m`.
3. **The server default as a decay rate**: `CAUDAL_DECAY_PER_BUCKET`, the share of a score lost per time step (30 seconds). The default `0.0253` halves a score in about 13.5 minutes. To convert: `decay per bucket = 1 - 0.5^(30 / half-life in seconds)`. This older setting is kept for existing installs; prefer `CAUDAL_HALF_LIFE`.

A changed half-life applies at once, also to edges that already exist: from each edge's last update onwards, they fade at the new rate.

**How long an edge lives.** Caudal drops an edge once its score falls below `caudal.min-score-to-keep` (one millionth). An edge with score 1 gets there after about 20 half-lives: 40 minutes at a 2-minute half-life, about 4.5 hours at 13.5 minutes. The event log keeps the raw events for `caudal.wal-retention-days` either way.

## All settings

### Decay and scoring

| Property | Environment variable | Default | What it does |
|---|---|---|---|
| `caudal.half-life` | `CAUDAL_HALF_LIFE` | not set | The server's default half-life, such as `2m`. Wins over `decay-per-bucket`. |
| `caudal.decay-per-bucket` | `CAUDAL_DECAY_PER_BUCKET` | `0.0253` | The same default as the share of a score lost per bucket. Used when `half-life` isn't set. |
| `caudal.decay-clock` | `CAUDAL_DECAY_CLOCK` | `arrival` | `arrival`: an event's age counts from when the server received it. `event`: from the event's own `timestamp` (never later than its arrival). Events without a timestamp always use arrival. |
| `caudal.bucket-size-seconds` | `CAUDAL_BUCKET_SIZE_SECONDS` | `30` | The time step. Decay happens once per bucket, so two events in the same bucket count as simultaneous. See [Don't change these](#dont-change-these-on-a-server-with-data). |
| `caudal.deposit-scale` | `CAUDAL_DEPOSIT_SCALE` | `1.0` | Multiplies every event's intensity. Only useful to rescale all scores at once; scores are relative anyway. |
| `caudal.min-score-to-keep` | `CAUDAL_MIN_SCORE_TO_KEEP` | `0.000001` | Edges whose score has decayed below this are dropped, which keeps memory in check. |

### Limits

| Property | Environment variable | Default | What it does |
|---|---|---|---|
| `caudal.max-edges` | `CAUDAL_MAX_EDGES` | `100000` | Per space. Above it, Caudal drops the weakest edges first. |
| `caudal.max-nodes` | `CAUDAL_MAX_NODES` | `10000` | Not enforced yet: a space can hold more entities than this. Only `max-edges` limits a space today. |

### Pathways

`POST /pathways` sends random walkers ("ants") through the graph. Its `mode` picks how many and how far:

| Property | Environment variable | Default |
|---|---|---|
| `caudal.pathways.fast.ants`, `.max-steps` | `CAUDAL_PATHWAYS_FAST_ANTS`, `CAUDAL_PATHWAYS_FAST_MAX_STEPS` | `50`, `4` |
| `caudal.pathways.balanced.ants`, `.max-steps` | `CAUDAL_PATHWAYS_BALANCED_ANTS`, `CAUDAL_PATHWAYS_BALANCED_MAX_STEPS` | `200`, `6` |
| `caudal.pathways.deep.ants`, `.max-steps` | `CAUDAL_PATHWAYS_DEEP_ANTS`, `CAUDAL_PATHWAYS_DEEP_MAX_STEPS` | `500`, `10` |
| `caudal.alpha` | `CAUDAL_ALPHA` | `1.0` |

More ants give steadier results and take longer. `alpha` above 1 makes walkers prefer strong edges more; below 1 makes them explore weak ones.

### Persistence

Every event is written to the event log in PostgreSQL before it's applied. Every few minutes Caudal saves a snapshot of each space; on restart it loads the latest snapshot and replays the events logged after it, each at the time it arrived, so scores come back as they were.

| Property | Environment variable | Default | What it does |
|---|---|---|---|
| `caudal.snapshot-interval-seconds` | `CAUDAL_SNAPSHOT_INTERVAL_SECONDS` | `300` | How often to save snapshots. Shorter means a faster restart and more writes. |
| `caudal.snapshots-to-keep` | `CAUDAL_SNAPSHOTS_TO_KEEP` | `3` | Older snapshots of a space are deleted. |
| `caudal.wal-retention-days` | `CAUDAL_WAL_RETENTION_DAYS` | `7` | Logged events older than this are deleted, when the next snapshot is saved. |

### Security

| Property | Environment variable | Default | What it does |
|---|---|---|---|
| `caudal.auth.api-key` | `CAUDAL_API_KEY` | `changeme` | The one key the server accepts, as `Authorization: Bearer <key>` or `Token <key>`. |
| `caudal.auth.disabled` | `CAUDAL_AUTH_DISABLED` | `false` | `true` accepts every request without a key. Only for local development. |

There is one key per server, and every client that has it can read and write every space. To keep tenants apart, run a server per tenant, or put a gateway in front that checks which spaces each caller may use.

### Server

| Property | Environment variable | Default | What it does |
|---|---|---|---|
| `server.port` | `SERVER_PORT` | `8080` | The HTTP port. |
| `spring.datasource.url` | `SPRING_DATASOURCE_URL` | `jdbc:postgresql://localhost:5432/caudal` | The PostgreSQL database. |
| `spring.datasource.username` | `SPRING_DATASOURCE_USERNAME` | `caudal` | |
| `spring.datasource.password` | `SPRING_DATASOURCE_PASSWORD` | `caudal` | |
| | `JAVA_TOOL_OPTIONS` | | JVM options, such as `-XX:MaxRAMPercentage=75` for the heap. |

## Don't change these on a server with data

- **`caudal.bucket-size-seconds`.** Stored scores count time in buckets. With another bucket size, every stored edge suddenly looks younger or older than it is. Choose it before the first event. Smaller buckets tell close events apart better: in the benchmark, 5-second buckets raised accuracy from 0.86 to 0.88 with hand-made labels and left it at 0.86 with labels from an LLM, so 30 seconds is fine for most uses. If you change it, set the decay with `CAUDAL_HALF_LIFE` and not `CAUDAL_DECAY_PER_BUCKET`: the same decay per bucket means a different half-life with another bucket size.
- **`caudal.decay-clock` from `event` back to `arrival`** changes how the next restart replays events that have timestamps. Pick one per server.

## Memory and limits

Caudal keeps every space in memory, and memory grows with the number of edges: a space at the 100,000-edge limit takes tens of megabytes. Most spaces stay far smaller, because decay drops old edges. A message that names n entities adds n edges from the user plus n × (n − 1) between the entities, so long lists of entities in one event grow a space fastest.

To size a server, multiply your active spaces by their typical edges, and leave room: the JVM heap is set with `JAVA_TOOL_OPTIONS` (see [Server](#server)). `GET /api/v1/spaces` lists every space with its entity, edge and event counts.

## Health and metrics

| Path | What it shows |
|---|---|
| `/actuator/health` | `{"status":"UP"}` once the server and the database work. Use it for container health checks. |
| `/actuator/prometheus` | Metrics in Prometheus format: query times (`caudal_query_focus_seconds`, `_next_`, `_pathways_`), ingest time and count (`caudal_events_ingest_seconds`, `caudal_events_ingested_total`), events logged (`caudal_wal_appended_total`), snapshot time and size (`caudal_snapshot_duration_seconds`, `caudal_snapshot_bytes_total`), and recovery time (`caudal_recovery_replay_seconds`). |
| `/actuator/metrics` | The same metrics as JSON. |

`/actuator` paths don't need the API key. If the server is reachable from outside your network, block them at your proxy, or limit them with `management.endpoints.web.exposure.include=health`.
