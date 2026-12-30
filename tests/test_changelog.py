import unittest

import helpers

changelog = helpers.load("changelog.py")


class TestChangelog(unittest.TestCase):
    def test_parse_semver_handles_v_prefix_and_rejects_non_semver(self):
        self.assertEqual(changelog.parse_semver("v0.97.2"), (0, 97, 2))
        self.assertEqual(changelog.parse_semver("1.2.3"), (1, 2, 3))
        self.assertIsNone(changelog.parse_semver("release-2026"))
        self.assertIsNone(changelog.parse_semver("v1.0.0-rc1"))

    def test_classify_commit_groups_conventional_types_and_breaking(self):
        self.assertEqual(changelog.classify_commit("feat(lora): add safetensors resume"), ("feat", "**lora:** add safetensors resume"))
        self.assertEqual(changelog.classify_commit("fix: resolve lease race"), ("fix", "resolve lease race"))
        self.assertEqual(changelog.classify_commit("feat(api)!: drop v1 token format"), ("breaking", "**api:** drop v1 token format"))
        self.assertEqual(changelog.classify_commit("chore(security): add Cosign OIDC"), ("security", "**security:** add Cosign OIDC"))
        self.assertEqual(changelog.classify_commit("non-conventional subject"), ("other", "non-conventional subject"))

    def test_render_changelog_outputs_keep_a_changelog_sections(self):
        md = changelog.render_changelog(
            [
                ("v0.97.2", "2026-12-30", ["fix(lora): safetensors resume", "feat(compute): track desktop version"]),
                ("v0.97.1", "2026-12-30", ["chore(security): add SLSA provenance"]),
            ]
        )
        self.assertIn("## [v0.97.2] - 2026-12-30", md)
        self.assertIn("### Added\n- **compute:** track desktop version", md)
        self.assertIn("### Fixed\n- **lora:** safetensors resume", md)
        self.assertIn("### Security\n- **security:** add SLSA provenance", md)


if __name__ == "__main__":
    unittest.main()
