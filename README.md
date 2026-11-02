# SublimeLinter-contrib-lunte

[lunte](https://github.com/holepunchto/lunte) support for Sublime Text 4 through
[SublimeLinter](https://packagecontrol.io/packages/SublimeLinter).
supports JavaScript and JSX.

## install

1. install SublimeLinter 4 and Node.js.
2. install lunte in your project (`npm install --save-dev lunte`) or on `PATH`.
3. put this repository in Sublime Text's `Packages` directory as
   `SublimeLinter-contrib-lunte` and restart the editor.

SublimeLinter resolves the project-local executable before checking `PATH`.
the buffer is sent through stdin with its filename so lunte can select the parser.
unsaved JSX buffers use `untitled.jsx`.

## settings

use SublimeLinter's settings to pass arguments or select an executable:

```json
{
  "linters": {
    "lunte": {
      "args": ["--rule", "no-var=warn"],
      "executable": "/absolute/path/to/lunte"
    }
  }
}
```

the executable override is optional. `.lunterc` and `.lunterc.json` are resolved
from the working directory; SublimeLinter's `working_dir` setting can override it.
use SublimeLinter's `excludes` setting to skip files. `.lunteignore` does not apply
in stdin mode.

## tests

```sh
python3 -m unittest discover -s tests -t .
```

set `LUNTE_BIN` or put `lunte` on `PATH` to include CLI smoke tests:

```sh
LUNTE_BIN=/path/to/lunte/bin/lunte python3 -m unittest discover -s tests -t .
```

## credits

originally written by Eduard Castellano in
[holepunchto/lunte#12](https://github.com/holepunchto/lunte/pull/12).

## license

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
