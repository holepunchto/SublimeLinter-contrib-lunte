from SublimeLinter.lint import NodeLinter


class Lunte(NodeLinter):
    column_unit = 'utf16'
    # <path>:<line>:<col>  ERROR|WARNING [(rule-id)]  <message>
    regex = (
        r'^.*?:(?P<line>\d+):(?P<col>\d+)\s{2}'
        r'(?:\x1b\[[0-9;]*m)?'
        r'(?:(?P<error>ERROR)|(?P<warning>WARNING))'
        r'(?: \((?P<code>[^)]+)\))?'
        r'(?:\x1b\[[0-9;]*m)?'
        r'\s{2}(?P<message>.+)$'
    )
    line_col_base = (1, 1)

    defaults = {
        'disable_if_not_dependency': False,
        'selector': 'source.js, source.jsx',
    }

    def cmd(self):
        cmd = ['lunte', '--stdin', '${args}']
        if self.context.get('file'):
            cmd += ['--', '${file}']
        elif self.view.match_selector(0, 'source.jsx'):
            cmd += ['--', 'untitled.jsx']
        return cmd
