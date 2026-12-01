"""Lightweight stand-in for the parts of SublimeLinter used by `linter.py`.

Sublime Text's plugin host (and with it the real `sublime` module and the
SublimeLinter package) is not available outside the editor.  This module
registers minimal `SublimeLinter` / `SublimeLinter.lint` modules in
`sys.modules` that mirror the behaviour of the SublimeLinter code paths the
plugin relies on, as read from SublimeLinter master
(22a3a340e87e0279db9240b8c88c5dc0038106a6, `lint/linter.py`):

- `LinterMeta` compiles a string `regex` class attribute.
- `Linter.get_cmd` calls a callable `cmd`, resolves `cmd[0]` to an
  executable (`build_cmd`) and replaces `${args}` with the user's `args`
  setting (`insert_args`).
- `Linter.run` -> `communicate` -> `finalize_cmd` substitutes `${var}` and
  `${var:default}` placeholders from the view context (backed by
  `sublime.expand_variables`) and passes the buffer on stdin.
- `Linter.find_errors` / `split_match` / `get_error_type` match the regex
  per output line, make line/col zero-based and classify severities.

It is intentionally small; it is not a substitute for testing inside Sublime
Text.
"""

import os
import re
import shlex
import sys
import types


ERROR = 'error'
WARNING = 'warning'

_VARIABLE_RE = re.compile(
    r'\\(?P<escaped>\$)'
    r'|\$\{(?P<braced>\w+)(?::(?P<default>[^}]*))?\}'
    r'|\$(?P<plain>\w+)'
)


def expand_variables(value, variables):
    """Approximate `sublime.expand_variables` for flat string values."""

    def replace(match):
        if match.group('escaped'):
            return '$'
        name = match.group('braced') or match.group('plain')
        if name in variables:
            return variables[name]
        return match.group('default') or ''

    return _VARIABLE_RE.sub(replace, value)


def substitute_variables(variables, value):
    if isinstance(value, str):
        value = value.replace(r'\\', r'\\\\')
        value = expand_variables(value, variables)
        return os.path.expanduser(value)
    if isinstance(value, (list, tuple)):
        return [substitute_variables(variables, item) for item in value]
    return value


class LintMatch(dict):
    def __getattr__(self, name):
        return self.get(name)


class View:
    """Minimal `sublime.View`: a file name and the scope at point 0."""

    def __init__(self, file_name=None, scope='source.js'):
        self._file_name = file_name
        self._scope = scope

    def file_name(self):
        return self._file_name

    def match_selector(self, point, selector):
        scopes = self._scope.split()
        for part in selector.split(','):
            part = part.strip()
            if any(s == part or s.startswith(part + '.') for s in scopes):
                return True
        return False


def view_context(view):
    """Mirror `get_view_context` for the file related variables."""
    context = {}
    filename = view.file_name()
    if filename:
        basename = os.path.basename(filename)
        context['file'] = filename
        context['file_path'] = os.path.dirname(filename)
        context['file_name'] = basename
        context['file_base_name'], context['file_extension'] = (
            os.path.splitext(basename))
    return context


class LinterMeta(type):
    def __init__(cls, name, bases, attrs):
        super().__init__(name, bases, attrs)
        cmd = attrs.get('cmd')
        if isinstance(cmd, str):
            cls.cmd = shlex.split(cmd)
        regex = attrs.get('regex')
        if isinstance(regex, str):
            if attrs.get('multiline', False):
                cls.re_flags |= re.MULTILINE
            cls.regex = re.compile(regex, cls.re_flags)


class Linter(metaclass=LinterMeta):
    cmd = ''
    regex = None
    re_flags = 0
    multiline = False
    line_col_base = (1, 1)
    default_type = ERROR
    defaults = {}

    # Test hook: what `cmd[0]` resolves to (NodeLinter would look in
    # node_modules/.bin, then PATH).
    resolved_executable = '/usr/local/bin/lunte'

    def __init__(self, view, settings=None):
        self.view = view
        self.settings = dict(self.defaults)
        self.settings.update(settings or {})
        self.context = view_context(view)

    @property
    def filename(self):
        return self.view.file_name() or ''

    def get_cmd(self):
        cmd = self.cmd
        if callable(cmd):
            cmd = cmd()
        if isinstance(cmd, str):
            cmd = shlex.split(cmd)
        else:
            cmd = list(cmd)
        return self.build_cmd(cmd)

    def build_cmd(self, cmd):
        path = self.resolved_executable
        cmd[0:1] = path if isinstance(path, list) else [path]
        return self.insert_args(cmd)

    def insert_args(self, cmd):
        args = self.settings.get('args', [])
        args = shlex.split(args) if isinstance(args, str) else list(args)
        if '${args}' in cmd:
            i = cmd.index('${args}')
            cmd[i:i + 1] = args
        else:
            cmd += args
        return cmd

    def finalize_cmd(self, cmd):
        """`communicate()` path: stdin linting, no implicit filename."""
        self.context['file_on_disk'] = self.filename
        return substitute_variables(self.context, cmd)

    def final_cmd(self):
        """What `lint()` would hand to `subprocess` for this view."""
        return self.finalize_cmd(self.get_cmd())

    def find_errors(self, output):
        for line in output.splitlines():
            match = self.regex.match(line.rstrip())
            if match:
                error = self.split_match(match)
                if error.message and error.line is not None:
                    yield error

    def split_match(self, match):
        error = LintMatch(match.groupdict())
        error['match'] = match
        error['line'] = self._base(error.get('line'), 0)
        error['col'] = self._base(error.get('col'), 1)
        error['error_type'] = (
            error.get('error_type')
            or self.get_error_type(error.get('error'), error.get('warning')))
        error['code'] = (
            error.get('code') or error.get('error') or error.get('warning') or '')
        return error

    def _base(self, value, index):
        if value is None:
            return None
        return int(value) - self.line_col_base[index]

    def get_error_type(self, error, warning):
        if error:
            return ERROR
        if warning:
            return WARNING
        return self.default_type


class NodeLinter(Linter):
    pass


def install():
    """Register the stub modules so `import linter` works outside Sublime."""
    package = types.ModuleType('SublimeLinter')
    package.__path__ = []
    lint = types.ModuleType('SublimeLinter.lint')
    for name in ('ERROR', 'WARNING', 'Linter', 'LintMatch', 'NodeLinter'):
        setattr(lint, name, globals()[name])
    package.lint = lint
    sys.modules.setdefault('SublimeLinter', package)
    sys.modules.setdefault('SublimeLinter.lint', lint)


def load_plugin():
    install()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    import linter
    return linter
