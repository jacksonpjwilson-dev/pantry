#!/usr/bin/env python3
"""Validate, sign and update Stocked in place on the owner's physical iPhone."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def run(args, **kwargs):
    print("+", " ".join(map(str, args)), flush=True)
    return subprocess.run(list(map(str, args)), cwd=ROOT, check=True, **kwargs)


def device_command(arguments, output):
    run(["xcrun", "devicectl", *arguments, "--json-output", output, "--timeout", "90"])
    return json.loads(output.read_text())["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", default=os.environ.get("PANTRY_DEVELOPMENT_TEAM"))
    parser.add_argument("--device", help="Override the selected physical iPhone UDID")
    parser.add_argument("--since", help="Skip deployment if this git revision has only documentation changes")
    parser.add_argument("--derived-data", type=Path, default=ROOT / "native/DerivedData")
    args = parser.parse_args()
    lock = open(Path(tempfile.gettempdir()) / "stocked-iphone-deploy.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if args.since:
        changed = subprocess.check_output(["git", "diff", "--name-only", args.since], cwd=ROOT, text=True).splitlines()
        changed += subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT, text=True).splitlines()
        if not any(p.startswith("native/") and not p.endswith(".md") for p in changed):
            print("Skipped deployment: documentation-only changes.")
            return
    records = Path(tempfile.mkdtemp(prefix="stocked-deploy-"))
    print("Deployment records:", records)
    devices = device_command(["list", "devices"], records / "devices.json")["devices"]
    candidates = []
    for device in devices:
        properties = device.get("properties", {})
        hardware = properties.get("hardware", device.get("hardwareProperties", {}))
        connection = properties.get("connection", device.get("connectionProperties", {}))
        if hardware.get("reality") != "physical" or hardware.get("deviceType") != "iPhone":
            continue
        if args.device and args.device not in (hardware.get("udid"), device.get("identifier")):
            continue
        if not args.device and hardware.get("marketingName") != "iPhone 16 Plus":
            continue
        connected = connection.get("state", connection.get("tunnelState")) == "connected"
        paired_wireless = connection.get("transportType") == "localNetwork" and connection.get("pairingState") == "paired"
        if not (connected or paired_wireless):
            continue
        candidates.append((connection.get("transportType") == "wired", device, hardware))
    if not candidates:
        print("PENDING: iPhone unavailable. Connect over the paired local network or USB, unlock, then retry.")
        return
    _, device, hardware = sorted(candidates, key=lambda item: item[0])[0]
    udid = hardware["udid"]
    team = args.team
    if not team:
        certs = subprocess.check_output(["security", "find-certificate", "-a", "-c", "Apple Development", "-p"], text=True)
        teams = set()
        for certificate in re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", certs, re.S):
            subject = subprocess.check_output(["openssl", "x509", "-noout", "-subject"], input=certificate, text=True)
            match = re.search(r"OU\s*=\s*([A-Z0-9]{10})", subject)
            if match:
                teams.add(match.group(1))
        if len(teams) != 1:
            parser.error("Supply --team for the existing Apple Developer team.")
        team = teams.pop()
    run(["python3", "native/scripts/test_configuration.py"])
    run(["swift", "test", "--package-path", "native"])
    run(["xcodebuild", "-project", "native/Pantry.xcodeproj", "-scheme", "Pantry",
         "-configuration", "Debug", "-destination", "id=" + udid,
         "-derivedDataPath", args.derived_data, "DEVELOPMENT_TEAM=" + team,
         "CODE_SIGN_STYLE=Automatic", "-allowProvisioningUpdates",
         "-allowProvisioningDeviceRegistration", "build"])
    app = args.derived_data / "Build/Products/Debug-iphoneos/Pantry.app"
    info = plistlib.loads((app / "Info.plist").read_bytes())
    if info.get("CFBundleDisplayName") != "Stocked" or not info.get("CFBundleIcons"):
        raise RuntimeError("Compiled Stocked name/icon validation failed")
    video = app / "Stocked-opening.mp4"
    original = ROOT / "native/Pantry/Resources/Stocked-opening.mp4"
    if not video.is_file() or hashlib.sha256(video.read_bytes()).digest() != hashlib.sha256(original.read_bytes()).digest():
        raise RuntimeError("Compiled opening video differs from the approved source")
    if not (app / "Assets.car").is_file() or not (app / "LaunchScreen.storyboardc").exists():
        raise RuntimeError("Compiled launch artwork or native launch screen missing")
    run(["codesign", "--verify", "--deep", "--strict", app])
    device_command(["device", "install", "app", "--device", udid, str(app)], records / "install.json")
    # In-place installation retains the existing data container. Never uninstall.
    result = device_command(["device", "process", "launch", "--device", udid,
                             "--terminate-existing", info["CFBundleIdentifier"]], records / "launch.json")
    pid = result.get("process", {}).get("processIdentifier", result.get("processIdentifier"))
    if not pid:
        raise RuntimeError("Launch result did not contain a process identifier")
    time.sleep(5)
    processes = device_command(["device", "info", "processes", "--device", udid, "--search", "Pantry"], records / "processes.json")
    if not any(p.get("processIdentifier") == pid for p in processes.get("runningProcesses", [])):
        raise RuntimeError("Launched process did not remain running")
    print("Installed and launched Stocked. Physical feature acceptance remains manual.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit("Deployment incomplete. Command failed with status " + str(error.returncode))
