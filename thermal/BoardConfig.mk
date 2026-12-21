# SPDX-License-Identifier: Apache-2.0
# K90 Pro Max only. Set MYRON_ENABLE_CONTEXT_THERMAL=false to omit
# both the observer and its dedicated policy. Power HAL always takes priority.
ifneq ($(filter myron %_myron,$(TARGET_PRODUCT)),)
MYRON_ENABLE_CONTEXT_THERMAL ?= true
ifeq ($(MYRON_ENABLE_CONTEXT_THERMAL),true)
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/thermal/sepolicy/private
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/thermal/sepolicy/vendor
endif
endif
