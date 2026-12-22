# 04 — Storage and snapshots

[← 03 Tuning](./03-tuning.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 05 Applications](./05-apps.md)

[Filesystems](#filesystems) · [SSD swap](#optional-ssd-swap) · [HDD gaming](#hdd-gaming) · [Timeshift](#timeshift)

Keep the working installation defaults unless you need changes. Skip straight to [Timeshift](#timeshift) if your mounts are ready and you need no extra swap or HDD tuning.

## Filesystems

```bash
lsblk -f -o NAME,FSTYPE,SIZE,ROTA,UUID,MOUNTPOINTS    # ROTA=1 HDD, 0 SSD
sudo cp /etc/fstab /etc/fstab.bak
sudoedit /etc/fstab
```

Rules: `UUID=` only · `dump` 0 · `pass` 1 for ext4 `/`, 2 for other ext4/vfat, **0 for every btrfs line** · `noatime` everywhere · `errors=remount-ro` on every ext4 line (Arch's mkfs default is `continue`). Never write: `nobh`, `delalloc`, `auto_da_alloc`, `dioread_nolock`, `journal_checksum`, `data=ordered`, `barrier=1`, `discard`, btrfs `ssd`/`space_cache=v2`/`discard=async`, `comment=x-gvfs-show`, `user` (implies `noexec`).

### OS drive — ext4 (HDD or SSD, same lines)

```
# SAFE
UUID=<esp>    /boot  vfat  defaults,noatime,fmask=0077,dmask=0077   0 2
UUID=<root>   /      ext4  defaults,noatime,errors=remount-ro       0 1
UUID=<home>   /home  ext4  defaults,noatime,errors=remount-ro       0 2
# FAST
UUID=<root>   /      ext4  defaults,noatime,lazytime,commit=60,errors=remount-ro                  0 1
UUID=<home>   /home  ext4  defaults,noatime,lazytime,commit=60,data=writeback,errors=remount-ro   0 2
# FAST+ (UPS only): append ,barrier=0
```

`data=writeback` on `/` cannot come from fstab — bake it in once: `sudo tune2fs -o journal_data_writeback /dev/<root-partition>` (or `rootflags=data=writeback` on the cmdline, guide 02). `tune2fs` works on the mounted root and takes effect at the next boot — no live USB or chroot needed; `/home` and data disks take `data=writeback` directly in fstab.

### OS drive — btrfs (`@` / `@home`, Timeshift-compatible)

```
# SAFE (HDD: keep zstd:3 in FAST too)
UUID=<btrfs>  /      btrfs  defaults,noatime,compress=zstd:3,subvol=@       0 0
UUID=<btrfs>  /home  btrfs  defaults,noatime,compress=zstd:3,subvol=@home   0 0
# FAST (SSD)
UUID=<btrfs>  /      btrfs  defaults,noatime,lazytime,compress=zstd:1,commit=120,subvol=@       0 0
UUID=<btrfs>  /home  btrfs  defaults,noatime,lazytime,compress=zstd:1,commit=120,subvol=@home   0 0
```

`subvol=@` never `subvolid=` · `@` and `@home` option strings identical · no `nodatacow`/`autodefrag` · cmdline needs `rootflags=subvol=@` (guide 02). archinstall's extra subvolumes (`@log`, `@pkg`, …) keep their generated lines.

### Games on the same btrfs drive: a `@games` subvolume

A Steam library inside `@` or `@home` ends up in every Timeshift snapshot. A sibling subvolume does not: snapshots never descend into other subvolumes. Create it once from the top level, mount it with the same options as `@`, and give it to your user, or Steam's drive picker will not list it:

```bash
sudo mount -o subvolid=5 /dev/<btrfs-partition> /mnt
sudo btrfs subvolume create /mnt/@games
sudo umount /mnt
sudo mkdir -p /mnt/games
```

```
UUID=<btrfs>  /mnt/games  btrfs  defaults,noatime,compress=zstd:3,subvol=@games   0 0
```

```bash
sudo mount /mnt/games
sudo chown "$USER:$USER" /mnt/games     # the subvolume's top directory is root's until you do this; Steam only lists mounts you can write to
```

Steam → Settings → Storage → Add Drive then shows `games`; it creates `SteamLibrary` inside. The same trick works for anything else you want out of the snapshots (a `@scratch` for caches and build directories, for example).

### Extra drives (one entry per disk)

```bash
sudo mkdir -p /mnt/Games && sudo chown "$USER:$USER" /mnt/Games   # chown again after the first mount
```

```
# ext4 HDD or SSD — SAFE
UUID=<uuid>  /mnt/Games  ext4   defaults,noatime,nofail,x-systemd.device-timeout=15,errors=remount-ro,x-gvfs-show                                   0 2
# ext4 — FAST
UUID=<uuid>  /mnt/Games  ext4   defaults,noatime,lazytime,commit=60,data=writeback,nofail,x-systemd.device-timeout=15,errors=remount-ro,x-gvfs-show  0 2
# btrfs — SAFE / FAST
UUID=<uuid>  /mnt/Data   btrfs  defaults,noatime,compress=zstd:3,nofail,x-systemd.device-timeout=15,x-gvfs-show                       0 0
UUID=<uuid>  /mnt/Data   btrfs  defaults,noatime,lazytime,compress=zstd:1,commit=120,nofail,x-systemd.device-timeout=15,x-gvfs-show   0 0
# NTFS (kernel ntfs3, no ntfs-3g)
UUID=<uuid>  /mnt/Win    ntfs3  defaults,noatime,uid=1000,gid=1000,umask=022,nofail,x-systemd.device-timeout=15   0 0
```

### Apply

```bash
sudo findmnt --verify --verbose      # must say no errors
sudo systemctl daemon-reload && sudo mount -a
sudo systemctl enable fstrim.timer   # TRIM weekly (we never use discard)
```

Zram needs no fstab line. Keep any existing mount for the separate `@swap` subvolume if using SSD swap.

## Optional SSD swap

For memory-heavy systems with zram already active. Use a separate, persistent Btrfs `@swap` subvolume mounted at `/swap` on a single SSD. Skip this for a swap partition. Keep `@swap` outside snapshots. Close memory-heavy applications first.

```bash
swapon --show
findmnt -M /swap
findmnt --fstab -M /swap
lsblk -o NAME,TYPE,SIZE,ROTA,MOUNTPOINTS
sudo btrfs filesystem usage /swap
btrfs version
```

Check both mount entries, writable `@swap`, ROTA=0, Data,single, comfortably over 16 GiB free and btrfs-progs ≥6.1. Confirm zram priority 100. Stop if the file already exists. Review [Btrfs restrictions](https://btrfs.readthedocs.io/en/latest/Swapfile.html) before balance or scrub.

```bash
mountpoint -q /swap && \
sudo btrfs filesystem mkswapfile --size 16G /swap/swapfile && \
sudo chmod 600 /swap/swapfile && \
sudo btrfs inspect-internal map-swapfile /swap/swapfile && \
sudo swapon --priority 10 /swap/swapfile
```

If activation fails, stop and inspect `sudo journalctl -k -b`. Otherwise keep the existing mount entry and add the following swapfile entry once.

```bash
sudo cp --backup=numbered /etc/fstab /etc/fstab.before-ssd-swap
sudoedit /etc/fstab
```

```fstab
/swap/swapfile  none  swap  defaults,pri=10,nofail  0 0
```

```bash
sudo systemctl daemon-reload
sudo findmnt --verify --verbose
```

Fix any reported errors first. A warning that `/swap/swapfile` is a regular file is expected for this file-backed swap, provided its type is `swap` and activation succeeds. Then check activation:

```bash
sudo swapon --all
swapon --show --output NAME,TYPE,SIZE,USED,PRIO
```

Verify both priorities after reboot. Leave zram enabled.

## HDD gaming

Use the setup section only for mechanical drives. On an SSD-only system, skip to [Timeshift](#timeshift).

### Setup: per-drive I/O rules

`cachyos-settings` already gives every rotational disk `bfq`. This overrides it per disk. Names from `lsblk -d -o NAME,ROTA,MODEL` (they can shift if you add disks — re-check after hardware changes).

`/etc/udev/rules.d/99-hdd-tweaks.rules` — scheduler line first, its `iosched/*` attrs only exist after the switch:

```
# OS + /home HDD: bfq keeps background writes from starving reads; 2 MB read-ahead
ACTION=="add|change", KERNEL=="sda", ATTR{queue/scheduler}="bfq"
ACTION=="add|change", KERNEL=="sda", ATTR{queue/read_ahead_kb}="2048"

# Pure games HDD — SAFE: bfq without fairness idling, 4 MB read-ahead
ACTION=="add|change", KERNEL=="sdb", ATTR{queue/scheduler}="bfq"
ACTION=="add|change", KERNEL=="sdb", ATTR{queue/iosched/low_latency}="0"
ACTION=="add|change", KERNEL=="sdb", ATTR{queue/iosched/slice_idle}="0"
ACTION=="add|change", KERNEL=="sdb", ATTR{queue/read_ahead_kb}="4096"

# Pure games HDD — FAST: mq-deadline (reads first, no idling at all), 6 MB read-ahead for big .pak streaming
# ACTION=="add|change", KERNEL=="sdb", ATTR{queue/scheduler}="mq-deadline"
# ACTION=="add|change", KERNEL=="sdb", ATTR{queue/read_ahead_kb}="6144"
```

```bash
sudo udevadm control --reload-rules && sudo udevadm trigger --action=change /dev/sda /dev/sdb
cat /sys/block/sd[ab]/queue/scheduler /sys/block/sd[ab]/queue/read_ahead_kb
```

Left out on purpose (already the defaults): `nr_requests=128`, mq-deadline `front_merges=1`, `read_expire=500`.

### Maintenance: after installing games

This section is for later use, after applications and games are installed in guide 05. For the initial setup, continue to [Timeshift](#timeshift).

Defragment the games disk after big Steam installs (parallel chunk downloads scatter `.pak` files; ext4 only, never on SSD):

```bash
sudo e4defrag -c /mnt/Games      # fragmentation score; worth running the next line above ~30
sudo e4defrag /mnt/Games         # game closed; takes a while on a full disk
```

Stutter during huge asset loads on the CachyOS kernel (THP `always` + shrinker) → try `madvise`:

```bash
echo 'w /sys/kernel/mm/transparent_hugepage/enabled - - - - madvise' | sudo tee /etc/tmpfiles.d/thp-madvise.conf
sudo systemd-tmpfiles --create
```

fstab and sysctl for HDDs are in [filesystems](#filesystems) (FAST lines) and [sysctl](./03-tuning.md#sysctl) (`99-vm-hdd.conf`). `commit=300`, `vm.swappiness=30` and shader caches on `/tmp`: skip these —

## Timeshift

Take this baseline before installing the applications in guide 05.

### Reboot and verify the configured OS

Save your work and reboot so the checks below confirm persistent settings:

```bash
sudo reboot
```

After logging in, run:

```bash
uname -r
sudo findmnt --verify
sudo bootctl list
systemctl --failed
journalctl -p 3 -b
swapon --show
```

Confirm the intended kernel is running and investigate failed services or boot errors before taking the snapshot. Zram should be active. If you enabled SSD swap, `/swap/swapfile` must also appear at priority 10, below zram's 100. A `findmnt` warning identifying the swapfile as a regular file is expected; activation in `swapon` is the check that it works.

### Create the baseline

Review orphan packages before removing anything:

```bash
pacman -Qtdq
# Optional, only for packages you reviewed: sudo pacman -Rns <package-names>
sudo paccache -rk2

sudo pacman -S --needed timeshift          # pulls gtk3/vte3/xapp/cronie (no CLI-only package). Not grub-btrfs, not xorg-xhost.
```

btrfs root:

If using [SSD swap alongside zram](#optional-ssd-swap), keep it in the separate `@swap` subvolume mounted at `/swap`, outside the snapshot set. Do not place an active swapfile directly in `@`; that prevents taking its snapshot.

```bash
sudo btrfs subvolume list /                # @ and @home at top level
findmnt -no SOURCE,OPTIONS / /home         # subvol=/@ … no subvolid=
sudo timeshift --create --btrfs --comments "fresh install baseline" --tags O
```

ext4 root (rsync; destination = a separate Linux-fs partition, always passed explicitly):

```bash
sudo timeshift --list-devices
sudo timeshift --create --rsync --snapshot-device /dev/sdXN --comments "fresh install baseline" --tags O
```

`--tags O` (on-demand, never auto-pruned) — not `D`. Verify the snapshot exists, and optionally enable snapshots before package upgrades:

```bash
sudo timeshift --list
paru -S timeshift-autosnap                 # optional: snapshot before every pacman upgrade
```

Continue to [05 Applications](./05-apps.md#zed-and-applications). The recovery commands below are for a future rollback, not part of installation.

### Recovery: only when restoring a snapshot

From a running system:

```bash
sudo timeshift --restore --skip-grub       # always --skip-grub on systemd-boot
sudo reboot
```

Restore when it no longer boots (the Arch live ISO does not include Timeshift), btrfs by hand:

```bash
mount -o subvolid=5 /dev/<root> /mnt; mv /mnt/@ /mnt/@_broken
btrfs subvolume snapshot /mnt/timeshift-btrfs/snapshots/<date>/@ /mnt/@; umount /mnt; reboot
# kernel on ESP newer than modules in @ → mount subvol=@ + /boot, arch-chroot, pacman -S linux-cachyos
```

rsync from a live ISO: `pacman -Sy timeshift` then `timeshift --restore --snapshot-device /dev/sdXN --target /dev/<root> --skip-grub`. Snapshots ≠ backups: `rsync -aHAX --delete ~/ /run/media/<user>/EXT/home/`.

---

[← 03 Tuning](./03-tuning.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 05 Applications](./05-apps.md)
