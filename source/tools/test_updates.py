import json
import unittest
from unittest.mock import patch

import mx2_updates


class UpdateTests(unittest.TestCase):
    def test_numeric_version_order_and_test_upgrade(self):
        notes = '## Changes\n\n- One\n- Two\n\n<script>plain text</script>'
        response = dict(tag_name='v0.8.10', draft=False, prerelease=False, body=notes)
        with patch.object(mx2_updates, '_read_release', return_value=json.dumps(response).encode()):
            self.assertEqual(mx2_updates.latest_update('0.8.9'), mx2_updates.ReleaseUpdate('0.8.10', notes))
            self.assertEqual(mx2_updates.latest_update('0.8.10-preview'), mx2_updates.ReleaseUpdate('0.8.10', notes))
            self.assertIsNone(mx2_updates.latest_update('0.8.10'))
            self.assertIsNone(mx2_updates.latest_update('0.9.0'))

    def test_untrusted_or_unpublished_release_ignored(self):
        base = dict(tag_name='v0.9.0', draft=False, prerelease=False)
        for key, value in (('draft', True), ('prerelease', True), ('tag_name', 'v0.9.0-rc.1'),
                           ('tag_name', 'https://other.invalid'), ('tag_name', 9)):
            with self.subTest(key=key, value=value):
                with patch.object(mx2_updates, '_read_release', return_value=json.dumps(dict(base, **{key: value})).encode()):
                    with self.assertRaises(ValueError):
                        mx2_updates.latest_update('0.8.2')
        with patch.object(mx2_updates, '_read_release', return_value=b'x' * (mx2_updates.MAX_RESPONSE + 1)):
            with self.assertRaises(ValueError):
                mx2_updates.latest_update('0.8.2')

    def test_release_link_is_built_from_validated_version(self):
        self.assertEqual(mx2_updates.release_url('0.9.0'),
                         'https://github.com/Jean-Ceyrien/mx2-companion/releases/tag/v0.9.0')
        with self.assertRaises(ValueError):
            mx2_updates.release_url('0.9.0/../../releases')
