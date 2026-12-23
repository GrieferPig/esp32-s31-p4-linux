# SPDX-License-Identifier: BSD-2-Clause
P4_FIRMWARE_VERSION = universal-751856d0b2b0
P4_FIRMWARE_SITE = file://$(BR2_EXTERNAL_ESP32_S31_PATH)/../firmware-inputs
P4_FIRMWARE_SITE_METHOD = file
P4_FIRMWARE_SOURCE = p4-firmware-inputs.tar
P4_FIRMWARE_STRIP_COMPONENTS = 0
P4_FIRMWARE_LICENSE = GPL-2.0+
P4_FIRMWARE_INSTALL_TARGET = NO
P4_FIRMWARE_INSTALL_IMAGES = YES

define P4_FIRMWARE_INSTALL_IMAGES_CMDS
	$(INSTALL) -m 0644 $(@D)/spl-p4-uart.bin $(BINARIES_DIR)/spl-p4-uart.bin
	$(INSTALL) -m 0644 $(@D)/uboot-p4-uart.bin $(BINARIES_DIR)/uboot-p4-uart.bin
	$(INSTALL) -m 0644 $(@D)/spl-p4-usb.bin $(BINARIES_DIR)/spl-p4-usb.bin
	$(INSTALL) -m 0644 $(@D)/uboot-p4-usb.bin $(BINARIES_DIR)/uboot-p4-usb.bin
endef

$(eval $(generic-package))
