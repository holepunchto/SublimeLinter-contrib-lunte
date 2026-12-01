"""CLI smoke tests; set LUNTE_BIN or put lunte on PATH."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import host_stub

plugin = host_stub.load_plugin()

JSX_SOURCE = (
    'const unused = 1\n'
    'var y = 2\n'
    'export const App = () => <div>{y}</div>\n'
)


def find_lunte():
    path = os.environ.get('LUNTE_BIN') or shutil.which('lunte')
    if not path:
        return None
    if sys.platform == 'win32' and not path.lower().endswith(('.cmd', '.exe')):
        node = shutil.which('node')
        return [node, path] if node else None
    return [path]


LUNTE = find_lunte()


@unittest.skipUnless(LUNTE, 'set LUNTE_BIN or put lunte on PATH')
class LunteCliSmokeTest(unittest.TestCase):
    def setUp(self):
        self.cwd = tempfile.mkdtemp(prefix='lunte smoke ')
        self.addCleanup(shutil.rmtree, self.cwd)

    def lint(self, file_name, source, scope='source.js', settings=None):
        if file_name:
            file_name = os.path.join(self.cwd, 'src dir', file_name)
        linter = plugin.Lunte(host_stub.View(file_name, scope), settings)
        linter.resolved_executable = list(LUNTE)
        cmd = linter.final_cmd()
        proc = subprocess.run(
            cmd, input=source.encode('utf8'), cwd=self.cwd,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        output = proc.stdout.decode('utf8')
        self.assertEqual(proc.stderr.decode('utf8'), '', cmd)
        return cmd, output, list(linter.find_errors(output))

    def test_jsx_file_parses_with_filename(self):
        cmd, output, errors = self.lint('App.jsx', JSX_SOURCE, 'source.jsx')
        self.assertTrue(cmd[-1].endswith(os.path.join('src dir', 'App.jsx')))
        self.assertNotIn('Unexpected token', output)
        self.assertEqual(
            sorted((e.line, e.col, e.error_type, e.code) for e in errors),
            [(0, 6, 'error', 'no-unused-vars'), (1, 0, 'error', 'no-var')])

    def test_jsx_without_filename_is_a_parse_error(self):
        linter = plugin.Lunte(host_stub.View(None, 'source.js'))
        linter.resolved_executable = list(LUNTE)
        cmd = linter.final_cmd()
        proc = subprocess.run(
            cmd, input=JSX_SOURCE.encode('utf8'), cwd=self.cwd,
            stdout=subprocess.PIPE, timeout=60)
        errors = list(linter.find_errors(proc.stdout.decode('utf8')))
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].message.startswith('Unexpected token'))

    def test_unsaved_jsx_buffer_uses_fallback_name(self):
        cmd, output, errors = self.lint(None, JSX_SOURCE, 'source.jsx')
        self.assertEqual(cmd[-2:], ['--', 'untitled.jsx'])
        self.assertNotIn('Unexpected token', output)
        self.assertEqual(len(errors), 2)

    def test_warning_and_error_severities(self):
        cmd, output, errors = self.lint(
            'app.js', 'var a = 1\n', settings={'args': ['--rule', 'no-var=warn']})
        self.assertEqual(
            sorted((e.line, e.col, e.error_type, e.code) for e in errors),
            [(0, 0, 'warning', 'no-var'), (0, 4, 'error', 'no-unused-vars')])

    def test_clean_js(self):
        cmd, output, errors = self.lint('ok.js', 'console.log(1)\n')
        self.assertEqual(errors, [])
        self.assertIn('No issues found', output)


if __name__ == '__main__':
    unittest.main()
