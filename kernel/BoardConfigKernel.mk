# SPDX-License-Identifier: Apache-2.0
include $(COMMON_PATH)/kernel/BoardConfigKernel.mk

# The OS4.0.6 ADSP uses different charging commands from the OS3 firmware.
TARGET_KERNEL_CONFIG += vendor/myron_os406.config

# Preserve the validated partition/load lists. kernel.mk owns installation.
include $(DEVICE_PATH)/kernel/modules.mk
SYSTEM_KERNEL_MODULES := $(MYRON_SYSTEM_MODULES)
BOOT_KERNEL_MODULES := $(MYRON_RAMDISK_MODULES)
RECOVERY_KERNEL_MODULES := $(MYRON_RAMDISK_MODULES)
BOARD_SYSTEM_KERNEL_MODULES_LOAD := false
BOARD_VENDOR_KERNEL_MODULES_LOAD := $(MYRON_VENDOR_LOAD_MODULES)
BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD := $(MYRON_BOOT_LOAD_MODULES)
BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD := $(MYRON_RECOVERY_LOAD_MODULES)
BOARD_RECOVERY_KERNEL_MODULES_LOAD := $(MYRON_RECOVERY_LOAD_MODULES)
BOARD_USES_SYSTEM_DLKMIMAGE := true
BOARD_USES_VENDOR_DLKMIMAGE := true

# DT compilation uses the normal dtbs target. Image assembly retains the
# device-validated IDs, provider checks and FastRPC child ordering.
TARGET_NEEDS_DTBOIMAGE := true
TARGET_KERNEL_DTB := dtbs
BOARD_CUSTOM_DTBIMG_MK := $(DEVICE_PATH)/kernel/dtb.mk
BOARD_CUSTOM_DTBOIMG_MK := $(DEVICE_PATH)/kernel/dtbo.mk

BOARD_VENDOR_DLKMIMAGE_FILE_SYSTEM_TYPE := erofs
BOARD_VENDOR_DLKMIMAGE_EROFS_COMPRESSOR := lz4hc,9
TARGET_USERIMAGES_SPARSE_EROFS_DISABLED := true

# Keep native Kbuild O= absolute for a relative custom OUT_DIR.
# This standard build variable is evaluated after the shared config is loaded.
override KERNEL_BUILD_OUT_PREFIX = $(if $(filter /%,$(OUT_DIR)),,$(BUILD_TOP)/)
