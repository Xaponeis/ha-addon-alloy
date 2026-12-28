# Alloy (private CA)

![Supports amd64 Architecture](https://img.shields.io/badge/amd64-yes-green.svg)
![Supports aarch64 Architecture](https://img.shields.io/badge/aarch64-yes-green.svg)

Ship Home Assistant OS systemd journal logs to Grafana Loki using Grafana Alloy.

**What this fork adds:**

- `loki_ca_pem`: push to a Loki whose HTTPS certificate comes from a private CA (step-ca, for example)
- `drop_audit_details`: leave out kernel audit records that have no level
- `stderr_info_containers`: plain stderr lines are info, not errors, for the containers you name
- `container_label`: another name for the `container_name` label

Replaces the abandoned Promtail add-on, which fails on HAOS 11+ due to the systemd 252+ compact journal format.

Fork of [sporqist/ha-addon-alloy](https://github.com/sporqist/ha-addon-alloy), which builds on [ecohash-co/ha-addon-alloy](https://github.com/ecohash-co/ha-addon-alloy) - thanks to both. Vibe coded: this fork's changes were written with an AI coding assistant.

For full documentation, see the **Documentation** tab after installing.

---

The Grafana Labs Marks are trademarks of Grafana Labs. I am not affiliated with, endorsed or sponsored by Grafana Labs or its affiliates.
