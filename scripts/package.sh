#!/bin/sh
set -eu
if [ "$#" -ne 4 ]; then
	echo "usage: $0 SDK_DIRECTORY OFFICIAL_BINARY VERSION OUTPUT_DIRECTORY" >&2
	exit 2
fi
sdk=$(cd "$1" && pwd)
binary=$(realpath "$2")
version=$3
mkdir -p "$4"
output=$(cd "$4" && pwd)
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
revision=$(cat "$root/PACKAGE_RELEASE")
printf '%s\n' "$version" | grep -Eq '^[0-9]+(\.[0-9]+)+$' || { echo 'Invalid version' >&2; exit 2; }
printf '%s\n' "$revision" | grep -Eq '^[1-9][0-9]*$' || { echo 'Invalid package revision' >&2; exit 2; }
file "$binary" | grep -q 'ARM aarch64' || { echo 'Not an ARM64 ELF binary' >&2; exit 1; }
mkdir -p "$sdk/package/magpie" "$sdk/package/luci-app-magpie"
cp -R "$root/packages/magpie/." "$sdk/package/magpie/"
cp -R "$root/packages/luci-app-magpie/." "$sdk/package/luci-app-magpie/"
cd "$sdk"
make defconfig
make package/magpie/clean package/luci-app-magpie/clean MAGPIE_VERSION="$version" MAGPIE_PKG_RELEASE="$revision"
make package/magpie/compile package/luci-app-magpie/compile MAGPIE_VERSION="$version" MAGPIE_PKG_RELEASE="$revision" MAGPIE_BINARY="$binary" V=s
find bin/packages -type f \( -name "magpie-$version-r$revision.apk" -o -name "luci-app-magpie-$version-r$revision.apk" -o -name "magpie_${version}-r${revision}_*.ipk" -o -name "luci-app-magpie_${version}-r${revision}_*.ipk" \) -exec cp {} "$output/" \;
test -n "$(find "$output" -maxdepth 1 -name "magpie*$version*" -print -quit)"
test -n "$(find "$output" -maxdepth 1 -name "luci-app-magpie*$version*" -print -quit)"

# Ensure the SDK did not alter the official binary while packaging it.
verify=$(mktemp -d)
trap 'rm -rf "$verify"' EXIT HUP INT TERM
ipk=$(find "$output" -maxdepth 1 -name "magpie_${version}-r${revision}_*.ipk" -print -quit)
apk=$(find "$output" -maxdepth 1 -name "magpie-${version}-r${revision}.apk" -print -quit)
if [ -n "$ipk" ]; then
	tar -xzf "$ipk" -C "$verify"
	tar -xzf "$verify/data.tar.gz" -C "$verify"
elif [ -n "$apk" ]; then
	"$sdk/staging_dir/host/bin/apk" extract --allow-untrusted --no-chown --destination "$verify" "$apk"
else
	echo 'Missing Magpie package' >&2
	exit 1
fi
cmp "$binary" "$verify/usr/bin/magpie"
