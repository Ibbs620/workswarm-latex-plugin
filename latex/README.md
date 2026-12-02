# LaTeX plugin

The `latex/` package is a WorkSwarm plugin that lets agents author LaTeX
documents and compile them to PDF. It pairs a single skill with two tools that
wrap a local [MiKTeX](https://miktex.org/download) installation.

## Contents

```text
latex/
├── manifest.json                  # WorkSwarm plugin manifest
├── skills/
│   └── latex-document-generator/
│       └── SKILL.md               # agent workflow for producing documents
└── tools/
    ├── latex_compile_tool.py      # latex_compile: .tex -> .pdf
    └── latex_list_packages_tool.py# latex_list_packages: list installed packages
```

Unit tests live at the repository root under `tests/` (they are not part of the
plugin package).

## Skill: `latex-document-generator`

`skills/latex-document-generator/SKILL.md` is loaded by an agent when a request
involves authoring, populating, illustrating, citing, or building a LaTeX
document. It walks the agent through:

1. Establishing the brief (mode, document type, content, citations, figures).
2. Setting up a self-contained project directory (`main.tex`, `refs.bib`,
   `figures/`).
3. Writing content from scratch or filling in a user-provided template.
4. Building a BibTeX bibliography (`refs.bib`, `\bibliography`, the
   `pdflatex` → `bibtex` → `pdflatex` → `pdflatex` sequence).
5. Adding figures, charts, and images (user-provided or agent-generated).
6. Compiling with `latex_compile`.
7. Verifying the result and reporting the output paths.

The skill also states that the agent must **ask the user before installing
additional LaTeX packages**. If the user declines, the agent uses
`latex_list_packages` to see what is available and rewrites the document to use
only those packages.

## Tools

Both tools are `openjiuwen` `Tool` subclasses
(`openjiuwen.core.foundation.tool`). Each implements `invoke()` and `stream()`
and never raises for expected failures — it returns a `success: false` result
with an `error_code` instead.

### `latex_compile`

Compile a `.tex` document with `pdflatex` and return the generated PDF path.

**Inputs**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `document` | string | yes | Path to the `.tex` file. A `~` is expanded; relative paths resolve against the process working directory. Must end in `.tex`. |
| `install_missing_packages` | boolean | no | When exactly `true`, runs with `--enable-installer`; otherwise `--disable-installer`. |

The tool runs `pdflatex --halt-on-error --interaction=nonstopmode
(--enable-installer|--disable-installer) <document>` in the document's directory
with a 300-second timeout, then checks that the sibling `.pdf` exists.

**Result**

```json
// success
{
  "success": true,
  "pdf_path": "/abs/path/main.pdf",
  "document": "/abs/path/main.tex",
  "output": "...compiler output..."
}

// failure
{
  "success": false,
  "error_code": "COMPILATION_FAILED",
  "error": "! Undefined control sequence.",
  "output": "...compiler output...",
  "pdf_path": null
}
```

**Error codes:** `INVALID_DOCUMENT` (missing/empty/non-string path, or not a
`.tex`), `DOCUMENT_NOT_FOUND`, `MIKTEX_NOT_FOUND` (`pdflatex` and
`miktex-pdflatex` both absent from `PATH`), `COMPILATION_TIMEOUT` (300 s),
`MIKTEX_EXECUTION_FAILED` (could not spawn the process), `COMPILATION_FAILED`
(non-zero exit or no PDF produced).

The tool runs `pdflatex` **once**. Callers that need cross-references,
a table of contents, or a bibliography must run it again (and run `bibtex`
between passes) themselves.

### `latex_list_packages`

List the packages installed in the local MiKTeX distribution by running
`miktex packages list`. Takes no inputs.

**Result**

```json
// success
{ "success": true, "packages": ["article 2024.01", "geometry 5.9"] }

// failure
{
  "success": false,
  "error_code": "LIST_FAILED",
  "error": "MiKTeX exited with code 1.",
  "output": "...command output..."
}
```

**Error codes:** `MIKTEX_NOT_FOUND`, `LIST_TIMEOUT` (300 s),
`MIKTEX_EXECUTION_FAILED`, `LIST_FAILED`.

## Requirements

- [MiKTeX](https://miktex.org/download) installed with `pdflatex` /
  `miktex-pdflatex` and `miktex` on `PATH`.
- Python 3.11+ with `openjiuwen`.

Without MiKTeX, the tools return `MIKTEX_NOT_FOUND`; they do not attempt to
locate or install a distribution.

## Testing

Tests mock `shutil.which` and `subprocess.run`, so they run without MiKTeX.
They use the standard library `unittest` (no `pytest` dependency) and cover
input validation, every success and failure branch, the exact command lines,
and `stream()`.

From the repository root:

```bash
# Windows
.venv/Scripts/python.exe -m unittest discover -s tests -p "test_*.py" -v

# macOS / Linux
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

To run a single test class:

```bash
.venv/Scripts/python.exe -m unittest tests.test_latex_tools.LatexCompileToolTests -v
```

## Adding a tool

1. Create `tools/<name>_tool.py` with a `Tool` subclass and a `ToolCard`
   describing its `name`, `id`, and `input_params` JSON schema.
2. Implement `async def invoke(self, inputs, **kwargs)` returning a JSON-serializable
   dict, plus `async def stream(...)` that yields the single result.
3. Return `{"success": False, "error_code": ..., "error": ...}` for expected
   failures rather than raising.
4. Add tests under `tests/` at the repository root.
