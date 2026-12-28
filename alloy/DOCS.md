# Alloy (private CA)

Ship Home Assistant OS logs to a remote [Grafana Loki](https://grafana.com/oss/loki/) instance using [Grafana Alloy](https://grafana.com/docs/alloy/latest/).

This add-on replaces the deprecated Promtail add-on, which is incompatible with modern HAOS versions (11+) due to systemd 252+ compact journal format changes.

## Configuration

The defaults ship the journal **as journald recorded it**: job `systemd-journal`, stream labels `hostname`, `unit`, `level`, and `level` meaning the journal priority. Everything that transforms it is an option that defaults off.

| Option | Default | What it does |
|---|---|---|
| `loki_url` | *(required)* | Grafana Loki push endpoint, e.g. `http://192.168.1.45:3100/loki/api/v1/push`. The address of the machine Grafana Loki runs on: `localhost` is the add-on itself, so the add-on refuses it. Put credentials into the options below, not into the URL: `user:password@` or `?token=...` in a URL is masked in the log, but stands in clear in the generated config and the debug UI |
| `loki_username` / `loki_password` | *(empty)* | Basic auth for the push, as Grafana Cloud and most reverse proxies require. The password is kept in a 0600 file, never in the generated config. Over an `http://` URL the add-on warns: the credentials are then readable on the network |
| `loki_bearer_token` | *(empty)* | Sent as `Authorization: Bearer …` instead, for a token-checking proxy. Set this **or** a username, not both - the add-on refuses both |
| `loki_tenant_id` | *(empty)* | Sent as `X-Scope-OrgID`, for a multi-tenant Grafana Loki. Not needed for Grafana Cloud or a single-tenant Loki |
| `loki_ca_pem` | *(empty)* | The certificate (PEM) of a private CA that signed your Grafana Loki's HTTPS certificate. When set, **only** this CA is trusted for the push, not the public ones. See [Private CA](#private-ca) |
| `loki_max_retries` | `0` | How often a failed push is retried before its batch is dropped. `0` = until it succeeds; `10` gives up after about 8.5 to 13.5 minutes. While a push retries, Grafana Alloy stops reading and the journal holds the lines, so a Grafana Loki outage delays them - as long as the journal still has them when it ends. See **Health and restarts** |
| `log_level` | `info` | Grafana Alloy's own verbosity (`debug`, `info`, `warn`, `error`) |
| `job` | `systemd-journal` | The `job` label on every stream. Set it if this instance should be told apart from other journals in the same Grafana Loki |
| `stream_labels` | `hostname`, `unit`, `level` | Which journal fields become **stream labels**. Also available: `syslog_identifier`, `container_name`, `transport`, `priority`. Every added label multiplies streams in your Grafana Loki - add deliberately |
| `structured_metadata` | `false` | Carry `syslog_identifier`, `container_name`, `transport` and `priority` as [structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/) on every line - queryable, but not streams. **Needs Grafana Loki 2.9+ with structured metadata enabled (schema v13)**; a Grafana Loki without it rejects the whole push, which is why this is off by default |
| `level_from_message` | `false` | Docker's journald driver logs a container's stderr at priority `err`, so an add-on's `WARN` or `INFO` line written to stderr arrives as `level="error"`. When on, container lines at that priority get `level` re-derived from the head of the line (its first 80 characters), where the leftmost level wins: a lowercase level as the first word (`info: ...`, `s6-rc: info: ...`, `[warn] ...`), logfmt `level=...` in any case, a bare `WARN`/`INFO`/... token, or a lowercase level in brackets (`[warn]` after a timestamp). A line that starts with `ERROR` stays an error, whatever it mentions later. A logfmt `level=` further on is the fallback; without any, `error`. Off = the journal's own priority, untouched |
| `stderr_info_containers` | *(empty)* | Regex of container names (for example `app_core_ssh`) whose stderr lines are `info` when they name no level, where `level_from_message` would leave them at `error`. For programs that write everything to stderr, such as an SSH server. A line that does name a level keeps it: `error: ...` stays an error. Needs `level_from_message`; same characters as `multiline_containers`. Empty = off |
| `drop_audit_details` | `false` | Leaves out the kernel audit records of type `SYSCALL` and `PROCTITLE`. They only describe the process behind an audited event, have no priority and so no `level`, and come in numbers when Docker changes the firewall. The event's own record is still sent, an AppArmor denial (`AVC`) included, but without the details of these two |
| `container_label` | `container_name` | The name of the container's name in Grafana Loki, as a stream label (when `container_name` is in `stream_labels`) or as structured metadata, for example `container` to match other sources. Letters, digits and `_`; a name the add-on or Grafana Loki already uses (`level`, `job`, `host` and so on) is refused, but a typo is not: it becomes a label of its own. `stream_labels` keeps saying `container_name`. Changing it starts new streams, and queries that use the old name find only the older lines |
| `strip_ansi` | `false` | Removes terminal colour codes (`ESC [ ... m`) from every line before anything else reads it. Home Assistant, the Supervisor and Zigbee2MQTT colour their output; the codes are garbage in Grafana and break `|=` searches. Off = the line as the journal recorded it |
| `multiline_containers` | *(empty)* | Regex of container names (for example `homeassistant\|hassio_supervisor`) whose Python tracebacks are joined into one entry. Docker's journald driver writes every traceback line as its own entry; with this, a line that does not start with a timestamp (or Python's `--- Logging error ---`) is appended to the record before it, for up to 3 s and 128 lines. The joined entry keeps the first line's timestamp and labels, and `level_from_message` reads its level from that first line. Letters, digits and regex characters only, no `(?` flags. Empty = off |
| `host_label` | *(empty)* | When set, every line gets a static `host` stream label with this value instead of `hostname` (which is then not set, even if chosen in `stream_labels`). For a Grafana Loki whose other sources already name the machine with `host`. Empty = `hostname` as chosen |
| `additional_config` | *(empty)* | Raw Grafana Alloy config appended to the generated file, validated before Grafana Alloy starts |
| `debug_ui` | `false` | Grafana Alloy's unauthenticated debug UI on `0.0.0.0` instead of loopback, for debugging with a mapped host port (see [Debug UI](#debug-ui)) |

**Grafana Cloud:** the stack's *Loki* details page has the push URL and the user ID. Create an access policy token with the `logs:write` scope for the password:

```yaml
loki_url: "https://logs-prod-012.grafana.net/loki/api/v1/push"
loki_username: "123456"
loki_password: "glc_…"
```

`hostname` is the HA OS hostname, which is `homeassistant` on every default install. If you ship more than one instance to the same Grafana Loki, set a distinct `job` per instance (or distinct hostnames).

### Private CA

If your Grafana Loki uses HTTPS with a certificate from your own CA (step-ca, for example), Home Assistant OS does not know that CA and every push fails. Nothing in the log says so by default: Grafana Alloy logs a push it is going to retry only with `log_level: debug`, as `x509: certificate signed by unknown authority`. Put the CA's certificate into `loki_ca_pem`. Use **Edit in YAML** (the ⋮ menu of the Configuration tab), with a `|` so that the lines stay lines:

```yaml
loki_url: "https://loki.example.com/loki/api/v1/push"
loki_ca_pem: |
  -----BEGIN CERTIFICATE-----
  (your CA certificate)
  -----END CERTIFICATE-----
```

- Paste the **root CA certificate**. It is public; the CA's private key never belongs here, and the add-on refuses one.
- It replaces the public CAs for this connection, it does not add to them. Several certificates can follow each other, for example the old and the new root while you rotate the CA.
- Lost line breaks are restored. Anything other than certificates is refused at start, with the reason in the log.
- The host name in `loki_url` must still be in the server certificate (as a subject alternative name).
- It applies to the Grafana Loki push only, not to `metrics_url` or `metrics_remote_write_url`, and it is ignored with `raw_config`.

### Metrics (optional)

Off by default. When on, the add-on scrapes one OpenMetrics endpoint - by default Home Assistant's own `/api/prometheus` - and remote-writes it to a Prometheus-compatible endpoint. Nothing else changes.

| Option | Default | What it does |
|---|---|---|
| `metrics_enabled` | `false` | Turn the scrape on |
| `self_metrics` | `false` | Also send Grafana Alloy's own metrics, as job `alloy`: build info and, per component, `loki_write_sent_entries_total`, `loki_write_dropped_entries_total`, `loki_write_batch_retries_total` - what tells a pipeline that ships from one that only runs. Needs `metrics_remote_write_url`; uses `metrics_interval` and `metrics_instance` |
| `metrics_url` | `http://homeassistant:8123/api/prometheus` | What to scrape. The default is Home Assistant Core as seen from the add-on network, a path only (a query string is refused); it only answers if `prometheus:` is in your `configuration.yaml` ([docs](https://www.home-assistant.io/integrations/prometheus/)) |
| `metrics_token` | *(empty)* | Bearer token for the scrape. For Home Assistant: a **long-lived access token of a dedicated user** (see below). Stored in a 0600 file inside the add-on, never in the generated config. Over an `http://` `metrics_url` (the default is one) the add-on warns that the token crosses the network unencrypted |
| `metrics_remote_write_url` | *(required when enabled)* | Where to send the metrics, e.g. `http://192.168.1.45:9090/api/v1/write` (Prometheus needs `--web.enable-remote-write-receiver`), or a hosted endpoint |
| `metrics_remote_write_user` / `metrics_remote_write_password` | *(empty)* | Basic auth for the remote_write, as hosted Prometheus services (Grafana Cloud and others) require. A password without a user is refused |
| `metrics_instance` | *(container hostname)* | The `instance` label on the metrics. Neither the add-on nor Grafana Alloy can see the Home Assistant OS hostname, so set this to name your host |
| `metrics_interval` | `60s` | Scrape interval, a whole number above zero with `s`, `m` or `h` (for example `30s` or `2m`). The timeout is derived (half the interval, at most 10s), so a very short interval means a very short timeout - a large Home Assistant (hundreds of entities) may need several seconds to answer `/api/prometheus`. Keep this at `15s` or more on big instances |
| `metrics_job` | `homeassistant` | The `job` label on the metrics |

**A token for Home Assistant, least privilege:** create a *user* (Settings → People → Users tab), not a person - a person would become an entity the scrape exports. The `/api/prometheus` endpoint only needs to read, so put the user in the read-only group; the UI does not offer it, but from an admin session the websocket command `{"type":"config/auth/update","user_id":"<id>","group_ids":["system-read-only"],"local_only":true}` does. Then log in as that user once and create a long-lived access token under Profile → Security. That token can read every entity and control none.

## Debug UI

Grafana Alloy's debug UI (component health, pipeline graph) has no authentication. By default it listens on the add-on's **loopback only**: the health check and `self_metrics` reach it there; Home Assistant Core, the other apps and the host do not. Its profiling endpoints (`/debug/pprof`) and its support bundle (`/-/support`, which would hand out the configuration, Grafana Alloy's log and profiles) are switched off either way.

To use the UI temporarily, turn on `debug_ui` (Grafana Alloy then listens on `0.0.0.0`) and set a host port for `12345/tcp` in the add-on's Network settings. While it is on, every app on the app network can reach the UI too. Clear both again afterwards.

Grafana Alloy does not get the `SUPERVISOR_TOKEN` the Supervisor gives every app: this add-on never calls the Supervisor, so its environment variable is removed before Grafana Alloy starts (`sys.env("SUPERVISOR_TOKEN")` in `additional_config` is empty).

## Health and restarts

- The image's health check asks Grafana Alloy's `/-/ready` every 30 s. Home Assistant restarts an add-on that turns unhealthy **only when Watchdog is on** (the add-on's Info tab). Watchdog is off by default; turn it on.
- A crash of Grafana Alloy is restarted inside the add-on, at least one second apart. A crash *series* - three within 60 s, typically a configuration that parses but cannot start, such as a bad `additional_config` - stops the add-on instead, with the reason in its log. Home Assistant then shows it as stopped, and Watchdog (when on) restarts it a limited number of times.
- A Grafana Loki outage delays lines instead of losing them (`loki_max_retries: 0`): the journal is the buffer. It is not unlimited: journald rotates the oldest entries out at its size limit, so an outage that outlasts the journal loses what was rotated out before Grafana Alloy read it. What is in memory - up to about 11 MiB, one batch plus Grafana Alloy's queue - is lost if the add-on restarts during the outage. On every start Grafana Alloy resumes from its saved position but never reads back further than 7 hours (its `max_age`), so lines older than that are skipped when the add-on was stopped, or restarted during an outage, for longer. After Grafana Loki returns, the next attempt can take up to 5 minutes (the longest backoff). With a value above 0, a batch is dropped once its retries are used up; `self_metrics` counts those in `loki_write_dropped_entries_total`.
- None of this notices a Grafana Loki that rejects everything (a 4xx answer such as `401` drops the batch at once; only `429`, rate limiting, is retried like a server error), nor a pipeline that ships nothing. Alert on the receiving side when the stream goes silent: `absent_over_time({job="systemd-journal"}[30m])`, with your own `job` and host label. `count_over_time(...) == 0` does not work for this: a silent stream returns no series at all, so the comparison never fires.

## Expert: raw configuration mode

`raw_config: true` turns the add-on into a plain Grafana Alloy runner: the generated pipeline is not written at all, and **Additional Grafana Alloy configuration becomes the whole configuration** - your own `loki.source.journal`, your own relabelling with whatever label names you prefer, your own outputs. Every other option except `log_level` and `debug_ui` is ignored, and the generated file says so at its top. (`loki_url` is still a required field of the form; any URL satisfies it in this mode.) The journal is still mounted at `/var/log/journal` (or `/run/log/journal`), and the AppArmor profile is unchanged, so anything the built-in pipeline can read, yours can too.

This exists so that the built-in options can stay few and conventional (`hostname`, `unit`, `level` are what the ecosystem's dashboards expect) while nobody is locked out of doing it differently. The configuration is still validated before start.

One thing to know when writing your own pipeline: set the `job` label in a `loki.process` stage (`stage.static_labels { values = { job = "..." } }`), not in `loki.source.journal`'s `labels`. Grafana Alloy 1.19.0–1.19.2 overwrite a job declared on the source with the component id ([grafana/alloy#6980](https://github.com/grafana/alloy/issues/6980)); a stage-set label is honoured by every version. The built-in pipeline does it this way.

## Advanced: Additional Config

The `additional_config` option lets you append raw Grafana Alloy config blocks. They can send to the generated outputs: `loki.write.loki.receiver` always, and `prometheus.remote_write.metrics.receiver` when any metrics option is on (that needs `metrics_remote_write_url`). For example, to also scrape another Prometheus endpoint:

```
prometheus.scrape "extra" {
  targets    = [{ __address__ = "192.168.1.50:9100" }]
  forward_to = [prometheus.remote_write.metrics.receiver]
}
```

Files are out of reach: the add-on mounts no Home Assistant directory (not `/config`) and its AppArmor profile grants no access to one, so `loki.source.file` cannot read, for example, `home-assistant.log`. Home Assistant Core's log is already in the journal.

Note: This is injected as-is into the config file. Syntax errors will prevent Grafana Alloy from starting.

Keep secrets out of it where you can. A password written here is in the generated file, and on a syntax error the parser quotes the lines around it in the add-on log - which this add-on ships to Grafana Loki. Grafana Alloy masks attributes it types as secrets in its UI, but not the source text.

## Troubleshooting

- **No logs in Grafana Loki**: Check that `loki_url` is reachable from HAOS. Try `ping <loki-host>` from the SSH add-on. A `401` or `403` in the add-on log means the credentials are missing or wrong.
- **No logs in Grafana Loki, and no error in the add-on log**: a push that is retried (no connection, a TLS error, a 5xx answer) is logged only with `log_level: debug`. Set it, look for `error sending batch, will retry`, and set it back.
- **`x509: certificate signed by unknown authority`** (with `log_level: debug`): the certificate of your Grafana Loki comes from a CA the add-on does not trust. Set `loki_ca_pem`, or check that it holds the right CA (see [Private CA](#private-ca)).
- **Add-on crashes on start**: Check the add-on log for Grafana Alloy config errors. Set `log_level: debug` for verbose output.
- **"timestamp too old" in Grafana Loki**: Normal on first start. Grafana Alloy reads back up to 7 hours of journal (its `max_age`); Grafana Loki rejects entries older than its `reject_old_samples_max_age`. Resolves in 1-2 minutes.
- **AppArmor**: the Grafana Alloy process runs under a custom profile. Denials show on the HA OS host as `journalctl _TRANSPORT="audit"` lines with `apparmor="DENIED"` (or `"ALLOWED"` while the profile is in complain mode). Report them with the line quoted; they are the input for tightening the profile.

## Updates

This fork is updated by hand. The original repository follows Grafana Alloy and base image releases with Renovate; this one merges those changes from it, so a new Grafana Alloy arrives here later than there. The `renovate.json` and the revision workflow come from the original and do nothing here, because Renovate is not installed on this fork.

Every pull request builds the image and runs it **under its AppArmor profile in enforce mode against a real journal and a real Grafana Loki**. Merging it publishes the image, and Home Assistant's per-add-on auto-update installs it, when that is on.

**One version, one image.** A version is published once and its tag never moves. The same version string therefore means the same image on every host, and a change that is not in a new version is in no image at all: the gate fails a pull request that changes the image, the profile or the options without one.

That is acceptable **because the blast radius is bounded**: a bad update stops log shipping from one host. It does not touch Home Assistant Core, the Supervisor, or anything the house depends on. **Do not copy this posture onto an add-on that automations, heating, locks or lights depend on.**

What CI cannot reproduce is your host. So pair auto-update with an alert on the receiving side that fires when the journal stream goes silent (`absent_over_time({job="systemd-journal"}[30m])`, see **Health and restarts**). Home Assistant does **not** roll back an unhealthy add-on; it sits there until something notices.

**When a Grafana Alloy update fails the gate.** Some releases touch new files or need new syscalls. The gate then fails with `apparmor="DENIED"` lines naming the path, and nothing ships as long as the PR is not merged. That reads as "the profile needs a path", not "something broke": add the access to `apparmor.txt` in the same PR (as narrowly as the denial allows). Grafana Alloy 1.19 was the first case: its bundled Snowflake driver maps a library it extracts to `/tmp`, and its usage reporter reads the DMI UUID (reporting is off here).

**Rollback** is a release of the old content under a new version: every published tag stays on GHCR unchanged, but a version that already exists is never published again, so it cannot be "re-released". Revert the change and give it the next revision (`1.21.0.1` → `1.21.0.2`), or set `ALLOY_VERSION` back to the last good Grafana Alloy and use the next revision of that (`1.20.1.N`); Home Assistant installs it as an update. A single host can go back on its own by restoring the add-on from the backup Home Assistant takes before an update, when that option is on.

## Support

Report issues at: https://github.com/xaponeis/ha-addon-alloy/issues

This is a fork of [sporqist/ha-addon-alloy](https://github.com/sporqist/ha-addon-alloy), which builds on [ecohash-co/ha-addon-alloy](https://github.com/ecohash-co/ha-addon-alloy) (MIT) - thanks to both. Vibe coded: this fork's changes were written with an AI coding assistant. See `CHANGELOG.md`.

---

The Grafana Labs Marks are trademarks of Grafana Labs. We are not affiliated with, endorsed or sponsored by Grafana Labs or its affiliates.
