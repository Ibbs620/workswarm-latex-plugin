# workswarm-latex-plugin

A [WorkSwarm](https://openjiuwen.com/en/workswarm) plugin that gives agents the ability to
author LaTeX documents and compile them to PDF. It bundles a skill that guides
document generation and two tools backed by a local
[MiKTeX](https://miktex.org/download) installation.

## Features

- **Generate from scratch** — produce complete `.tex` documents (articles,
  reports, letters, theses, and more).
- **Fill in templates** — populate an existing LaTeX template with the
  information a user provides.
- **BibTeX bibliographies** — create `.bib` databases and resolve citations.
- **Figures and charts** — embed user-supplied images or generate charts with a
  method of the agent's choice (for example matplotlib or TikZ).
- **Compile to PDF** — turn a `.tex` file into a `.pdf` through the
  `latex_compile` tool.
- **Package discovery** — inspect the packages already installed in the local
  MiKTeX distribution with `latex_list_packages`.

## Requirements

| Requirement | Notes |
| --- | --- |
| [MiKTeX](https://miktex.org/download) | Provides `pdflatex` / `miktex-pdflatex` and `miktex`. Must be on `PATH`. |
| Python 3.11+ | The tools build on `openjiuwen` (`openjiuwen.core.foundation.tool`). |

If MiKTeX is not installed, both tools fail gracefully with a
`MIKTEX_NOT_FOUND` error instead of raising.

## Repository layout

```text
workswarm-latex-plugin/
├── README.md                 # this file
├── tests/
│   └── test_latex_tools.py   # unit tests for all three tools
└── latex/                    # the plugin package
    ├── manifest.json         # WorkSwarm plugin manifest
    ├── README.md             # plugin documentation
    ├── skills/
    │   └── latex-document-generator/
    │       └── SKILL.md      # agent workflow for producing documents
    └── tools/
        ├── latex_compile_tool.py        # .tex -> .pdf
        ├── bibtex_compile_tool.py       # .aux -> .bbl bibliography
        └── latex_list_packages_tool.py  # list installed MiKTeX packages
```

## Tools

All three tools are async `openjiuwen` `Tool` subclasses. Each exposes
`invoke()` and `stream()`.

### `latex_compile`

Compile a `.tex` file into a PDF with `pdflatex`.

| Input | Type | Required | Description |
| --- | --- | --- | --- |
| `document` | string | yes | Path to the `.tex` file to compile. Relative paths resolve against the process working directory. |
| `install_missing_packages` | boolean | no | When `true`, allow MiKTeX to install missing packages during compilation. |

Returns `{"success": true, "pdf_path": ..., "document": ..., "output": ...}` on
success, or `{"success": false, "error_code": ..., "error": ...}` on failure.
Error codes: `INVALID_DOCUMENT`, `DOCUMENT_NOT_FOUND`, `MIKTEX_NOT_FOUND`,
`COMPILATION_TIMEOUT`, `MIKTEX_EXECUTION_FAILED`, `COMPILATION_FAILED`.

### `bibtex_compile`

Run BibTeX for a document to build its `.bbl` bibliography.

| Input | Type | Required | Description |
| --- | --- | --- | --- |
| `document` | string | yes | Path to the main `.tex` file (the one that declares `\bibliography{...}`). Its `.aux` file, written by a previous `latex_compile` run, must already exist. |

Returns `{"success": true, "bbl_path": ..., "document": ..., "output": ...}`
on success, or `{"success": false, "error_code": ..., "error": ...}` on
failure. Error codes: `INVALID_DOCUMENT`, `DOCUMENT_NOT_FOUND`, `AUX_NOT_FOUND`,
`MIKTEX_NOT_FOUND`, `COMPILATION_TIMEOUT`, `BIBTEX_EXECUTION_FAILED`,
`COMPILATION_FAILED`.

### `latex_list_packages`

List the packages installed in the local MiKTeX distribution. Takes no inputs.

Returns `{"success": true, "packages": ["<name> <version>", ...]}` on success, or
`{"success": false, "error_code": ..., "error": ...}` on failure. Error codes:
`MIKTEX_NOT_FOUND`, `LIST_TIMEOUT`, `MIKTEX_EXECUTION_FAILED`, `LIST_FAILED`.

## Usage

Mount the `latex/` directory as a plugin in WorkSwarm. The host registers the
`Tool` subclasses under `latex/tools/` and makes the
`latex-document-generator` skill available to agents, which then reads
`skills/latex-document-generator/SKILL.md` when a LaTeX task matches.

Example `latex_compile` call:

```json
{
  "document": "C:/work/report/main.tex",
  "install_missing_packages": false
}
```

Agents are expected to ask the user before installing new LaTeX packages. If the
user declines, they should call `latex_list_packages` and rewrite the document
to use packages that are already installed.

## Testing

The tests mock the subprocess boundary, so they run without MiKTeX installed.

```bash
.venv/Scripts/python.exe -m unittest discover -s tests -p "test_*.py" -v
```

On macOS/Linux, use `.venv/bin/python` instead. See
[`latex/README.md`](latex/README.md) for more detail.
