# Myron stock thermal configuration entry points

The shared mi_thermald executable requires a mode map before it can select a
thermal policy. Its stock actuator descriptions are a separate input. Merely
shipping the encrypted ODM thermal policies does not supply either input.

Restore these unmodified files in the Myron vendor tree and extraction list:

- `vendor/etc/thermal-map.conf`
- `vendor/etc/thermald-devices.conf`

They are device-owned inputs, not additions to the shared SM8850 vendor tree.
The vendor makefile copies both to `$(TARGET_COPY_OUT_VENDOR)/etc` using the
existing PRODUCT_COPY_FILES mechanism. Regenerating vendor files from the
updated proprietary-files.txt must retain both entries.

## Provenance and verification

Both files are extracted from the vendor partition of the official Myron
OS3.0.306.0.WPMCNXM full OTA:

https://bkt-sgp-miui-ota-update-alisgp.oss-ap-southeast-1.aliyuncs.com/OS3.0.306.0.WPMCNXM/myron-ota_full-OS3.0.306.0.WPMCNXM-user-16.0-0b34ee6a73.zip

The selected full-OTA operations are checked against their manifest SHA-256
hashes before decompression. EROFS extraction reads only verified operations;
the sparse intermediate images are incomplete and must never be flashed.
No claim is made that the entire OTA or partition was downloaded/verified.

The stock executable and stock ODM normal policy were compared byte-for-byte
against the existing repository inputs and match. Offline execution of the
stock ARM64 whitebox key-derivation function, followed by its AES-CBC policy
decryption, passes padding and UTF-8 checks. The normal policy contains six
virtual sensor sections, including VIRTUAL-SENSOR-FORMULA. Keys and decrypted
policies are not included in these changes.

The unmodified stock map decrypts successfully and maps mode 0 to
thermal-normal.conf and mode 19 to thermal-mgame.conf. The map contains generic
entries for additional products/modes; these entries are retained exactly as
shipped, not interpreted as a requirement to create missing device policies.

The stock map is 4032 bytes; the actuator descriptions are 4007 bytes.
The normal policy, temperature thresholds, daemon executable, whitebox mode
property and service startup are unchanged. No thermal-decrypt marker is added.

## Validation and remaining device check

GNU Make expansion confirms exactly one vendor destination for each new file.
The source extraction list includes both files once. Their bytes match the
stock extraction, and existing ODM policy copy entries remain unchanged.

This is a ROM vendor packaging correction, not a kernel Image change. A normal
ROM/vendor rebuild is required. After installing the matched build, verify
both file hashes/presence, configuration initialization and actual successful
board_sensor_temp reads. Registration of every cooling endpoint and successful
live board-temperature publication have not been established by offline tests.
