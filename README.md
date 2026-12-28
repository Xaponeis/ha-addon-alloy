# Home Assistant Alloy app for Grafana Loki over HTTPS with private CA support

Ship the Home Assistant OS systemd journal to [Grafana Loki](https://grafana.com/oss/loki/) with [Grafana Alloy](https://grafana.com/docs/alloy/latest/), and optionally metrics to Prometheus. A replacement for the deprecated Promtail add-on, which cannot read the journal of HAOS 11 and later.

## Why this fork

The original, [sporqist/ha-addon-alloy](https://github.com/sporqist/ha-addon-alloy), can push to a Loki over HTTPS only when a public CA signed its certificate. Many home networks run their own CA (step-ca, for example). Home Assistant OS does not know that CA, and the original has no option for it, so every push fails. This fork adds that option, and a few more that came up in daily use.

### What is different from the original

| | Original | This fork |
|---|---|---|
| Loki with a certificate from a private CA | not possible with the built-in options | `loki_ca_pem`: paste the CA certificate, and it is checked at start |
| Kernel audit details (`SYSCALL`, `PROCTITLE`), which arrive without a level | always sent | `drop_audit_details` leaves them out and keeps the event itself, such as an AppArmor denial |
| Programs that write everything to stderr, such as an SSH server | every line without a level is an `error` | `stderr_info_containers` makes those lines `info` for the containers you name; a line that says `error:` stays one |
| Label with the container's name | always `container_name` | `container_label` renames it, to `container` for example, to match your other sources |
| Host metrics (CPU, memory, disk, temperatures) | a second app, **Alloy (host metrics)** | not included: use the original for these |
| Updates of Grafana Alloy | automatic, with Renovate | merged from the original by hand, so they arrive later |

The new options are off by default: without them, this app ships the same lines and labels as the original. Everything else, and most of the work, comes from there (see [Credits](#credits)).

> **Written with AI assistance.** Most of this code was written with Claude Code, here and in dierochade's fork. Read the code before you rely on it. Every release has to pass an automated test gate first (see *Build and updates* below).

## Installation

1. Open **Settings** > **Apps** > **Install app**
2. Select **Menu** > **Repositories** > **Add**
3. Enter `https://github.com/xaponeis/ha-addon-alloy` and select **Add**
4. Install **Alloy (private CA)**
5. Set `loki_url`, start the app, and turn on **Watchdog** on its Info tab

Switching from another Alloy app: install this one, copy the options over (⋮ > **Edit in YAML**), stop the old one, start this one.

## Configuration

The only required option is your Loki push endpoint:

```yaml
loki_url: "http://xxx.xxx.xxx.xxx:3100/loki/api/v1/push"
```

All options: [alloy/DOCS.md](alloy/DOCS.md), or the app's **Documentation** tab.

## Features

**Logs**
- The whole HAOS journal: Core, Supervisor, every app, the host
- Basic auth, bearer token or tenant ID
- HTTPS with a certificate from a private CA (`loki_ca_pem`)
- Labels: `job`, `hostname`, `unit`, `level`; optional `syslog_identifier`, `container_name`, `transport`, `priority`
- `host_label`: a fixed `host` label instead of `hostname`
- Structured metadata
- Levels read from the message (`level_from_message`), plain stderr as info for chosen containers (`stderr_info_containers`)
- Kernel audit details left out (`drop_audit_details`)
- Another name for the `container_name` label, such as `container` (`container_label`)
- Colour codes removed (`strip_ansi`)
- Python tracebacks joined into one entry (`multiline_containers`)
- A Loki outage delays lines instead of losing them (`loki_max_retries`); limits: a restart during the outage loses what is in memory, and a start never reads back more than 7 hours of journal (see `DOCS.md`)
- Your own Grafana Alloy configuration (`additional_config`, `raw_config`)

**Metrics (optional)**
- Home Assistant's `/api/prometheus` to Prometheus remote write
- Grafana Alloy's own metrics (`self_metrics`)

**Safety and operation**
- AppArmor in enforce mode
- Crash loops stop the app instead of repeating
- Debug UI on loopback only (`debug_ui` for debugging), no profiling endpoints, no support bundle
- Credentials in protected files and masked in the log
- Health check

**Build and updates**
- Pre-built images on GHCR, published once per version
- Grafana Alloy verified against Grafana's checksums
- CI test gate: the image under its AppArmor profile against a real journal, Loki and Prometheus
- Grafana Alloy and base image updates come from the original repository, merged by hand
- Version = Grafana Alloy version + app revision (`1.23.0.3`); see [CHANGELOG.md](alloy/CHANGELOG.md)

## Credits

This add-on stands on the work of others - thank you all:

- [sporqist/ha-addon-alloy](https://github.com/sporqist/ha-addon-alloy), the repository this one is forked from.
- [ecohash-co/ha-addon-alloy](https://github.com/ecohash-co/ha-addon-alloy) by Jordan Miller, who created the add-on. sporqist's repository is a fork of it and added AppArmor, the CI test gate, pre-built images, Renovate and the host-metrics variant.
- [dierochade](https://github.com/dierochade), who fixed the test gate when it broke and wrote `host_label`, `strip_ansi`, `multiline_containers`, `loki_max_retries`, `self_metrics`, the crash-loop stop and a round of hardening in [their fork](https://github.com/dierochade/ha-addon-alloy). All of it is merged there, and so included here.

## License

MIT

---

The Grafana Labs Marks are trademarks of Grafana Labs. We are not affiliated with, endorsed or sponsored by Grafana Labs or its affiliates.
