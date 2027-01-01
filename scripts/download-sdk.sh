#!/usr/bin/env bash
# Download an immutable OpenWrt SDK archive, or validate a restored cache.
set -euo pipefail

if [[ $# -lt 3 || ! "$1" =~ ^[0-9a-f]{64}$ ]]; then
    echo "Usage: $0 SHA256 DEST HTTPS_URL [HTTPS_URL ...]" >&2
    exit 2
fi

sha=$1
dest=$2
shift 2
for url in "$@"; do
    if [[ "$url" != https://* ]]; then
        echo "SDK source must use HTTPS: $url" >&2
        exit 2
    fi
done

verify() {
    printf '%s  %s\n' "$sha" "$1" | sha256sum --check --status -
}

mkdir -p -- "$(dirname -- "$dest")"
if [[ -f "$dest" ]]; then
    if verify "$dest"; then
        echo "Using verified SDK archive: $dest"
        exit 0
    fi
    echo "Discarding SDK archive with incorrect SHA256: $dest" >&2
    rm -f -- "$dest"
fi

# Never cache a partial or unverified archive. Each attempt starts fresh,
# and the verified archive is moved into place atomically.
tmp=$(mktemp "${dest}.part.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
# Alternate sources after each error, with at most two attempts per source.
for round in 1 2; do
    for url in "$@"; do
        echo "Downloading SDK (round $round): $url"
        if curl -fsSL --http1.1 --proto '=https' --proto-redir '=https' \
                --connect-timeout 30 --max-time 600 --speed-limit 65536 --speed-time 60 --output "$tmp" "$url"; then
            if verify "$tmp"; then
                mv -f -- "$tmp" "$dest"
                echo "Verified SDK archive: $dest"
                exit 0
            fi
            echo "SDK SHA256 mismatch from $url" >&2
        else
            echo "SDK transfer failed from $url" >&2
        fi
        # curl can leave truncated files on unsuccessful transfers.
        : > "$tmp"
    done
done
echo "No SDK source provided the pinned SHA256: $sha" >&2
exit 1
