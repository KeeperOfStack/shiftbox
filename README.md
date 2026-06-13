# Shiftbox

Shared single directory with a tiny web server that allows upload, download, folder creation, and browser-based text file edits.

## Quick start with the public container

After the first GitHub Actions publish completes and the GHCR package is made public, users can run Shiftbox without cloning the repo:

```bash
curl -fsSL https://raw.githubusercontent.com/KeeperOfStack/shiftbox/main/docker-compose.ghcr.yml -o shiftbox.yml
docker compose -f shiftbox.yml up -d
```

Then open: <http://localhost:8099>

Optional environment variables:

```bash
# Store shared files in /srv/shiftbox and expose the app on port 8080
HOST_DATA_DIR=/srv/shiftbox SHIFTBOX_PORT=8080 docker compose -f shiftbox.yml up -d
```

## Run from a clone

For development or local builds:

```bash
git clone https://github.com/KeeperOfStack/shiftbox.git
cd shiftbox
docker compose up -d --build
```

Then open: <http://localhost:8099>

The default local compose file bind-mounts `./shiftbox-data` into the container as `/data`.

## Plain Docker

```bash
docker run -d \
  --name shiftbox \
  --restart unless-stopped \
  -p 8099:8099 \
  -v "$PWD/shiftbox-data:/data" \
  ghcr.io/keeperofstack/shiftbox:latest
```

## Publishing the container

This repo includes `.github/workflows/publish-container.yml`. On every push to `main` and every `v*` tag, GitHub Actions builds and publishes a multi-arch image to:

```text
ghcr.io/keeperofstack/shiftbox:latest
```

The workflow uses GitHub's built-in `GITHUB_TOKEN`; no extra secrets are required.

### Make the GHCR package public

GitHub Container Registry packages are private by default on the first publish. After the first successful workflow run:

1. Open <https://github.com/users/KeeperOfStack/packages/container/shiftbox/settings>
2. Scroll to **Danger Zone**.
3. Click **Change visibility**.
4. Choose **Public** and confirm.

Once public, anonymous users can pull the image and use the quick-start compose command above.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `SHIFTBOX_PORT` | `8099` | Host port used by Docker Compose. |
| `HOST_DATA_DIR` | `./shiftbox-data` | Host directory mounted as the shared Shiftbox folder. |
| `SHIFTBOX_MAX_UPLOAD_BYTES` | `1073741824` | Maximum upload request size inside the app. |

## Health check

```bash
curl http://localhost:8099/healthz
```

Expected response:

```text
ok
```

## ⚖️ Licensing & Commercial Use

This project is **dual-licensed** to ensure the code remains open-source while protecting the project's development.

### 1. Open Source Use (AGPLv3)
By default, this repository is licensed under the **GNU Affero General Public License v3.0**. You are free to fork, modify, and use this software, provided that any derivative works or cloud services utilizing this code are also open-sourced under the same AGPLv3 terms.

### 2. Commercial Licensing
If you or your company wish to use this software in a proprietary, closed-source environment (or within a system where you cannot comply with the AGPLv3 open-source requirements), you must obtain a commercial exception license.

To inquire about purchasing a commercial license, please **[open a new GitHub Issue here](../../issues/new?title=Commercial+License+Inquiry)** using the title "Commercial License Inquiry."
