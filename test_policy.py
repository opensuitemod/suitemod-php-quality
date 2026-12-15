import unittest
from unittest.mock import patch

import policy


class ProfileTest(unittest.TestCase):
    def setUp(self):
        self.parent = dict.fromkeys(policy.DISABLED | {'php:S1192'}, 'CODE_SMELL')
        self.parent.update({'php:bug': 'BUG', 'php:security': 'VULNERABILITY'})

    def test_policy_preserves_defects_and_new_rules(self):
        self.parent['php:new'] = 'CODE_SMELL'
        self.assertEqual(policy.expected(self.parent), {
            'php:S1192': 'CODE_SMELL', 'php:bug': 'BUG',
            'php:security': 'VULNERABILITY', 'php:new': 'CODE_SMELL',
        })

    def test_reclassified_rule_blocks_apply_before_any_write(self):
        for key in ['php:S1192', min(policy.DISABLED)]:
            with self.subTest(rule=key), patch.object(policy, 'api') as api:
                api.return_value = {'profiles': [{'name': policy.PARENT}]}
                with patch.object(policy, 'active', return_value={**self.parent, key: 'BUG'}), self.assertRaises(SystemExit):
                    policy.check('sample', True)
                api.assert_called_once_with('qualityprofiles/search', language='php')

    def test_missing_defect_rule_stops_apply_before_profile_changes(self):
        available = {
            policy.PARENT: {'key': 'base'},
            policy.NAME: {'key': 'custom', 'parentKey': 'base'},
        }
        drift = self.parent.copy()
        del drift['php:bug']
        with (
            patch.object(policy, 'profiles', return_value=available),
            patch.object(policy, 'active', side_effect=[self.parent, drift]),
            patch.object(policy, 'api') as api,
            self.assertRaisesRegex(SystemExit, 'php:bug'),
        ):
            policy.check('sample', True)
        api.assert_not_called()

    def test_read_only_check_never_repairs_a_missing_profile(self):
        with patch.object(policy, 'api') as api:
            api.return_value = {'profiles': [{'name': policy.PARENT}]}
            with patch.object(policy, 'active', return_value=self.parent), self.assertRaisesRegex(SystemExit, "missing"):
                policy.check('sample', False)
            self.assertTrue(all(call.args == ('qualityprofiles/search',) for call in api.call_args_list))
