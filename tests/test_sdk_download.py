"""Test the SDK transport helper without networking or package publication."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/download-sdk.sh"
PRIMARY = "https://primary.invalid/sdk.tar.zst"
MIRROR = "https://mirror.invalid/sdk.tar.zst"
PAYLOAD = b"verified immutable SDK archive"
SHA = hashlib.sha256(PAYLOAD).hexdigest()

# The real script still runs Bash and sha256sum. Only curl is replaced.
MOCK_CURL = r'''#!/usr/bin/env python3
import os, pathlib, sys
args = sys.argv[1:]
assert args[args.index("--proto") + 1] == "=https"
assert args[args.index("--proto-redir") + 1] == "=https"
assert args[args.index("--max-time") + 1] == "600"
out = pathlib.Path(args[args.index("--output") + 1])
url = args[-1]
log = pathlib.Path(os.environ["CURL_CALLS"])
with log.open("a") as f:
    f.write(url + "\n")
mode = os.environ["SDK_PRIMARY" if "primary" in url else "SDK_MIRROR"]
assert out.read_bytes() == b"", "partial data leaked between attempts"
if mode == "ok":
    out.write_bytes(b"verified immutable SDK archive")
    sys.exit(0)
if mode == "bad":
    out.write_bytes(b"wrong archive")
    sys.exit(0)
out.write_bytes(b"truncated transfer")
sys.exit(28 if mode == "timeout" else 18)
'''

class TestSDKDownload(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dest = self.root / "cache" / "sdk.tar.zst"
        self.dest.parent.mkdir()
        self.log = self.root / "calls"
        mock = self.root / "curl"
        mock.write_text(MOCK_CURL)
        mock.chmod(0o755)

    def run_download(self, primary="ok", mirror="ok", sha=SHA, urls=(PRIMARY, MIRROR)):
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                   CURL_CALLS=str(self.log), SDK_PRIMARY=primary, SDK_MIRROR=mirror)
        return subprocess.run(["bash", str(SCRIPT), sha, str(self.dest), *urls],
                              env=env, capture_output=True, text=True, timeout=10)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def assert_verified(self):
        self.assertEqual(self.dest.read_bytes(), PAYLOAD)
        self.assertEqual(list(self.dest.parent.glob("*.part.*")), [])

    def test_cold_primary(self):
        result = self.run_download()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [PRIMARY])
        self.assert_verified()

    def test_verified_cache_avoids_network(self):
        self.dest.write_bytes(PAYLOAD)
        result = self.run_download("timeout", "timeout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])
        self.assert_verified()

    def test_corrupt_cache_is_replaced(self):
        self.dest.write_bytes(b"corrupt")
        result = self.run_download()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [PRIMARY])
        self.assertIn("Discarding", result.stderr)
        self.assert_verified()

    def test_timeout_falls_back_immediately(self):
        result = self.run_download("timeout")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [PRIMARY, MIRROR])
        self.assert_verified()

    def test_truncation_falls_back(self):
        result = self.run_download("truncated")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [PRIMARY, MIRROR])
        self.assert_verified()

    def test_checksum_mismatch_falls_back(self):
        result = self.run_download("bad")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SHA256 mismatch", result.stderr)
        self.assertEqual(self.calls(), [PRIMARY, MIRROR])
        self.assert_verified()

    def test_all_bad_sources_fail_closed(self):
        self.dest.write_bytes(b"corrupt cache")
        result = self.run_download("timeout", "bad")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [PRIMARY, MIRROR, PRIMARY, MIRROR])
        self.assertFalse(self.dest.exists())
        self.assertEqual(list(self.dest.parent.glob("*.part.*")), [])

    def test_invalid_sha_fails_without_network(self):
        result = self.run_download(sha="not-a-sha256")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls(), [])

    def test_plain_http_rejected(self):
        result = self.run_download(urls=("http://primary.invalid/sdk.tar.zst",))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls(), [])

if __name__ == "__main__":
    unittest.main()
