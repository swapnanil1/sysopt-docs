# 15 — Android rear camera as a USB webcam

Optional setup for an existing Arch desktop using a CachyOS kernel, with Secure Boot and kernel lockdown kept enabled. The phone streams its rear camera through scrcpy into a virtual webcam that browsers, OBS and other V4L2 applications can select.

Use a USB data cable first. Camera capture requires **Android 12 or newer** and **scrcpy 2.2 or newer**. Custom ROMs must expose a working Android camera API. If the phone already offers a native USB **Webcam** mode, try that first; it can avoid adb, scrcpy and the virtual-camera module entirely.

Run the command blocks yourself, in order. This guide creates two persistent configuration files; the camera stream starts only when you run scrcpy. Return to the [Arch index](../%5B01%5D%20ArchAIO.md) for the rest of the desktop setup.

## 1. Pre-flight checks

```bash
uname -r
sudo sbctl status
cat /sys/kernel/security/lockdown
modinfo v4l2loopback | grep -E 'filename|vermagic|signer|sig_key'
lsmod | grep v4l2loopback
ls -l /dev/video* 2>/dev/null
```

For the Secure Boot path, expect **Secure Boot: Enabled** and `[integrity]` or `[confidentiality]` in the lockdown output. The module's `vermagic` must match the running kernel. Empty output from the last two commands is normal before the virtual webcam is created.

This guide reserves `/dev/video10`. If that device already exists, identify it before continuing:

```bash
v4l2-ctl --list-devices
```

If another camera uses number 10, choose a free number and replace **every** `video_nr=10` and `/dev/video10` below accordingly.

## 2. Use the kernel-supplied module

[CachyOS kernels include v4l2loopback](https://wiki.cachyos.org/features/kernel/). Check which package supplies the installed module:

```bash
pacman -Qo "$(modinfo -n v4l2loopback)"
```

This path uses the module supplied with the kernel package. It needs no separate DKMS package, kernel headers, MOK enrollment, or private signing key. The kernel package supplies its replacement on updates; reboot into the updated kernel before using it.

**A populated `signer` field alone does not prove that the kernel trusts the signature.** Loading the module successfully while lockdown is active is the acceptance check in step 4. Signing a UKI with sbctl does not itself sign kernel modules or establish module-signing trust.

If the module is missing, belongs to a separate DKMS package, or its signature is rejected, stop at that point. A different kernel or module package needs its own verified signing path; do not assume a generic `mokutil --import` procedure works with direct systemd-boot/UKI booting. Keep Secure Boot and lockdown enabled. See the [kernel signing documentation](https://docs.kernel.org/admin-guide/module-signing.html) for the distinction between signing and trusted keys.

## 3. Install the applications

```bash
sudo pacman -Syu --needed scrcpy android-tools android-udev v4l-utils psmisc mpv
```

**If this updates the kernel, reboot before continuing.** Keep the existing signed-UKI update process from [step 8](./08-secure-boot.md).

```bash
sudo reboot
```

## 4. Load the virtual webcam and save its configuration

With the module not yet loaded, create one virtual camera for the current session:

```bash
sudo modprobe v4l2loopback \
  devices=1 \
  video_nr=10 \
  card_label="Android Rear Camera" \
  exclusive_caps=1
```

Verify it:

```bash
lsmod | grep v4l2loopback
ls -l /dev/video10
v4l2-ctl --list-devices
```

**Continue only if loading succeeds and `/dev/video10` exists.** If loading fails, inspect the error and kernel log:

```bash
sudo journalctl -k -b --no-pager -n 50
```

Once successful, save the options. These commands write two webcam-specific files. If either file already exists, review and preserve its contents before replacing it.

```bash
printf '%s\n' \
  'options v4l2loopback devices=1 video_nr=10 card_label="Android Rear Camera" exclusive_caps=1' \
  | sudo tee /etc/modprobe.d/android-webcam.conf
```

Load the virtual camera automatically at boot:

```bash
printf '%s\n' 'v4l2loopback' \
  | sudo tee /etc/modules-load.d/android-webcam.conf
```

| Option | Purpose |
|---|---|
| `devices=1` | Create one virtual webcam. |
| `video_nr=10` | Give it the predictable path `/dev/video10`. |
| `card_label="Android Rear Camera"` | Set the name applications display. |
| `exclusive_caps=1` | Advertise output capabilities until a producer attaches, then capture capabilities; this helps Chromium/WebRTC compatibility. |

Start scrcpy **before** opening the application's camera selector. With `exclusive_caps=1`, the device may not appear as a capture camera until scrcpy is feeding it. Use `exclusive_caps=0` only if a particular application requires simultaneous output/capture capabilities; it can reduce browser compatibility.

Repeating `modprobe` does not change an already loaded module's options. If it was loaded with different settings, save the configuration and **reboot**. Do not blindly unload it: other applications or virtual cameras might be using it. No initramfs rebuild is needed for this normal post-boot module load.

## 5. Prepare Android and authorize adb

On the phone:

1. Enable **Developer options**, usually by tapping **Build number** seven times.
2. Enable **USB debugging**.
3. Connect a USB data cable and unlock the phone.
4. Accept **Allow USB debugging?** for this computer. Trust it permanently only if it is your computer.

On the desktop, run as your normal user:

```bash
adb devices -l
```

Expect a serial followed by `device`. For `unauthorized`, unlock the phone and accept the authorization prompt. If no prompt appears, revoke USB debugging authorizations in the phone's developer settings, reconnect and authorize again.

The `android-udev` package supplies USB access rules. If the phone is missing or adb reports insufficient permissions, reload those rules, then unplug and reconnect the phone:

```bash
sudo udevadm control --reload-rules
```

Use a known data cable and another USB port if necessary. Run adb and scrcpy without sudo.

## 6. Start the rear-camera stream

Connect one phone initially. Check the installed version and available cameras:

```bash
scrcpy --version
scrcpy --list-cameras
```

Start a 720p-class, 30 FPS stream. This example selects camera ID `0`; confirm it is listed as a back camera above, or substitute the appropriate rear-camera ID for the phone:

```bash
scrcpy \
  --video-source=camera \
  --camera-id=0 \
  --max-size=1280 \
  --camera-ar=16:9 \
  --camera-fps=30 \
  --video-codec=h264 \
  --no-audio \
  --no-video-playback \
  --v4l2-sink=/dev/video10
```

Leave the terminal running. **Ctrl+C** stops the stream. No scrcpy preview window is opened; check the image in step 7. Select a microphone separately in the calling application, since this command disables phone audio capture.

Camera capture uses `--camera-fps`, rather than the display-mirroring `--max-fps` option. To request a larger image, change `--max-size=1280` to `--max-size=1920`, subject to phone support and USB/encoding performance.

For a different rear lens, replace `--camera-id=0` with another listed back-camera ID. To select a rear camera automatically, replace `--camera-id=0` with `--camera-facing=back`. Never pass both selection options. If several phones are connected, add `-s SERIAL` to scrcpy, using the serial from adb.

For explicit resolution selection:

```bash
scrcpy --list-camera-sizes
```

Replace both `--max-size=1280` and `--camera-ar=16:9` with a supported `--camera-size=WIDTHxHEIGHT`. Do not combine those automatic-size options with an explicit camera size. Camera IDs, advertised sizes and actual support vary by phone and ROM. See the [scrcpy camera documentation](https://github.com/Genymobile/scrcpy/blob/master/doc/camera.md).

## 7. Verify the picture and select the webcam

While scrcpy runs, open a second terminal:

```bash
v4l2-ctl --list-devices
v4l2-ctl -d /dev/video10 --all
mpv av://v4l2:/dev/video10
```

Close mpv after checking the picture. Then open the browser, OBS or calling application and select **Android Rear Camera**. Grant its camera permission when prompted. For OBS, add a **Video Capture Device (V4L2)** source.

The application must support V4L2 and have permission to access the video device. Sandboxed applications may need camera permissions or portal integration. The [scrcpy V4L2 documentation](https://github.com/Genymobile/scrcpy/blob/master/doc/v4l2.md) describes the virtual-camera output.

## 8. Troubleshooting

| Symptom | Likely cause and next step |
|---|---|
| Module signature rejected | Inspect the kernel log and package ownership. Use a module signed by a key the running kernel trusts; keep Secure Boot and lockdown enabled. Do not use sbctl to sign a `.ko` file. |
| Module missing after a kernel update | Reboot into the updated kernel, then check `uname -r` and `modinfo` again. |
| `/dev/video10` missing | Check the `modprobe` error, kernel log and device-number collisions. Check whether the module was already loaded with other options. |
| Old module options remain | Save the configuration and reboot. Running `modprobe` again cannot reconfigure an already loaded module. |
| Application does not list the webcam | Start scrcpy first, reopen the camera selector or application, and check application permissions. Keep `exclusive_caps=1` for browsers initially. |
| Black or green picture | Close other camera consumers, restart scrcpy and test with mpv. If mpv works, check the application's chosen device and capture format. |
| scrcpy connects but the camera fails | Close phone camera applications and check the camera privacy toggle. Verify Android 12+ and working ROM camera support; inspect scrcpy's error. |
| Wrong lens or resolution | List cameras and sizes. Select the correct camera ID and a supported size using step 6. |
| adb says `unauthorized` | Unlock the phone and authorize it again; revoke debugging authorizations and reconnect if necessary. |
| Multiple adb devices | Add `-s SERIAL` to scrcpy. |
| DKMS rebuild failure | This kernel-supplied route does not use DKMS. Inspect module package ownership; an existing DKMS installation is a different signing/build path and should not be mixed in blindly. |

Useful diagnostics:

```bash
sudo journalctl -k -b --no-pager | grep -iE 'lockdown|module verification|signature|v4l2loopback'
sudo journalctl -b -u systemd-modules-load --no-pager
modinfo v4l2loopback | grep -E 'filename|vermagic|signer|sig_key'
adb devices -l
```

Lockdown messages about hibernation or direct PCI access do not themselves mean that v4l2loopback was rejected. Read the actual module-loading error.

## 9. Cleanup and rollback

Stop scrcpy with **Ctrl+C** and close camera applications. These are the only persistent files created by this guide:

| File | Purpose |
|---|---|
| `/etc/modprobe.d/android-webcam.conf` | Virtual-camera options. |
| `/etc/modules-load.d/android-webcam.conf` | Load the module at boot. |

**Delete only the files created for this setup.** If you replaced pre-existing files, restore their original contents instead.

```bash
sudo rm -f -- \
  /etc/modprobe.d/android-webcam.conf \
  /etc/modules-load.d/android-webcam.conf
```

Reboot to unload the virtual-camera module safely:

```bash
sudo reboot
```

For removal without rebooting, first stop every producer and consumer and check all video devices for users:

```bash
sudo fuser -v /dev/video*
```

Only if nothing uses any v4l2loopback device and no other virtual camera is needed:

```bash
sudo modprobe -r v4l2loopback
```

Package removal is optional. Keep the kernel package and existing Secure Boot configuration. This guide creates no signing keys and enrolls no MOK, so there is nothing to unenroll. You can also revoke this computer's USB debugging authorization on the phone.
