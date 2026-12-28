import unittest

import qubes.exc
import qubes.vm.adminvm
import qubes.vm.templatevm

import qubeskicksecure


class FakeFeatures(dict):
    def check_with_template(self, name, default=None):
        return self.get(name, default)


class FakeVM:
    def __init__(self, features=None, tags=None):
        self.name = "work"
        self.features = FakeFeatures(features or {})
        self.tags = set(tags or ())


class FakeTemplateVM(qubes.vm.templatevm.TemplateVM):
    def __init__(self, features=None, tags=None):
        self.name = "debian-12-kicksecure"
        self.features = FakeFeatures(features or {})
        self.tags = set(tags or ())


class TC_QubesKicksecure(unittest.TestCase):
    def setUp(self):
        self.ext = qubeskicksecure.QubesKicksecureExtension()

    def test_000_protected_tags_and_features(self):
        vm = FakeVM()
        admin = qubes.vm.adminvm.AdminVM()
        for event in (
            "admin-permission:admin.vm.tag.Set",
            "admin-permission:admin.vm.tag.Remove",
        ):
            with self.subTest(event=event):
                with self.assertRaises(qubes.exc.PermissionDenied):
                    self.ext.on_tag_set_or_remove(
                        vm, event, "sdwdate-gui-client"
                    )
                self.ext.on_tag_set_or_remove(
                    admin, event, "sdwdate-gui-client"
                )
                self.ext.on_tag_set_or_remove(vm, event, "work")
                self.ext.on_tag_set_or_remove(admin, event, "work")
        for event in (
            "admin-permission:admin.vm.feature.Set",
            "admin-permission:admin.vm.feature.Remove",
        ):
            with self.subTest(event=event):
                with self.assertRaises(qubes.exc.PermissionDenied):
                    self.ext.on_feature_set_or_remove(vm, event, "kicksecure")
                self.ext.on_feature_set_or_remove(admin, event, "kicksecure")
                self.ext.on_feature_set_or_remove(vm, event, "qrexec")
                self.ext.on_feature_set_or_remove(admin, event, "qrexec")

    def test_001_features_request_accepts_fresh_template(self):
        template = FakeTemplateVM({"qrexec": "1"}, tags={"created-by-dom0"})
        self.ext.on_features_request(
            template, "features-request", {"kicksecure": "1"}
        )
        self.assertTrue(template.features["kicksecure"])
        self.assertEqual(template.tags, {"created-by-dom0"})

    def test_002_features_request_rejects_untrusted_templates(self):
        non_template = FakeVM(tags={"created-by-dom0"})
        self.ext.on_features_request(
            non_template, "features-request", {"kicksecure": "1"}
        )
        self.assertNotIn("kicksecure", non_template.features)

        restored = FakeTemplateVM(tags={"created-by-disp1234"})
        self.ext.on_features_request(
            restored, "features-request", {"kicksecure": "1"}
        )
        self.assertNotIn("kicksecure", restored.features)

        for tag in (
            "backup-restore-in-progress",
            "restored-from-backup-at-2026-12-27",
        ):
            restoring = FakeTemplateVM(tags={"created-by-dom0", tag})
            self.ext.on_features_request(
                restoring, "features-request", {"kicksecure": "1"}
            )
            self.assertNotIn("kicksecure", restoring.features)

        for feature in ("os-distribution", "qubes-agent-version", "vmexec"):
            initialized = FakeTemplateVM(
                {"qrexec": "1", feature: "1"},
                tags={"created-by-dom0"},
            )
            self.ext.on_features_request(
                initialized, "features-request", {"kicksecure": "1"}
            )
            self.assertNotIn("kicksecure", initialized.features)

        for untrusted in (
            {"kicksecure": "0"},
            {"kicksecure": ""},
            {},
        ):
            not_one = FakeTemplateVM({"qrexec": "1"}, tags={"created-by-dom0"})
            self.ext.on_features_request(not_one, "features-request", untrusted)
            self.assertNotIn("kicksecure", not_one.features)
