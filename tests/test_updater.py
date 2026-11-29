#!/usr/bin/env python3
"""Exercise package update success and rollback without changing the host."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "packages/magpie/files/magpie-package-update"

MOCK = r'''#!/usr/bin/env python3
import gzip, hashlib, io, json, os, pathlib, subprocess, sys, tarfile
name=pathlib.Path(sys.argv[0]).name
a=sys.argv[1:]
root=pathlib.Path(os.environ['FIXTURE_ROOT'])
scenario=os.environ['SCENARIO']
state=root/'version'
running=root/'running'
data=root/'etc/magpie/data'
def zipped_tar(member, content):
    raw=io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w') as t:
        info=tarfile.TarInfo(member); info.size=len(content); info.mtime=0
        t.addfile(info,io.BytesIO(content))
    result=io.BytesIO()
    with gzip.GzipFile(fileobj=result,mode='wb',mtime=0,filename='') as z: z.write(raw.getvalue())
    return result.getvalue()
def package_bytes(filename):
    if filename.startswith('magpie_'):
        return zipped_tar('./data.tar.gz',zipped_tar('./usr/bin/magpie',b'official-binary'))
    return filename.encode()
if name=='uci':
    field=a[-1]
    vals={'magpie.main.auto_update':'0' if scenario=='disabled' else '1','magpie.main.enabled':'1','magpie.main.gateway_addr':'127.0.0.1:3425','magpie.main.web':'0'}
    if field in vals: print(vals[field]); sys.exit(0)
    sys.exit(1)
if name=='opkg':
    if a[0]=='print-architecture': print('arch aarch64_cortex-a72 10')
    elif a[0]=='status': print('Version: '+state.read_text().strip())
    elif a[0]=='compare-versions':
        parts=lambda s: (tuple(int(x) for x in s.split('-')[0].split('.')),int(s.split('-r')[-1]))
        sys.exit(0 if parts(a[1])>parts(a[3]) else 1)
    elif a[0]=='install':
        if '--force-downgrade' in a: state.write_text('1.0.0-r1')
        else:
            state.write_text('9.9.9-r2'); data.write_text('changed by update')
            if scenario=='install-fail': sys.exit(1)
    sys.exit(0)
if name=='magpie':
    if a[0]=='running': sys.exit(0 if running.exists() else 1)
    if a[0]=='stop': running.unlink(missing_ok=True)
    if a[0]=='start': running.touch()
    sys.exit(0)
if name=='jsonfilter':
    expr=a[a.index('-e')+1]
    if expr=='@.tag_name': print('v1.0.0' if scenario in ('current','newer-package') else 'v9.9.10')
    elif expr=='@[@.prerelease=false].tag_name':
        if scenario=='current': print('v1.0.0')
        elif scenario=='newer-package': print('v9.9.9-r2')
        else: print('v2.0.0-r9\nv9.9.9-r2\nv1.0.0')
    elif expr in ('@.draft','@.prerelease'): print('false')
    elif expr.startswith('@.assets'):
        print('sha256:'+('0'*64 if scenario=='bad-official-digest' else hashlib.sha256(b'official-binary').hexdigest()))
    elif expr=='@[0].secret': print('test-key')
    sys.exit(0)
if name=='curl':
    if '--config' in a:
        sys.stdin.read()
        print('503' if scenario=='health-fail' and state.read_text().strip()=='9.9.9-r2' else '200',end='')
        sys.exit(0)
    out=pathlib.Path(a[a.index('-o')+1]); url=a[-1]
    if url.endswith('/latest') or '/releases/tags/' in url or '/releases?per_page=100' in url: out.write_text('{}')
    elif url.endswith('/SHA256SUMS'):
        if scenario=='download-fail': sys.exit(1)
        tag=url.split('/')[-2][1:]
        version,sep,revision=tag.partition('-r'); revision=revision if sep else '1'
        files=['magpie_'+version+'-r'+revision+'_aarch64_cortex-a72.ipk','luci-app-magpie_'+version+'-r'+revision+'_all.ipk']
        out.write_text(''.join(hashlib.sha256(package_bytes(f)).hexdigest()+'  '+f+'\n' for f in files))
    else: out.write_bytes(package_bytes(pathlib.Path(url).name))
    sys.exit(0)
if name=='tar':
    if scenario=='snapshot-fail' and a[0]=='-czf': sys.exit(1)
    sys.exit(subprocess.call(['/bin/tar']+a))
if name in ('sleep','logger'): sys.exit(0)
raise SystemExit('Unexpected mock '+name)
'''


class UpdaterTest(unittest.TestCase):
    def run_case(self, scenario, expected_success, expected_version, expected_data):
        with tempfile.TemporaryDirectory(prefix="magpie-update-test-") as temp:
            root = Path(temp)
            for directory in ("bin", "etc/magpie/config/magpie", "etc/config", "etc/init.d", "var/lock"):
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "version").write_text("1.0.0-r1")
            (root / "running").touch()
            (root / "etc/magpie/data").write_text("original")
            (root / "etc/config/magpie").write_text("saved config")
            mock = root / "bin/mock"
            mock.write_text(MOCK)
            mock.chmod(0o755)
            for name in ("uci", "opkg", "jsonfilter", "curl", "tar", "sleep", "logger"):
                (root / "bin" / name).symlink_to(mock)
            (root / "etc/init.d/magpie").symlink_to(mock)
            script = SOURCE.read_text().replace("/etc/", str(root / "etc") + "/")
            script = script.replace("-C /etc magpie", "-C " + str(root / "etc") + " magpie")
            script = script.replace("/var/lock", str(root / "var/lock"))
            test_script = root / "update.sh"
            test_script.write_text(script)
            env = os.environ | {"PATH": str(root / "bin") + ":" + os.environ["PATH"], "FIXTURE_ROOT": str(root), "SCENARIO": scenario}
            result = subprocess.run(["/bin/sh", str(test_script), "--run"], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode == 0, expected_success, result.stdout + result.stderr)
            self.assertEqual((root / "version").read_text(), expected_version)
            self.assertEqual((root / "etc/magpie/data").read_text(), expected_data)
            self.assertTrue((root / "running").exists())

    def test_disabled_and_current_do_not_install(self):
        for scenario in ("disabled", "current"):
            with self.subTest(scenario=scenario):
                self.run_case(scenario, True, "1.0.0-r1", "original")

    def test_download_and_snapshot_failure_leave_state_intact(self):
        for scenario in ("download-fail", "snapshot-fail", "newer-package", "bad-official-digest"):
            with self.subTest(scenario=scenario):
                self.run_case(scenario, False, "1.0.0-r1", "original")

    def test_failed_install_or_health_check_rolls_back(self):
        for scenario in ("install-fail", "health-fail"):
            with self.subTest(scenario=scenario):
                self.run_case(scenario, False, "1.0.0-r1", "original")

    def test_success_keeps_updated_state(self):
        self.run_case("success", True, "9.9.9-r2", "changed by update")


if __name__ == "__main__":
    unittest.main()
