"""Exercise the macOS launchers in a temporary layout, never a real Chrome profile."""

import json
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS codesign and plutil")
SCRIPTS = Path(__file__).resolve().parents[1] / "browser/mac"
NAME = "io.github.0x0dc.maskgrove.chrome"
HOST = Path("MaskGrove.app/Contents/Frameworks/maskgrove-chrome")
DEFAULT = Path("Library/Application Support/Google/Chrome")


def register(folder, command, *args, ok=True, lang="en"):
    result = subprocess.run(
        [folder / f"{command}.command", *args],
        check=False,
        cwd=folder.parent,
        env={"HOME": str(folder.parent / "home"), "LANG": lang},
        capture_output=True,
        text=True,
    )
    assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
    return result.stdout


@pytest.fixture
def package(tmp_path):
    folder = shutil.copytree(SCRIPTS, tmp_path / 'Prova "caffè" \\ test')
    app = folder / "MaskGrove.app"
    contents = app / "Contents"
    for executable in [contents / "MacOS/MaskGrove", folder / HOST]:
        executable.parent.mkdir(parents=True)
        shutil.copyfile("/usr/bin/true", executable)
        executable.chmod(0o755)
    (contents / "Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundleIdentifier": NAME,
                "CFBundleExecutable": "MaskGrove",
                "CFBundlePackageType": "APPL",
            }
        )
    )
    subprocess.run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", app], check=True)
    return folder


def test_registration_for_testing_profile(tmp_path, package):
    profile = tmp_path / "Chrome for Testing"
    args = ("--user-data-dir", profile)
    hosts = profile / "NativeMessagingHosts"
    manifest = hosts / f"{NAME}.json"
    assert "connected" in register(package, "Install", *args)
    assert json.loads(manifest.read_text()) == {
        "name": NAME,
        "type": "stdio",
        "description": "MaskGrove for Chrome",
        "allowed_origins": ["chrome-extension://dgnmjoeplpggokenmkieohkcdmkkdbpb/"],
        "path": str(package.resolve() / HOST),
    }
    assert manifest.stat().st_mode & 0o777 == 0o600
    initial = manifest.stat().st_ino
    assert "collegato" in register(package, "Install", *args, lang="it_IT.UTF-8")
    assert manifest.stat().st_ino == initial
    (package / HOST).unlink()
    register(package, "Uninstall", *args)
    register(package, "Uninstall", *args)
    assert list(hosts.iterdir()) == []
    assert not (tmp_path / "home" / DEFAULT).exists()


def test_preserves_other_files_in_default_location(tmp_path, package):
    hosts = tmp_path / "home" / DEFAULT / "NativeMessagingHosts"
    register(package, "Uninstall")
    assert not hosts.exists()
    hosts.mkdir(parents=True)
    other = hosts / "other.json"
    other.write_text("{}")
    register(package, "Install")
    manifest = hosts / f"{NAME}.json"
    changed = json.loads(manifest.read_text())
    changed["allowed_origins"].append("chrome-extension://other/")
    manifest.write_text(json.dumps(changed))
    for command in ["Install", "Uninstall"]:
        register(package, command, ok=False)
    assert json.loads(manifest.read_text()) == changed
    assert other.read_text() == "{}"
    assert set(hosts.iterdir()) == {other, manifest}


@pytest.mark.parametrize("link", ["hosts", "manifest", "broken"])
def test_refuses_symlinks(tmp_path, package, link):
    profile = tmp_path / "profile"
    hosts = profile / "NativeMessagingHosts"
    manifest = hosts / f"{NAME}.json"
    args = ("--user-data-dir", profile)
    register(package, "Install", *args)
    target = hosts if link == "hosts" else manifest
    saved = target.rename(tmp_path / "saved")
    target.symlink_to(tmp_path / "missing" if link == "broken" else saved)
    for command in ["Install", "Uninstall"]:
        register(package, command, *args, ok=False)
    assert target.is_symlink() and saved.exists()
    assert not (tmp_path / "missing").exists()


def test_checks_application_before_install(tmp_path, package):
    host = package / HOST
    with host.open("ab") as file:
        file.write(b"altered")
    register(package, "Install", ok=False)
    host.unlink()
    register(package, "Install", ok=False)
    assert not (tmp_path / "home" / DEFAULT).exists()


def test_refuses_signed_app_with_other_identifier(tmp_path, package):
    app = package / "MaskGrove.app"
    info = app / "Contents/Info.plist"
    fields = plistlib.loads(info.read_bytes())
    fields["CFBundleIdentifier"] = "io.github.0x0dc.maskgrove"
    info.write_bytes(plistlib.dumps(fields))
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", app], check=True)
    register(package, "Install", ok=False)
    assert not (tmp_path / "home" / DEFAULT).exists()


def test_bad_arguments_never_select_default(tmp_path, package):
    for args in [("--user-data-dir", "relative"), ("--user-data-dir",), ("--missing", tmp_path)]:
        register(package, "Install", *args, ok=False)
    assert not (tmp_path / "home" / DEFAULT).exists()


def test_trial_removal_preserves_normal_connection_and_trial_data(tmp_path, package):
    trial = tmp_path / "home/Library/Application Support/MaskGrove/ChromePrototype"
    regular = tmp_path / "home" / DEFAULT
    manifest = Path("NativeMessagingHosts") / f"{NAME}.json"
    register(package, "Install")
    register(package, "Install", "--user-data-dir", trial)
    (trial / "existing").write_text("unchanged")
    assert (trial / manifest).is_file()
    register(package, "Rimuovi-prova")
    assert not (trial / manifest).exists()
    assert (regular / manifest).is_file()
    assert (trial / "existing").read_text() == "unchanged"
