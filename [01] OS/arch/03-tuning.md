# 03 — Tuning

[← 02 Kernel and Secure Boot](./02-boot.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 04 Storage and snapshots](./04-storage.md)

[CPU profiles](#cpu-profiles) · [Sysctl](#sysctl) · [Optional services](#optional-services) · [Audit](#auditing-an-existing-install)

## CPU profiles

Check the live profile independently of the kernel menu. With [AMD P-State active](https://docs.kernel.org/admin-guide/pm/amd-pstate.html), `powersave` plus `balance_performance` allows boost. The guide's everyday profile is balanced with `game-performance <command>` for individual jobs.

```bash
powerprofilesctl get
powerprofilesctl list
systemctl is-active power-profiles-daemon ananicy-cpp
cat /sys/devices/system/cpu/amd_pstate/status
for item in scaling_driver scaling_governor energy_performance_preference boost; do
    echo "$item"
    cat /sys/devices/system/cpu/cpufreq/policy*/"$item" | sort | uniq -c
done
sysctl kernel.watchdog kernel.soft_watchdog kernel.nmi_watchdog
```

Try `powerprofilesctl set performance` and compare the same workload. Restore with `powerprofilesctl set balanced`. Higher power and temperatures are possible. Keep watchdog diagnostics and CPU mitigations enabled for daily use. Leave EAC options alone.

To request performance at every boot, use this optional MAX service. Undo with `sudo systemctl disable --now ppd-performance.service` followed by `powerprofilesctl set balanced`.

```bash
sudo tee /etc/systemd/system/ppd-performance.service >/dev/null <<'EOF'
[Unit]
Description=Pin power-profiles-daemon to performance
After=power-profiles-daemon.service
Requires=power-profiles-daemon.service
[Service]
Type=oneshot
ExecStart=/usr/bin/powerprofilesctl set performance
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now ppd-performance.service
```

## Sysctl

Start after rebooting into and verifying the kernel from guide 02. The CachyOS-specific settings below assume that kernel is running.

Already set — don't duplicate: `vm.max_map_count=1048576` (Arch; **never set 262144, it lowers it**), cachyos-settings' `70-cachyos-settings.conf`, `vm.swappiness=150` (zram udev rule — sysctl.d cannot override it), `kernel.split_lock_mitigate=0`, `vm.compaction_proactiveness=0`. `kernel.sched_*` knobs no longer exist. Use `dirty_*_bytes` **or** `dirty_*_ratio`, never both.

`/etc/sysctl.d/99-vm-hdd.conf` (HDD root):

```
vm.dirty_background_bytes = 33554432
vm.dirty_bytes = 134217728
vm.dirty_writeback_centisecs = 1500
vm.dirty_expire_centisecs = 3000
vm.vfs_cache_pressure = 20
vm.watermark_scale_factor = 125
vm.watermark_boost_factor = 0
vm.compaction_proactiveness = 0
vm.page-cluster = 0
```

`/etc/sysctl.d/99-vm-ssd.conf` (SSD root — cachyos dirty defaults are fine):

```
vm.watermark_scale_factor = 125
vm.watermark_boost_factor = 0
vm.compaction_proactiveness = 0
vm.page-cluster = 0
```

`/etc/sysctl.d/99-network.conf` (optional):

```
net.ipv4.tcp_congestion_control = bbr3      # stock Arch kernel: bbr
net.core.default_qdisc = cake
net.ipv4.tcp_fastopen = 3
net.ipv4.tcp_mtu_probing = 1
net.ipv4.tcp_slow_start_after_idle = 0
net.core.rmem_max = 16777216
net.core.wmem_max = 16777216
net.ipv4.tcp_rmem = 4096 1048576 16777216
net.ipv4.tcp_wmem = 4096 65536 16777216
net.core.netdev_max_backlog = 16384
```

`/etc/sysctl.d/99-misc.conf`:

```
kernel.sysrq = 244
```

```bash
sudo sysctl --system && sysctl vm.swappiness vm.dirty_bytes net.ipv4.tcp_congestion_control
```

## Optional services

Choose only the sections you need. DNS-over-TLS requires the resolver configured in guide 01; microphone filtering requires the desktop's PipeWire services. Continue to [04 Storage and snapshots](./04-storage.md) if none apply.

### DNS-over-TLS (systemd-resolved)

```bash
sudo mkdir -p /etc/systemd/resolved.conf.d
sudo tee /etc/systemd/resolved.conf.d/dns_over_tls.conf >/dev/null <<'EOF'
[Resolve]
DNS=9.9.9.9#dns.quad9.net 149.112.112.112#dns.quad9.net 2620:fe::fe#dns.quad9.net 2620:fe::9#dns.quad9.net
#DNS=1.1.1.1#cloudflare-dns.com 1.0.0.1#cloudflare-dns.com
DNSOverTLS=yes
DNSSEC=no
Domains=~.
EOF
sudo systemctl restart systemd-resolved && resolvectl status | grep -E 'DNS Servers|Protocols'
```

### Mic noise suppression (RNNoise)

```bash
sudo pacman -S --needed noise-suppression-for-voice
mkdir -p ~/.config/pipewire/pipewire.conf.d
cat > ~/.config/pipewire/pipewire.conf.d/99-input-denoising.conf <<'EOF'
context.modules = [
    {   name = libpipewire-module-filter-chain
        flags = [ nofail ]
        args = {
            node.description = "Noise Canceling source"
            media.name       = "Noise Canceling source"
            filter.graph = {
                nodes = [
                    {   type = ladspa
                        name = rnnoise
                        plugin = "librnnoise_ladspa"
                        label  = noise_suppressor_mono
                        control = { "VAD Threshold (%)" = 50.0  "VAD Grace Period (ms)" = 200  "Retroactive VAD Grace (ms)" = 0 }
                    }
                ]
            }
            capture.props  = { node.name = "capture.rnnoise_source"  node.passive = true  audio.rate = 48000  audio.channels = 1  audio.position = [ MONO ] }
            playback.props = { node.name = "rnnoise_source"  media.class = Audio/Source  audio.rate = 48000  audio.channels = 1  audio.position = [ MONO ] }
        }
    }
]
EOF
systemctl --user restart pipewire.service     # then pick "Noise Canceling source" as input
```

### Android (ADB)

```bash
sudo pacman -S --needed android-tools android-udev && sudo usermod -aG adbusers "$USER"   # re-login; adb devices
```

## Auditing an existing install

```bash
journalctl -b -k --no-pager | grep -iE "invalid for parameter|Unknown kernel command line"   # rejected cmdline params
sysctl vm.swappiness vm.dirty_bytes vm.dirty_ratio vm.max_map_count; grep -r . /etc/sysctl.d/   # runtime vs files
awk '$3=="ext4"{print $2, $4, $6}' /etc/fstab                                                # passno 0 / missing errors=remount-ro on data partitions
pacman -Qq | grep -E '^(xf86-video-|xorg-xhost|plymouth$)'                                   # X11 leftovers; plymouth without its hook
ls ~/.config/xdg-desktop-portal/                                                             # user portals.conf overriding the compositor's
ps -eLo rtprio,policy,comm | grep data-loop                                                  # TS = PipeWire has no realtime priority
pacman -Qtdq; pacman -Qqm                                                                    # orphans; foreign packages (AUR -bin duplicates of [cachyos] packages)
command -v hdparm man less >/dev/null || echo "missing tools that rules/docs expect"
```

Common audit targets: rejected kernel parameters, sysctl overrides, missing filesystem checks, unused X11 packages, portal overrides, missing PipeWire realtime scheduling, duplicate package sources, and obsolete game launch variables. Use the commands above to inspect your installation before making changes.

---

[← 02 Kernel and Secure Boot](./02-boot.md) · [Arch guide](../%5B01%5D%20ArchAIO.md) · [Next → 04 Storage and snapshots](./04-storage.md)
