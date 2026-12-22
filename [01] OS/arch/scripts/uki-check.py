"""Read-only checks for this guide's x86-64 systemd-boot layout."""
import argparse
import json
import os
from pathlib import Path
import re
import ssl
import subprocess

BOOT = Path("/boot")
UKI = BOOT / "EFI/Linux/arch-linux-cachyos.efi"
EAC = BOOT / "vmlinuz-linux-cachyos-eac"
LOADER = Path("/usr/lib/systemd/boot/efi/systemd-bootx64.efi")
COPIES = [BOOT / "EFI/systemd/systemd-bootx64.efi", BOOT / "EFI/BOOT/BOOTX64.EFI"]
OWNER = Path("/var/lib/sbctl/keys/db/db.pem")
VENDOR = Path("/usr/share/cachyos-eac/cachyos-eac-ca.crt")
DB = Path("/sys/firmware/efi/efivars/db-d719b2cb-3d3a-4596-a3bc-dad00e67656f")


def run(name, *args):
    result = subprocess.run(["/usr/bin/" + name, *args], text=True, capture_output=True,
                            env={"PATH": "/usr/bin", "LC_ALL": "C"})
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip() or name + " failed"
        raise ValueError(message.splitlines()[-1])
    return result.stdout


def signature(image, cert):
    if not image.stat().st_size:
        return False
    run("sbverify", "--cert", cert, image)
    if cert == VENDOR:
        listing = run("sbverify", "--list", image)
        return len(re.findall(r"^signature\s+\d+", listing, re.M)) == 1
    return True


def protected(records):
    # Inspect both input and output paths of saved signing jobs.
    names = [str(p).lower() for p in [LOADER, *COPIES]]
    return [row for row in records if any(name in json.dumps(row).lower()
            for name in [*names, "cachyos-eac"])]


def entries_ok(rows, eac):
    if eac:
        return any(row.get("id") == "cachyos-eac.conf" and row.get("type") == "type1"
                   and row.get("linux") == "/" + EAC.name
                   and "/initramfs-linux-cachyos-eac.img" in (row.get("initrd") or [])
                   for row in rows)
    return any(row.get("id") == UKI.name and row.get("type") == "type2"
               and row.get("path") == str(UKI) for row in rows)


def stock_preset():
    text = Path("/etc/mkinitcpio.d/linux-cachyos.preset").read_text()
    values = re.findall(r"^default_uki=(.+)$", text, re.M)
    return (len(values) == 1 and values[0].strip().strip("\"'") == str(UKI)
            and not re.search(r"^default_image=", text, re.M))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eac", action="store_true", help="require the mixed EAC layout")
    parser.add_argument("--daily", action="store_true", help="also require the daily UKI title and default after migration")
    parser.add_argument("--title", default="CachyOS", help="expected daily menu title with --daily")
    args = parser.parse_args()
    mixed = args.eac or Path("/etc/mkinitcpio.d/linux-cachyos-eac.preset").exists()
    print("Checking", "CachyOS UKI + EAC" if mixed else "personal UKI")
    issues = []

    def check(label, test):
        try:
            ok = test()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append(label)
            print("UNKNOWN", label, "-", exc)
            return
        print("OK" if ok else "FAIL", label)
        if not ok:
            issues.append(label)

    def secure():
        state = json.loads(run("sbctl", "status", "--json"))
        return state["secure_boot"] is True and state["setup_mode"] is False

    def tracking():
        records = json.loads(run("sbctl", "list-files", "--json"))
        if not isinstance(records, list):
            raise ValueError("Inspect sudo sbctl list-files manually")
        bad = protected(records)
        for row in bad:
            print("Review saved job:", json.dumps(row))
        return not bad

    check("Secure Boot in User Mode", secure)
    check("ESP mounted at /boot", lambda: run("findmnt", "-no", "FSTYPE", "-M", BOOT).strip() == "vfat")
    check("stock preset targets UKI", stock_preset)
    check("owner certificate in firmware db", lambda: ssl.PEM_cert_to_DER_cert(
        OWNER.read_text()) in DB.read_bytes()[4:])
    check("mkinitcpio signing hook", lambda: os.access("/usr/lib/initcpio/post/sbctl", os.X_OK))
    if mixed:
        check("EAC certificate in firmware db", lambda: ssl.PEM_cert_to_DER_cert(
            VENDOR.read_text()) in DB.read_bytes()[4:])
        check("EAC signing hook override", lambda: os.access("/etc/initcpio/post/sbctl", os.X_OK))
        check("no protected sbctl registrations", tracking)
    try:
        rows = json.loads(run("bootctl", "--json=short", "list"))
        check("stock UKI discovered", lambda: entries_ok(rows, False))
        if args.daily:
            daily = next((row for row in rows if row.get("id") == UKI.name), {})
            check(f"daily title {args.title!r} (found {daily.get('title')!r})",
                  lambda: daily.get("title") == args.title)
            check("daily UKI is the default", lambda: daily.get("isDefault") is True)
        if mixed:
            check("EAC kernel and initrd entry", lambda: entries_ok(rows, True))
    except (OSError, ValueError) as exc:
        issues.append("menu")
        print("UNKNOWN menu -", exc)
    images = [UKI, Path(str(LOADER) + ".signed"), *COPIES]
    if mixed:
        images.append(EAC)
        check("EAC initramfs present", lambda: (BOOT / "initramfs-linux-cachyos-eac.img").stat().st_size > 0)
    for image in images:
        cert = OWNER if image == UKI or not mixed else VENDOR
        label = "single CachyOS signature" if cert == VENDOR else "owner signature"
        check(f"{label} {image}", lambda: signature(image, cert))
    if issues:
        print("Checks incomplete or failed. Review before rebooting.")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
