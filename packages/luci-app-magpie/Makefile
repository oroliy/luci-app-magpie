include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-magpie
PKG_VERSION:=$(if $(MAGPIE_VERSION),$(MAGPIE_VERSION),0.0.0)
PKG_RELEASE:=$(if $(MAGPIE_PKG_RELEASE),$(MAGPIE_PKG_RELEASE),1)
PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

define Package/luci-app-magpie
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=LuCI support for Magpie
  DEPENDS:=+luci-base +magpie
  PKGARCH:=all
endef

define Build/Prepare
endef

define Build/Compile
endef

define Package/luci-app-magpie/install
	$(CP) ./root/* $(1)/
	$(INSTALL_DIR) $(1)/www
	$(CP) ./htdocs/* $(1)/www/
endef

$(eval $(call BuildPackage,luci-app-magpie))
