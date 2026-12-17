"""Regression tests for discovery and malformed-case rejection; no databases."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quality import layout


class TestLayoutTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.write('tests/Feature/OneTest.php', '<?php')
        self.write('tests/Feature/Optional/TwoTest.php', '<?php')

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def discover(self, config):
        files = {path for path in self.root.rglob('*') if path.is_file()}
        return layout.configured_tests(self.root, config, files)

    def test_ignored_files_cannot_make_an_empty_suite_pass(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('.gitignore', 'tests/Feature/Optional/\n')
        self.write('phpunit.xml', """<phpunit><testsuites>
          <testsuite name="base"><directory> tests/Feature </directory></testsuite>
          <testsuite name="optional"><directory>tests/Feature/Optional</directory></testsuite>
        </testsuites></phpunit>""")
        errors, count, _ = layout.check_repository(self.root)
        self.assertEqual(1, count)
        self.assertEqual(["phpunit.xml: empty suite 'optional'"], errors)

    def test_exclusion_is_local_to_its_suite_and_file_selectors_are_included(self):
        config = self.write('phpunit.xml', '''<phpunit><testsuites>
          <testsuite name="base"><directory>tests/Feature</directory><exclude>tests/Feature/Optional</exclude></testsuite>
          <testsuite name="optional"><file>tests/Feature/Optional/TwoTest.php</file></testsuite>
        </testsuites></phpunit>''')
        selected, errors = self.discover(config)
        self.assertEqual([], errors)
        self.assertEqual({'OneTest.php', 'TwoTest.php'}, {path.name for path in selected})

    def test_local_config_overrides_dist_and_exclusions_only_filter_directory_scans(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('phpunit.xml.dist', '<phpunit/>')
        self.write('tests/Helper.php', '<?php')
        self.write('phpunit.xml', """<phpunit><testsuite name="all">
          <directory suffix="">tests</directory><directory>tests/Feature/Optional</directory>
          <exclude>tests/Feature/Optional</exclude><file>tests/Feature/Optional/TwoTest.php</file>
        </testsuite></phpunit>""")
        self.assertEqual(([], 2, 0), layout.check_repository(self.root))

    def test_missing_directories_files_and_empty_suites_fail(self):
        config = self.write('phpunit.xml', '''<phpunit><testsuites><testsuite name="broken">
          <directory>tests/Missing</directory><file>tests/MissingTest.php</file>
        </testsuite></testsuites></phpunit>''')
        selected, errors = self.discover(config)
        self.assertEqual(set(), selected)
        self.assertEqual(3, len(errors))

    def test_duplicate_suite_membership_is_rejected(self):
        config = self.write('phpunit.xml', '''<phpunit><testsuites>
          <testsuite name="all"><directory>tests/Feature</directory></testsuite>
          <testsuite name="optional"><file>tests/Feature/Optional/TwoTest.php</file></testsuite>
        </testsuites></phpunit>''')
        _, errors = self.discover(config)
        self.assertEqual(1, len(errors))
        self.assertIn('test belongs to multiple suites', errors[0])

    def test_overlapping_directories_within_a_suite_are_rejected(self):
        config = self.write('phpunit.xml', '''<phpunit><testsuites><testsuite name="all">
          <directory>tests/Feature</directory><directory>tests/Feature/Optional</directory>
        </testsuite></testsuites></phpunit>''')
        _, errors = self.discover(config)
        self.assertEqual(1, len(errors))
        self.assertIn('duplicate selection', errors[0])

    def test_configuration_without_suites_fails(self):
        config = self.write('phpunit.xml', '<phpunit/>')
        selected, errors = self.discover(config)
        self.assertEqual(set(), selected)
        self.assertEqual(1, len(errors))
        self.assertIn('no test suites configured', errors[0])

    def test_undiscovered_new_test_fails_the_repository_check(self):
        self.write('phpunit.xml', '''<phpunit><testsuites><testsuite name="narrow">
          <file>tests/Feature/OneTest.php</file>
        </testsuite></testsuites></phpunit>''')
        files = [Path('phpunit.xml'), Path('tests/Feature/OneTest.php'), Path('tests/Feature/Optional/TwoTest.php')]
        with patch.object(layout, 'owned_files', return_value=files):
            errors, count, _ = layout.check_repository(self.root)
        self.assertEqual(1, count)
        self.assertEqual(1, len(errors))
        self.assertIn('TwoTest.php: not discovered', errors[0])

    def cases(self):
        return {'specification_version': 1, 'rule': 'example.rule', 'adapter': 'tests/Feature/OneTest.php',
                'cases': [{'id': 'valid-case', 'input': {}, 'expected': {'result': '0.01'}}]}

    def validate(self, data):
        path = self.write('tests/Specifications/example.json', json.dumps(data))
        return layout.validate_cases(self.root, path, {self.root / 'tests/Feature/OneTest.php'})

    def test_valid_cases_preserve_decimal_strings(self):
        self.assertEqual([], self.validate(self.cases()))

    def test_empty_duplicate_unknown_and_malformed_cases_fail(self):
        variants = []
        empty = self.cases()
        empty['cases'] = []
        variants.append(empty)
        duplicate = self.cases()
        duplicate['cases'] *= 2
        variants.append(duplicate)
        extra = self.cases()
        extra['cases'][0]['ignored'] = True
        variants.append(extra)
        malformed = self.cases()
        malformed['cases'][0]['expected'] = []
        variants.append(malformed)
        version = self.cases()
        version['specification_version'] = True
        variants.append(version)
        unknown = self.cases()
        unknown['ignored'] = True
        variants.append(unknown)
        for data in variants:
            with self.subTest(data=data):
                self.assertTrue(self.validate(data))

    def test_adapters_must_be_discovered_and_cannot_escape_the_package(self):
        for adapter in ('../outside/Test.php', '/tmp/Test.php', 'tests/Feature/UndiscoveredTest.php', None):
            data = self.cases()
            data['adapter'] = adapter
            with self.subTest(adapter=adapter):
                self.assertTrue(self.validate(data))

    def test_ambiguous_keys_and_nonstandard_json_numbers_fail(self):
        valid = json.dumps(self.cases())
        invalid = [
            valid.replace('"specification_version": 1', '"specification_version": 1, "specification_version": 1'),
            valid.replace('"0.01"', 'NaN'),
        ]
        for source in invalid:
            path = self.write('tests/Specifications/example.json', source)
            with self.subTest(source=source):
                self.assertTrue(layout.validate_cases(self.root, path, {self.root / 'tests/Feature/OneTest.php'}))


if __name__ == '__main__':
    unittest.main()
