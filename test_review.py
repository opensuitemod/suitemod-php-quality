"""Exercise advisory review through the shipped application on disposable inputs."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.cli = Path(build.name) / 'php-quality'
        subprocess.run([sys.executable, Path(__file__).resolve().with_name('build-cli.py')], cwd=build.name, check=True)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name, content):
        (self.root / name).write_text(content if isinstance(content, str) else json.dumps(content))

    def review(self, *args, reject=False):
        result = subprocess.run([sys.executable, '-I', self.cli, 'review', '--json', *args],
                                cwd=self.root, text=True, capture_output=True)
        self.assertEqual(2 if reject else 0, result.returncode, result.stderr)
        if reject:
            self.assertFalse(result.stdout)
            self.assertNotIn('Traceback', result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    @unittest.skipUnless(os.environ.get('QUALITY_TEST_PARSER'), 'requires an isolated nikic/php-parser')
    def test_ast_keeps_literals_and_providers_and_never_executes_the_project(self):
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        self.write('LimitTest.php', r"""<?php
use PHPUnit\Framework\Attributes\Test as Spec;
file_put_contents('executed', 'unsafe');
class LimitTest {
    #[Spec] public function within() { $service = new Limit; self::assertTrue($service->allows(5)); }
    #[Spec] public function again() { $other = new Limit; self::assertTrue($other->allows(5)); }
    #[Spec] public function boundary() { $other = new Limit; self::assertTrue($other->allows(10)); }
    #[DataProvider('low')] public function test_low($n) { self::assertTrue(check($n)); }
    #[DataProvider('high')] public function test_high($n) { self::assertTrue(check($n)); }
    public function test_weak() { self::assertSame($v, $v); self::assertTrue(true); }
    public function test_repeatable() { self::assertSame(load(), load()); }
    public function test_reflection() {
        $field = new \ReflectionProperty(Limit::class, 'rate');
        $field->getValue($limit);
        (new \ReflectionMethod(Limit::class, 'check'))->invoke($limit);
    }
    public function test_metadata() { (new \ReflectionMethod(Limit::class, 'check'))->getParameters(); }
    public function test_mocks() {
        $this->mock(A::class); $this->mock(B::class); $this->mock(C::class); $this->mock(D::class);
    }
    public function test_one() { $a=1; $b=2; $c=3; one(); }
    public function test_two() { $x=1; $b=2; $c=3; two(); }
    public function test_three() { $a=1; $b=2; $c=3; three(); }
}
""")
        data = self.review('--parser', os.environ['QUALITY_TEST_PARSER'])
        self.assertFalse((self.root / 'executed').exists())
        self.assertEqual({'same-body': 1, 'trivial-assertion': 2, 'reflection-access': 1,
                          'many-doubles': 1, 'repeated-setup': 1}, data['counts'])
        clones = next(row for row in data['findings'] if row['rule'] == 'same-body')
        self.assertEqual(['LimitTest::within', 'LimitTest::again'], clones['tests'])

    def test_coverage_cross_checks_index_and_excludes_failed_tests_from_overlap(self):
        self.write('index.xml', """<phpunit xmlns="https://schema.phpunit.de/coverage/1.0"><project>
          <tests><test name="a" status="success"/><test name="b" status="success"/>
          <test name="bad" status="failure"/></tests>
          <directory><file name="Fee.php" href="Fee.php.xml" hash="123"/></directory></project></phpunit>""")
        line = '<line nr="{}"><covered by="a"/><covered by="bad"/><covered by="b"/></line>'
        report = """<phpunit><file name="Fee.php" hash="123"><class><method name="price" start="4"
          executableBranches="5" executedBranches="4" executablePaths="6" executedPaths="2"/>
          </class><coverage>""" + ''.join(line.format(n) for n in [5, 7, 8]) + '</coverage></file></phpunit>'
        self.write('Fee.php.xml', report)
        self.write('old.php.xml', '<broken/>')
        gap, overlap = self.review('--coverage-xml', '.')['findings']
        self.assertEqual(('Fee.php:4', 1, 4), (gap['location'], gap['branches'], gap['paths']))
        self.assertEqual(['a', 'b'], overlap['tests'])
        self.write('Fee.php.xml', report.replace('123', '456'))
        self.assertIn('index', self.review('--coverage-xml', '.', reject=True))

    def test_mutation_matches_require_isolated_tests_and_equal_mutant_outcomes(self):
        def mutant(key, test=None):
            return {'id': key, 'mutator': {'originalFilePath': 'Fee.php', 'originalStartLine': 3,
                                          'mutatorName': 'LessThan'},
                    'processOutput': f'1) Fee::{test}\nTests: 1, Assertions: 1.' if test else 'OK (1 test, 1 assertion)'}

        args = []
        for name in ['lower', 'again', 'edge']:
            args.extend(['--test-mutants', name + '.xml', name + '.json'])
            self.write(name + '.xml', f'<testsuite><testcase name="{name}" class="Fee"/></testsuite>')
            edge = name == 'edge'
            data = {'stats': {'totalMutantsCount': 2, 'killedCount': 1, 'escapedCount': 1, 'notCoveredCount': 0},
                    'killed': [mutant('x' if edge else 'y', name)], 'uncovered': [],
                    'escaped': [mutant('y' if edge else 'x')]}
            self.write(name + '.json', data)
        escaped, match = self.review('--infection', 'again.json', *args)['findings']
        self.assertEqual('mutation-escaped', escaped['rule'])
        self.assertEqual(['Fee::again', 'Fee::lower'], match['tests'])
        copy = json.loads((self.root / 'again.json').read_text())
        copy['killed'][0]['mutator']['originalSourceCode'] = 'another version'
        self.write('again.json', copy)
        self.assertEqual([], self.review(*args)['findings'])
        data['killed'][0]['processOutput'] = '1) Fee::other\nTests: 3, Assertions: 3.'
        self.write('edge.json', data)
        self.assertIn('isolated', self.review(*args, reject=True))
        data['killed'] = []
        self.write('edge.json', data)
        self.assertIn('Incomplete', self.review('--infection', 'edge.json', reject=True))

    def test_independent_reports_keep_diagnostic_ids_and_reject_partial_exports(self):
        self.write('junit.xml', """<testsuites><testsuite time="10">
          <testcase class="Fee" name="slow" time="2.1"/><testcase class="Fee" name="fast" time="0.2"/>
          <testcase class="Fee" name="missing"><skipped/></testcase></testsuite></testsuites>""")
        self.write('stan.json', {'totals': {'file_errors': 1, 'errors': 0}, 'errors': [],
                                'files': {'A.php': {'messages': [{'message': 'Bad type', 'line': 6,
                                                                  'identifier': 'argument.type'}]}}})
        data = {'paging': {'total': 1}, 'issues': [{'component': 'app:A.php', 'rule': 'php:S1',
                                                     'message': 'Check return', 'line': 9}]}
        self.write('sonar.json', data)
        report = self.review('--phpstan', 'stan.json', '--sonar', 'sonar.json', '--junit', 'junit.xml')
        self.assertEqual({'slow-test': 1, 'phpstan': 1, 'sonar': 1}, report['counts'])
        self.assertEqual(['argument.type', 'php:S1'], [item['identifier'] for item in report['findings'][1:]])
        data['paging']['total'] = 2
        self.write('sonar.json', data)
        self.assertIn('pagination', self.review('--sonar', 'sonar.json', reject=True))
