# m3dns — Agent Guide

> This file is intended for AI coding agents. It describes the project structure, runtime behavior, and conventions you must follow when modifying this codebase.

## Project Overview

**m3dns** (Multiple Devices Dynamic DNS) is a Python utility that updates DNS name-server records for multiple devices in a subnet. It is especially designed for IPv6 subnets whose prefix is shorter than /64: when the ISP-assigned prefix changes, the tool derives a predictable EUI64 host-address from each device's MAC address and updates the corresponding AAAA records.

- **Language**: Python 3
- **Version**: 1.0.4
- **Repository**: https://github.com/croissantfish/m3dns
- **Author**: croissantfish

## Technology Stack

| Component | Purpose |
|-----------|---------|
| `flask` | HTTP server framework |
| `waitress` | Production WSGI server |
| `Flask-APScheduler` | Periodic background tasks inside the HTTP server |
| `requests` | HTTP client (declared in `setup.py`, though `curl` subprocesses are used for IP discovery) |
| `netaddr` | Normalising IPv6 addresses to verbose colon-hex format |
| `alibabacloud-alidns20150109` | Aliyun DNS API SDK V2.0 |

**Important**: `setup.py` uses `distutils.core.setup` (deprecated in Python 3.10+, removed in Python 3.12). The `requires=` list in `setup.py` is **missing `netaddr`**, which is present in `requirements.txt`. The Dockerfile works around this by directly `pip install`ing all dependencies instead of using `setup.py`.

## Project Structure

```
.
├── ddns.py                         # Flask HTTP server entry point
├── setup.py                        # distutils packaging (version 1.0.4)
├── requirements.txt                # Runtime dependencies
├── Dockerfile                      # Alpine-based container (Python 3.15)
├── docker-compose.yml              # Docker Compose / Swarm example
├── README.md                       # Human-facing documentation
├── AGENTS.md                       # This file
├── config/
│   └── rr_mac_example.csv          # Example: rr → MAC mapping
├── tokens/
│   └── ali_token_example.csv       # Example: Aliyun access-token CSV
├── systemd-service/
│   ├── m3dns.service               # systemd unit for CLI mode
│   └── m3dns.timer                 # systemd timer (runs every 5 min)
└── m3dns/
    ├── __init__.py                 # Package exports
    ├── __main__.py                 # CLI entry point (`python -m m3dns`)
    ├── service_providers/          # DNS-provider plugins
    │   ├── __init__.py             # Provider registry & factory
    │   ├── base.py                 # Abstract base class `BaseDdnsService`
    │   └── aliyun.py               # Aliyun DNS implementation
    └── utils/                      # Shared utilities
        ├── __init__.py             # Re-exports
        ├── api.py                  # Public-IP detection (multi-provider, multiprocess)
        ├── args.py                 # CLI argument parser
        ├── eui64.py                # MAC → EUI64 address converter
        └── utils.py                # Helpers: `get_record_type`, `load_rr_mac`, `NameAndMac`
```

## Runtime Architecture

The project can be operated in two modes.

### 1. HTTP Server Mode

Entry: `ddns.py`

- A Flask application served by `waitress`.
- On startup it reads **environment variables** (`IPV4`, `IPV6`, `DOMAIN`, `TOKEN_FILE`, `RM_FILE`, `PROVIDER`).
- `Flask-APScheduler` registers a background job (`update_ddns_records`) that fires every 300 seconds (5 minutes), with a 10-second delay on first start.
- `GET /` — health indicator.
- `GET /force-update` — triggers an immediate DNS update (same logic as the scheduled job).

### 2. CLI / One-Shot Mode

Entry: `python -m m3dns`

- Parses command-line flags (`-4`, `-6`, `-d`, `-t`, `-rl`, `-p`).
- Fetches public IP(s), walks the `rr_mac` CSV, and updates DNS records once.
- Suitable for `cron` or `systemd` timers.

### DNS Update Flow

1. **Discover public prefix** — `m3dns.utils.api` spawns multiple `curl` subprocesses against several public IP APIs (`ip.sb`, `ipify`, `icanhazip`, `ifconfig.co`) in parallel via `multiprocessing`. The first valid response wins; both IPv4 and IPv6 results are validated, failures are logged, and IPv6 results are normalised with `netaddr.IPAddress(..., dialect=netaddr.ipv6_verbose)`.
2. **Derive per-device addresses** — For IPv6, the first four hextets of the public address become the `/64` prefix. Each MAC address from the CSV is converted to an EUI64 host part via `m3dns.utils.eui64.mac2eui64`.
3. **Sync with DNS provider** — `m3dns.service_providers.aliyun.Aliyun` queries existing records. It then adds, updates, or deletes-and-recreates records so that exactly one A/AAAA record per `(rr, type)` pair remains, matching the newly discovered IP.

## Code Organization & Module Details

### `m3dns/service_providers/`

- **`base.BaseDdnsService`** defines the plugin interface:
  - `get_existed_records(subname, ver4)` → `dict`
  - `update_name_records(rr, ip, ver4)` → `None`
- **`aliyun.Aliyun`** is the only concrete implementation today. It reads a CSV token file (second row, columns 3 & 4 → `AccessKeyId`, `AccessKeySecret`) and talks to the Aliyun DNS API (`cn-hangzhou` region).
- To add a new provider, subclass `BaseDdnsService`, implement the two abstract methods, and register the class in `service_providers/__init__.py` (`AVAILABLE_PROVIDERS`).

### `m3dns/utils/`

- **`api.py`** — Do **not** refactor the `multiprocessing` + `Queue` pattern without careful testing; the parallel external-API queries are the project's only fallback mechanism.
- **`eui64.py`** — `mac2eui64(mac, prefix)` returns a full IPv6 address when a prefix is given, or just the EUI64 identifier when `prefix` is `None`.
- **`utils.py`** — `load_rr_mac(path)` skips the CSV header and returns a list of `NameAndMac` namedtuples.
- **`args.py`** — Uses the standard `argparse` module. `check_arguments` asserts that at least one of `--ipv4` / `--ipv6` is set and that the provider exists.

## Configuration

### Environment Variables (HTTP mode)

| Variable | Required | Description |
|----------|----------|-------------|
| `IPV4` | No | Set to any value to enable A-record updates. |
| `IPV6` | No | Set to any value to enable AAAA-record updates. |
| `DOMAIN` | Yes | Root domain (e.g. `example.com`). |
| `TOKEN_FILE` | Yes | Path to provider access-token CSV. |
| `RM_FILE` | Yes | Path to rr→MAC mapping CSV. |
| `PROVIDER` | Yes | Must be `aliyun` (only supported provider). |

At least one of `IPV4` or `IPV6` must be set.

### CSV Formats

**Token file** (`tokens/ali_token_example.csv`):
```csv
UserPrincipalName,Password,AccessKeyId,AccessKeySecret
example_username,,EXAMPLEACCESSKEYID,EXAMPLEACCESSKEYSECRET
```
Only the second row matters; columns 3 and 4 are the Aliyun credentials.

**RR→MAC file** (`config/rr_mac_example.csv`):
```csv
rr,mac
*,01-23-45-67-89-AB
@,01-23-45-67-89-AB
pc,AB-CD-EF-01-23-45
nas,CD-EF-01-78-90-AB
```
Each row maps a DNS record name (`*`, `@`, or a subdomain) to a MAC address. The MAC is used for IPv6 EUI64 generation and ignored for IPv4.

## Build, Run & Deploy

### Local Development

```bash
# Create a virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Run HTTP Server

```bash
export IPV6=1
export DOMAIN=example.com
export TOKEN_FILE=tokens/ali_token_example.csv
export RM_FILE=config/rr_mac_example.csv
export PROVIDER=aliyun

waitress-serve ddns:app
```

Trigger an update manually:
```bash
curl http://localhost:8080/force-update
```

### Run CLI (one-shot)

```bash
python3 -m m3dns -6 -d example.com -t tokens/ali_token_example.csv -rl config/rr_mac_example.csv
```

### systemd Timer (recommended for CLI scheduling)

1. Edit `systemd-service/m3dns.service`: set `WorkingDirectory` and the `-t`/`-rl` paths to match your machine.
2. Symlink the unit and timer files into `/etc/systemd/system/`.
3. Enable and start:
   ```bash
   systemctl enable m3dns.service m3dns.timer
   systemctl start m3dns.timer
   ```

### Docker

```bash
docker compose up
```

The compose file expects:
- `./config/` mounted to `/config`
- A Docker secret named `alitoken` backed by `tokens/ali_token_example.csv`
- IPv6 enabled on the default network (`enable_ipv6: true`)

## Code Style Guidelines

- The project uses **4-space indentation**.
- Import order: standard library → third-party → local (`from .base import …`).
- Logging is configured at module level with `logging.basicConfig(format='%(asctime)s %(levelname)s %(message)s', level=logging.INFO)`.
- Comments are all in English. Prefer English for new comments.
- Type hints are used sparingly; follow the existing convention when adding new functions.
- No formal linter/formatter (Black, Ruff, etc.) is configured. Keep changes minimal and consistent with surrounding code.

## Testing

**There is currently no test suite.** If you add tests, place them in a top-level `tests/` directory and use `pytest`. Because the code relies heavily on external network APIs (public IP services) and cloud-provider SDKs, any new tests should mock:
- `subprocess.run` calls in `m3dns.utils.api`
- Aliyun SDK clients in `m3dns.service_providers.aliyun`

## Security Considerations

- **Credential storage**: Access tokens are stored in plain CSV files. The `.gitignore` already ignores `tokens/` and `config/` to prevent accidental commits. Ensure this stays in place.
- **Docker secrets**: The `docker-compose.yml` demonstrates passing the token file via Docker Swarm secrets (`/run/secrets/alitoken`). Prefer this pattern in production over bind-mounting the raw CSV.
- **External APIs**: Public IP discovery relies on third-party HTTPS endpoints. The code does not verify certificates explicitly; it relies on `curl`'s default CA bundle.
- **No input sanitisation** beyond `assert` statements. When modifying CLI or HTTP entry points, validate file paths and provider names before use.

## Known Issues & Notes for Agents

- **Do not break the multiprocessing fallback** in `m3dns/utils/api.py`. The parallel `curl` processes are the only resilience mechanism when one IP API is down.
- **Aliyun is the only provider** today. If asked to add a new provider, implement `BaseDdnsService` and register it in `AVAILABLE_PROVIDERS`.
- **IPv6 logic depends on EUI64**. Changing `mac2eui64` or the prefix-slicing logic (`':'.join(public_ipv6_addr.split(':')[:4]) + '::/64'`) will directly affect how IPv6 addresses are generated.
- **`setup.py` / `requirements.txt` mismatch**: `setup.py` is missing `netaddr` in its `requires` list. If you update either file, keep them in sync.
- **Distutils deprecation**: `setup.py` uses `distutils.core.setup`, which is removed in Python 3.12. The Dockerfile avoids this by `pip install`ing directly. Consider migrating to `setuptools` or `pyproject.toml` if touching packaging.
- **`README.md` endpoint discrepancy**: The README mentions a `/healthcheck` endpoint, but the actual Flask app exposes `/` (health check) and `/force-update` (trigger update). The code in `ddns.py` is the source of truth.
- **Copy-paste error in `ddns.py`**: In the IPv4 error-handling branch, the log message incorrectly says "Cannot get IPv6 address from API." instead of IPv4.
- **Missing stdout read in `api.py`**: `ip_sb_v6` in `m3dns/utils/api.py` tries to normalise `myip` via `netaddr` before reading `subproc.stdout` into the variable, so it will always raise or return an empty string. All other v6 functions read `subproc.stdout` first, then normalise.
