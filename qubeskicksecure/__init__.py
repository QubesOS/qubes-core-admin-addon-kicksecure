# -*- encoding: utf-8 -*-
#
# The Qubes OS Project, http://www.qubes-os.org
#
# Copyright (C) 2018 Marek Marczykowski-Górecki
#                               <marmarek@invisiblethingslab.com>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program; if not, see <http://www.gnu.org/licenses/>.

"""qubes-core-admin extension for handling Kicksecure related settings"""

import qubes.exc
import qubes.ext
import qubes.vm.adminvm
import qubes.vm.templatevm

PROTECTED_TAGS = frozenset(("sdwdate-gui-client",))

PROTECTED_FEATURES = frozenset(("kicksecure",))


class QubesKicksecureExtension(qubes.ext.Extension):
    """qubes-core-admin extension for handling Kicksecure related settings"""

    @qubes.ext.handler(
        "admin-permission:admin.vm.tag.Set",
        "admin-permission:admin.vm.tag.Remove",
    )
    def on_tag_set_or_remove(self, vm, event, arg, **kwargs):
        """Forbid changing Kicksecure policy tags for non-AdminVM"""
        # pylint: disable=unused-argument
        if arg in PROTECTED_TAGS and not isinstance(
            vm, qubes.vm.adminvm.AdminVM
        ):
            raise qubes.exc.PermissionDenied(
                f"changing this tag is prohibited by {__name__}"
            )

    @qubes.ext.handler(
        "admin-permission:admin.vm.feature.Set",
        "admin-permission:admin.vm.feature.Remove",
    )
    def on_feature_set_or_remove(self, vm, event, arg, **kwargs):
        """Forbid changing Kicksecure template features for non-AdminVM"""
        # pylint: disable=unused-argument
        if arg in PROTECTED_FEATURES and not isinstance(
            vm, qubes.vm.adminvm.AdminVM
        ):
            raise qubes.exc.PermissionDenied(
                f"changing this feature is prohibited by {__name__}"
            )

    def apply_tags(self, vm):
        """Apply the appropriate tags to Kicksecure VMs."""
        if not isinstance(vm, qubes.vm.LocalVM):
            return

        if vm.features.check_with_template(
            "whonix-gw", None
        ) or vm.features.check_with_template("whonix-ws", None):
            return

        if vm.features.check_with_template("kicksecure", None):
            vm.tags.add("sdwdate-gui-client")
        else:
            vm.tags.discard("sdwdate-gui-client")

    @qubes.ext.handler("domain-add", system=True)
    def on_domain_add(self, app, _event, vm, **_kwargs):
        """Handle new AppVM created on kicksecure template and adjust its
        default settings
        """
        # pylint: disable=unused-argument
        self.apply_tags(vm)

    @qubes.ext.handler("features-request")
    def on_features_request(self, vm, _event, untrusted_features):
        """Handle kicksecure template advertising itself"""
        # Allow VM to advertise itself as kicksecure. But do not allow to drop
        #  that info on its own
        if not isinstance(vm, qubes.vm.templatevm.TemplateVM):
            return
        if "created-by-dom0" not in vm.tags:
            return
        if any(
            tag == "backup-restore-in-progress"
            or tag.startswith("restored-from-backup-")
            for tag in vm.tags
        ):
            return
        # Accept Kicksecure only while qubes.PostInstall is importing a
        # dom0-created template.  The qrexec feature is already set by then
        # (qvm-template-postprocess), so check the features PostInstall adds.
        if any(
            feature in vm.features
            for feature in ("os-distribution", "qubes-agent-version", "vmexec")
        ):
            return
        if untrusted_features.get("kicksecure") == "1":
            vm.features["kicksecure"] = True

    @qubes.ext.handler("domain-load")
    def on_domain_load(self, vm, _event):
        """Retroactively add tags to kicksecure."""
        self.apply_tags(vm)

    @qubes.ext.handler(
        "property-set:template",
        "property-reset:active_template",
    )
    def on_property_set_template(
        self, vm, event, name, newvalue=None, oldvalue=None
    ):
        """Add tags to AppVMs that become based upon Kicksecure."""
        # pylint: disable=too-many-positional-arguments,unused-argument
        self.apply_tags(vm)
