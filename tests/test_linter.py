import unittest

from tests import host_stub

plugin = host_stub.load_plugin()
Lunte = plugin.Lunte
View = host_stub.View


def make_linter(file_name=None, scope='source.js', settings=None):
    return Lunte(View(file_name, scope), settings)


def parse(output):
    return list(make_linter('/project/app.js').find_errors(output))


class CommandTest(unittest.TestCase):
    def test_saved_file_is_passed_as_stdin_filename(self):
        linter = make_linter('/project/src/App.jsx', 'source.jsx')
        self.assertEqual(
            linter.final_cmd(),
            ['/usr/local/bin/lunte', '--stdin', '--', '/project/src/App.jsx'])

    def test_cmd_uses_file_placeholder(self):
        linter = make_linter('/project/src/App.jsx', 'source.jsx')
        self.assertEqual(
            linter.cmd(), ['lunte', '--stdin', '${args}', '--', '${file}'])

    def test_path_with_spaces_stays_one_argument(self):
        path = '/Users/me/My Projects/web app/App.jsx'
        cmd = make_linter(path, 'source.jsx').final_cmd()
        self.assertEqual(cmd[-2:], ['--', path])

    def test_windows_drive_path_is_passed_verbatim(self):
        path = 'C:\\Users\\me\\My Projects\\App.jsx'
        cmd = make_linter(path, 'source.jsx').final_cmd()
        self.assertEqual(cmd[-2:], ['--', path])

    def test_windows_unc_path_is_passed_verbatim(self):
        path = '\\\\server\\share\\src\\App.jsx'
        cmd = make_linter(path, 'source.jsx').final_cmd()
        self.assertEqual(cmd[-1], path)

    def test_filename_starting_with_dash_is_not_an_option(self):
        cmd = make_linter('-weird.js').final_cmd()
        self.assertEqual(cmd[-2:], ['--', '-weird.js'])

    def test_user_args_go_before_the_filename(self):
        linter = make_linter(
            '/project/app.js',
            settings={'args': ['--rule', 'no-var=warn', '--env', 'node']})
        self.assertEqual(
            linter.final_cmd(),
            ['/usr/local/bin/lunte', '--stdin', '--rule', 'no-var=warn',
             '--env', 'node', '--', '/project/app.js'])

    def test_user_args_as_string(self):
        linter = make_linter('/p/a.js', settings={'args': '--global foo,bar'})
        self.assertEqual(
            linter.final_cmd()[1:],
            ['--stdin', '--global', 'foo,bar', '--', '/p/a.js'])

    def test_local_executable_list_is_spliced_in(self):
        linter = make_linter('/p/a.js')
        linter.resolved_executable = ['/usr/bin/node', '/p/node_modules/lunte/bin/lunte']
        self.assertEqual(
            linter.final_cmd(),
            ['/usr/bin/node', '/p/node_modules/lunte/bin/lunte', '--stdin',
             '--', '/p/a.js'])

    def test_unsaved_js_buffer_has_no_filename(self):
        cmd = make_linter(None, 'source.js').final_cmd()
        self.assertEqual(cmd, ['/usr/local/bin/lunte', '--stdin'])

    def test_unsaved_jsx_buffer_gets_jsx_fallback_name(self):
        cmd = make_linter(None, 'source.jsx meta.jsx.js').final_cmd()
        self.assertEqual(
            cmd, ['/usr/local/bin/lunte', '--stdin', '--', 'untitled.jsx'])

    def test_default_selector(self):
        self.assertEqual(Lunte.defaults['selector'], 'source.js, source.jsx')


class OutputTest(unittest.TestCase):
    def test_error_with_rule(self):
        [e] = parse(
            "/project/app.js:2:1  ERROR (no-var)  "
            "Unexpected var, use 'let' or 'const' instead.")
        self.assertEqual(e.error_type, 'error')
        self.assertEqual(e.code, 'no-var')
        self.assertEqual((e.line, e.col), (1, 0))
        self.assertEqual(
            e.message, "Unexpected var, use 'let' or 'const' instead.")

    def test_warning_with_rule(self):
        [e] = parse(
            "/project/app.js:2:5  WARNING (prefer-const)  "
            "'b' is never reassigned. Use 'const' instead.")
        self.assertEqual(e.error_type, 'warning')
        self.assertEqual(e.code, 'prefer-const')
        self.assertEqual((e.line, e.col), (1, 4))

    def test_parse_error_without_rule(self):
        [e] = parse('/project/App.jsx:4:12  ERROR  Unexpected token (4:11)')
        self.assertEqual(e.error_type, 'error')
        self.assertIsNone(e.match.group('code'))
        # SublimeLinter falls back to the severity text as the code.
        self.assertEqual(e.code, 'ERROR')
        self.assertEqual((e.line, e.col), (3, 11))
        self.assertEqual(e.message, 'Unexpected token (4:11)')

    def test_unnamed_stdin_label(self):
        [e] = parse('input:4:12  ERROR  Unexpected token (4:11)')
        self.assertEqual((e.line, e.col), (3, 11))

    def test_path_with_spaces(self):
        [e] = parse(
            "/Users/me/my app/src dir/App.jsx:3:1  ERROR (no-undef)  "
            "'foo' is not defined.")
        self.assertEqual((e.line, e.col), (2, 0))
        self.assertEqual(e.code, 'no-undef')
        self.assertEqual(e.message, "'foo' is not defined.")

    def test_windows_drive_path(self):
        [e] = parse(
            "C:\\Users\\me\\my app\\App.jsx:10:7  WARNING (no-unused-vars)  "
            "'x' is defined but never used.")
        self.assertEqual((e.line, e.col), (9, 6))
        self.assertEqual(e.error_type, 'warning')
        self.assertEqual(e.code, 'no-unused-vars')

    def test_message_containing_location_like_text(self):
        [e] = parse(
            "/p/a.js:1:2  ERROR (x)  bad thing at a.js:9:9  ERROR  here")
        self.assertEqual((e.line, e.col), (0, 1))
        self.assertEqual(e.code, 'x')
        self.assertEqual(e.message, 'bad thing at a.js:9:9  ERROR  here')

    def test_plugin_rule_ids(self):
        [e] = parse("/p/a.js:1:1  WARNING (my-plugin/some-rule)  msg")
        self.assertEqual(e.code, 'my-plugin/some-rule')
        self.assertEqual(e.error_type, 'warning')

    def test_ansi_colored_output(self):
        [e] = parse(
            "/p/a.js:3:13  \x1b[33mWARNING (eqeqeq)\x1b[0m  "
            "Expected '===' and instead saw '=='.")
        self.assertEqual(e.error_type, 'warning')
        self.assertEqual(e.code, 'eqeqeq')
        self.assertEqual(e.message, "Expected '===' and instead saw '=='.")

    def test_multiple_diagnostics_summary_and_crlf(self):
        output = '\r\n'.join([
            "/tmp/s.js:3:13  ERROR (eqeqeq)  Expected '===' and instead saw '=='.",
            "/tmp/s.js:4:10  ERROR (no-debugger)  Unexpected debugger statement.",
            "/tmp/s.js:1:7  ERROR (no-unused-vars)  'a' is defined but never used.",
            "/tmp/s.js:2:5  WARNING (prefer-const)  'b' is never reassigned. Use 'const' instead.",
            "3 errors, 1 warning",
            "",
        ])
        errors = parse(output)
        self.assertEqual(
            [(e.line, e.col, e.error_type, e.code) for e in errors],
            [(2, 12, 'error', 'eqeqeq'),
             (3, 9, 'error', 'no-debugger'),
             (0, 6, 'error', 'no-unused-vars'),
             (1, 4, 'warning', 'prefer-const')])
        self.assertTrue(all(not e.message.endswith('\r') for e in errors))

    def test_non_diagnostic_lines_are_ignored(self):
        output = '\n'.join([
            '\u2713 No issues found',
            '1 error',
            'Unknown option: --nope',
            '/p/a.js:?:?  ERROR  no location',
        ])
        self.assertEqual(parse(output), [])


if __name__ == '__main__':
    unittest.main()
