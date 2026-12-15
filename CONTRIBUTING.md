# Contributing to netmap

Thanks for your interest in this project! `netmap` started as a small personal
tool to solve a real need from past network/sysadmin work (MikroTik, UniFi,
general network discovery), and it's now open source and open to improvement.

Contributions of any size are welcome:

- 🐛 **Bug reports** — open an issue with steps to reproduce, your OS, and
  Python version.
- 💡 **Feature ideas** — e.g. CSV/JSON export, a visual topology diagram,
  change tracking between scans, support for other network vendors (Ubiquiti
  EdgeRouter, pfSense, OPNsense, Cisco, etc.).
- 🔧 **Pull requests** — fixes, new integrations, documentation improvements,
  tests. Please open an issue first for anything non-trivial so we can agree
  on the approach before you invest time.
- 📖 **Documentation** — clarifications, translations, usage examples.

## Development setup

```bash
git clone https://github.com/grkmefedrsn34/networkmap.git
cd networkmap
pip install -r requirements.txt
```

`nmap` must also be installed on your system (see the README for
platform-specific instructions).

## Guidelines

- Keep changes focused — one feature or fix per pull request.
- Match the existing code style (plain, readable Python, no unnecessary
  dependencies).
- Never commit real credentials, IPs, or `config.json` with live values —
  only `config.example.json` should be tracked.
- If you add a new integration (a new router/controller vendor, for
  example), follow the pattern in `mikrotik_source.py` / `unifi_source.py`:
  a standalone module exposing a `get_*_data()` function that returns a list
  of normalized device dicts (`mac`, `ip`, `hostname`, `interface`,
  `status`, `source`).

## Code of conduct

Be respectful and constructive. This is a small side project maintained in
spare time, so response times may vary — thanks for your patience.
