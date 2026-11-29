include $(TOPDIR)/rules.mk

PKG_NAME:=magpie
PKG_VERSION:=$(if $(MAGPIE_VERSION),$(MAGPIE_VERSION),0.0.0)
PKG_RELEASE:=$(if $(MAGPIE_PKG_RELEASE),$(MAGPIE_PKG_RELEASE),1)
PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

# Preserve the official binary byte-for-byte, including its attestation hash.
RSTRIP:=:

define Package/magpie
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Magpie AI gateway (headless)
  URL:=https://github.com/yetone/magpie
  DEPENDS:=@(aarch64) +ca-bundle +curl +jsonfilter
endef

define Package/magpie/description
 Headless Magpie gateway and optional local web interface.
endef

define Package/magpie/conffiles
/etc/config/magpie
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
endef

# The release workflow supplies the verified upstream ARM64 binary.
define Build/Compile
	test -n "$(MAGPIE_BINARY)" && test -f "$(MAGPIE_BINARY)"
endef

define Package/magpie/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/usr/sbin $(1)/usr/libexec $(1)/etc/init.d $(1)/etc/config $(1)/etc/uci-defaults
	$(INSTALL_BIN) $(MAGPIE_BINARY) $(1)/usr/bin/magpie
	$(INSTALL_BIN) ./files/magpie-start $(1)/usr/libexec/magpie-start
	$(INSTALL_BIN) ./files/magpie-package-update $(1)/usr/sbin/magpie-package-update
	$(INSTALL_BIN) ./files/magpie-cron-defaults $(1)/etc/uci-defaults/95-magpie-update
	$(INSTALL_BIN) ./files/magpie.init $(1)/etc/init.d/magpie
	$(INSTALL_CONF) ./files/magpie.config $(1)/etc/config/magpie
endef

$(eval $(call BuildPackage,magpie))
