"""Exercise the distributable CLI outside the source tree."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CommandTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        subprocess.run([sys.executable, Path(__file__).resolve().with_name('build-cli.py')], cwd=cls.root, check=True)

    def cli(self, *args):
        return subprocess.run([sys.executable, '-I', 'php-quality', *args], cwd=self.root,
                              text=True, capture_output=True)

    def test_layout_reports_failure_for_one_project_and_continues(self):
        for name in ('missing', 'valid'):
            subprocess.run(['git', 'init', '-q', name], cwd=self.root, check=True)
        (self.root / 'valid/ExampleTest.php').touch()
        (self.root / 'valid/phpunit.xml').write_text(
            '<phpunit><testsuites><testsuite name="example"><directory>.</directory></testsuite></testsuites></phpunit>')
        result = self.cli('layout', '--json', 'missing', 'valid')
        self.assertEqual(1, result.returncode)
        missing, valid = json.loads(result.stdout)
        self.assertIn('no PHPUnit configuration found', missing['errors'])
        self.assertEqual((1, []), (valid['tests'], valid['errors']))

    def test_clover_uses_statement_metrics_and_only_reports_known_missed_lines(self):
        report = self.root / 'clover.xml'
        report.write_text("""<coverage><project>
          <file name="A.php"><line num="1" type="method" count="0"/>
            <metrics statements="1" coveredstatements="0"/></file>
          <package name="example"><file name="B.php"><class><metrics statements="4"/></class>
            <line num="2" type="stmt" count="0"/><line num="3" type="stmt" count="0"/>
            <line num="8" type="stmt" count="2"/>
            <metrics statements="4" coveredstatements="2"/></file></package>
          <metrics statements="5" coveredstatements="2"/></project></coverage>""")
        result = self.cli('coverage', '--json', report)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            'covered': 2, 'total': 5, 'missed': 3,
            'gaps': [{'file': 'B.php', 'missed': 2, 'lines': [2, 3], 'unlocated': 0},
                     {'file': 'A.php', 'missed': 1, 'lines': [], 'unlocated': 1}],
        })
        self.assertIn('B.php  2-3', self.cli('coverage', report).stdout)

    def test_broken_reports_do_not_claim_clean_coverage(self):
        report = self.root / 'invalid.xml'
        for source in ('<coverage>', '<coverage><project/></coverage>',
                       '<coverage><project><metrics statements="0" coveredstatements="0"/></project></coverage>',
                       '<coverage><project><metrics statements="3" coveredstatements="3"/></project></coverage>'):
            with self.subTest(source=source):
                report.write_text(source)
                result = self.cli('coverage', report)
                self.assertEqual(2, result.returncode)
                self.assertIn('invalid.xml', result.stderr)
                self.assertNotIn('Traceback', result.stderr)
