'use strict';
'require view';
'require form';
'require fs';
'require rpc';
'require ui';

var serviceList = rpc.declare({
	object: 'service',
	method: 'list',
	params: [ 'name' ],
	expect: { '': {} }
});

return view.extend({
	load: function() {
		return L.resolveDefault(serviceList('magpie'), null);
	},

	render: function(services) {
		var running = services && services.magpie && services.magpie.instances &&
			Object.values(services.magpie.instances).some(function(instance) { return instance.running; });
		var m = new form.Map('magpie', _('Magpie'),
			_('The gateway listens on this device only. The management page is local by default; access it with an SSH tunnel to port 3430.'));
		var s = m.section(form.NamedSection, 'main', 'magpie', _('Service'));
		var o = s.option(form.DummyValue, '_status', _('Status'));
		o.cfgvalue = function() { return services === null ? _('Unknown') : (running ? _('Running') : _('Stopped')); };
		o = s.option(form.Flag, 'enabled', _('Enable service'));
		o.rmempty = false;
		o = s.option(form.Flag, 'web', _('Enable management page'));
		o.rmempty = false;
		o.depends('enabled', '1');
		o = s.option(form.Flag, 'web_lan', _('Listen on all network interfaces'),
			_('This includes WAN interfaces. Anyone with the access link can change settings and use accounts. HTTP sends that link unencrypted; restrict access with your firewall. Find the link in the system log.'));
		o.rmempty = false;
		o.depends({ enabled: '1', web: '1' });
		o = s.option(form.Value, 'web_addr', _('Management page address'),
			_('Optional host:port. When set, this takes precedence over the all-interfaces option.'));
		o.datatype = 'ipaddrport(1)';
		o.placeholder = '127.0.0.1:3430';
		o.depends({ enabled: '1', web: '1' });
		o = s.option(form.Value, 'gateway_addr', _('Gateway address'),
			_('A non-loopback address exposes the gateway to the network; restrict access with keys and a firewall.'));
		o.datatype = 'ipaddrport(1)';
		o.placeholder = '127.0.0.1:3425';
		o.depends('enabled', '1');
		o = s.option(form.Flag, 'auto_update', _('Automatically update official Magpie releases'),
			_('Checks every six hours. Requires cron and is currently supported on OpenWrt 24.10 Cortex-A72; updates use verified packages and keep a rollback backup.'));
		o.rmempty = false;
		return m.render();
	},

	handleSaveApply: function(ev, mode) {
		return this.handleSave(ev).then(function() {
			return fs.exec('/etc/init.d/magpie', [ 'enable' ]);
		}).then(function(result) {
			if (result.code !== 0)
				throw new Error(result.stderr || _('Could not enable the service at boot'));
			// Register procd's reload trigger before UCI applies the new values.
			return fs.exec('/etc/init.d/magpie', [ 'start' ]);
		}).then(function(result) {
			if (result.code !== 0)
				throw new Error(result.stderr || _('Could not register the service'));
			ui.changes.apply(mode == '0');
		}).catch(function(err) {
			ui.addNotification(null, E('p', {}, err.message));
			throw err;
		});
	}
});
