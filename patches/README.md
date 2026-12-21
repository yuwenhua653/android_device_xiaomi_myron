# Myron OS4 platform changes

The kernel, device trees, common device and vendor changes belong together.
Use the Myron OS4.0.6 device and vendor profiles with the lineage-24.0 SM8850
kernel and DTS. Updating those repositories alone leaves three Android
platform projects unchanged. Apply the changes below before starting an Android build.

## Apply to the Android checkout

Run at the source root. The first invocation only checks the three projects.
The second applies the patches to matching sources and verifies every changed
file. Both the unmodified thermal project and the combined Nezha thermal
configuration are supported. Review newly synced upstream revisions before
updating the blob hashes.

```sh
p=device/xiaomi/myron/patches
python3 -B "$p/myron_platform.py" &&
python3 -B "$p/myron_platform.py" --apply
```

The thermal patch reads the calibrated board temperature published by
mi_thermald. An absent or invalid first sample must leave the other CPU,
GPU and battery readings intact. A valid sample can arrive later over netlink.
The kernel module is required for the mi-board-skin zone.

The RKPD patch requests cancellation after 20 seconds per Widevine HTTP round
on Myron and limits each connect to four seconds. It preserves certificate
checks, transport security, the original endpoint, request data and retry
limits. Scheduling, DNS, a second round or a later retry can extend elapsed
job time. Real network reachability still determines provisioning success.

The camera patch in frameworks/base requests CAMERA_STREAMING_LOW on Myron while
at least one camera stream is active. It releases the hint after the last
stream closes or the camera service dies. The common powerhint.json maps
this hint to scene 15, ahead of game scene 19 and normal scene 0. Keep the
common device and Power HAL configuration in sync with this patch.

The SystemUI patch in frameworks/base updates the shared lock-screen and
always-on display charging callback. On Myron, wait for Android to report
full charge even if the gauge has reached 100%. Other devices retain the
SettingsLib decision. The patch leaves the reported percentage and all
charge thresholds unchanged. A checkout with the camera patch already
applied can use the same two commands above to add just the missing patch.

## Verify

Use a C++17 compiler and a JDK 17 or newer. The RKPD test uses a local
mock connection. It requires no device or network.

```sh
p=device/xiaomi/myron/patches
python3 -B "$p/thermal/test_skin.py" hardware/qcom-caf/thermal
python3 -B "$p/RemoteKeyProvisioning/offline_test.py" packages/modules/RemoteKeyProvisioning
python3 -B "$p/frameworks-base/test_camera.py" . device/xiaomi/sm8850-common/configs/perf/powerhint.json
```

Rebuild the ROM including SystemUI, services.jar, the thermal service, com.android.rkpd
APEX, policy, device trees and kernel modules. Check the running build before comparing
battery history. Verify the SKIN temperature against board_sensor_temp,
both camera process domains, video playback and suspend time under similar
screen-off conditions. The VPP change defers startup. Test an actual client
to check DSP session creation.

On Myron, open camera preview and return to the launcher. Check that the
framework logs the streaming request and release. Look for myron_scene
requests 15 and 0 and matching reads by mi_thermald. If a game hint is
still active, expect 19 on release instead of 0.

While plugged in at 100%, compare the status from adb shell dumpsys battery
with both lock-screen and always-on text. Status 2 should still show charging.
Status 5 should show charged. Verify the transition without reconnecting USB.

For a read-only ADB check, run this command at the Android source root.
The script saves a filtered report in the current directory. It does not
start apps or write device nodes.

```sh
python3 -B device/xiaomi/myron/patches/thermal/collect.py --seconds 60
```

## Revert the four patches across three platform projects

```sh
python3 -B device/xiaomi/myron/patches/myron_platform.py --revert
```

This leaves the device, vendor and kernel checkouts unchanged.
