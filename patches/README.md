# Myron OS4 platform changes

The kernel, device trees, common device and vendor changes belong together.
Use the Myron OS4.0.6 device and vendor profiles with the lineage-24.0 SM8850
kernel and DTS. Updating those repositories alone leaves two Android platform
projects unchanged. Apply the changes below before starting an Android build.

## Apply to the Android checkout

Run at the source root. The first invocation only checks both projects.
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

## Verify

Use a C++17 compiler and a JDK 17 or newer. The RKPD test uses a local
mock connection. It requires no device or network.

```sh
p=device/xiaomi/myron/patches
python3 -B "$p/thermal/test_skin.py" hardware/qcom-caf/thermal
python3 -B "$p/RemoteKeyProvisioning/offline_test.py" packages/modules/RemoteKeyProvisioning
```

Rebuild the ROM including the thermal service, com.android.rkpd APEX, policy,
device trees and kernel modules. Check the running build before comparing
battery history. Verify the SKIN temperature against board_sensor_temp,
both camera process domains, video playback and suspend time under similar
screen-off conditions. The VPP change defers startup. Test an actual client
to check DSP session creation.

## Revert the two platform changes

```sh
python3 -B device/xiaomi/myron/patches/myron_platform.py --revert
```

This leaves the device, vendor and kernel checkouts unchanged.
