# LuCI app and OpenWrt packages for Magpie

This repository contains the LuCI app, OpenWrt service integration and package
automation. It does not fork or rebuild Magpie: each release packages the
unchanged `magpie-cli-linux-arm64` binary from the corresponding
[`yetone/magpie` release](https://github.com/yetone/magpie/releases). GitHub
Actions checks the upstream asset's SHA-256 and verifies its build attestation
against `yetone/magpie-releases` before packaging it.

The scheduled workflow checks for an upstream release every six hours and
publishes matching OpenWrt packages here as `v<upstream>-r<package revision>`.
Increase `PACKAGE_RELEASE` when packaging changes need a new revision for an
unchanged upstream version. A manual run can also check. The
current release matrix provides OpenWrt 24.10 Cortex-A72 IPKs and OpenWrt
25.12 Cortex-A53 and generic ARM64 APKs; the LuCI package is architecture
independent. These are not signed by an OpenWrt package feed key.

## Install

Download the matching `magpie` and `luci-app-magpie` packages and `SHA256SUMS`
from this repository's release. Verify the two files and install them with
`opkg install` on OpenWrt 24.10, or `apk add --allow-untrusted` on 25.12.
The service starts disabled. Use **Services → Magpie** in LuCI to configure
it and save/apply. The gateway and web page default to loopback. An explicit
web address takes precedence over the all-interfaces setting; an exposed page
accepts anyone with its access key, which HTTP transmits without encryption.
Protect both endpoints with keys and appropriate firewall rules.

State is kept in `/etc/magpie`. An existing web key may be retained in
`/etc/magpie/web.key`, readable only by root, mode 0600. The service runs with
`GOMAXPROCS=1` as a workaround for an observed startup problem on one ARM64
board; it limits execution to one core. Some upstream plugins and provider
CLIs require Node.js, Bun or a glibc environment, which are not bundled.

## Automatic package updates

On OpenWrt 24.10 `aarch64_cortex-a72` with an IPv4 gateway address, the LuCI
automatic-update option enables a six-hour cron check. Cron must be enabled
and running. The updater selects the highest published package version not
newer than the official release, so an upstream release arriving during a
build does not prevent installation of the most recent completed package.
It verifies the packaged executable against that exact official release's
SHA-256 as well as checking package hashes against this repo's checksum file,
keeps the installed release's IPKs and a root-only state backup under
`/etc/magpie-update-backups`, then installs with opkg and checks authenticated
gateway access. If installation or health checking fails it attempts to roll
back the package and state. Backups accumulate and should be managed by the
administrator. This check depends on GitHub HTTPS and the integrity of this
repository; the package checksum file is not an OpenWrt feed signature.

`magpie-package-update --check` checks without installing; `--run` performs
the check and update only when the UCI `auto_update` option is on. The
package updater does not yet support automatic APK updates on OpenWrt 25.12.
Keep Magpie's own `magpie update auto` off and update via this package updater:
the upstream self-updater does not know about these packages. Node.js and the
other optional runtimes have their own update policies.
