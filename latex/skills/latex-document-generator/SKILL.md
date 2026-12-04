---
name: latex-document-generator
description: Create LaTeX documents from scratch, fill in an existing template, build BibTeX bibliographies, add charts/figures/images, and compile .tex files into PDF with the latex_compile tool. Use for any request to author, populate, illustrate, cite, or build a LaTeX/PDF document.
---

# LaTeX Document Generator

Produce a working `.tex` document (and its PDF) from a user's request. Work
in this order, and only skip a step when the request clearly does not need it.

1. Establish the brief.
2. Set up a self-contained project directory.
3. Write or fill in the `.tex` content.
4. Add the bibliography (BibTeX) if the document cites anything.
5. Add figures, charts, and images.
6. Compile to PDF with `latex_compile`.
7. Verify the output and report the paths.

The plugin provides three tools: `latex_compile` compiles a `.tex` document
to PDF, `bibtex_compile` runs BibTeX to build a document's `.bbl`
bibliography, and `latex_list_packages` lists the packages available in the
local MiKTeX installation. Figures and charts are produced with your own
plotting/shell tools (step 5).

Do not claim the document is finished until `latex_compile` reports
`success: true` and you have confirmed the returned `pdf_path` exists.

## 1. Establish the brief

Collect what you need before writing, but do not stall on reasonable
defaults:

- **Mode**: from scratch, or fill in a template the user supplied.
- **Document type / audience**: article, report, letter, CV, thesis, etc.
- **Content**: required sections, data, and any source material.
- **Citations**: whether a bibliography is needed, and the real sources.
- **Figures**: images the user provided, and any charts to generate.
- **Output location**: where the project directory and final PDF should live.
- **Template**: its path and any placeholder conventions.

If a detail is missing and no safe default exists, ask. Never invent facts,
numbers, sources, or citation keys.

## 2. Project layout

Create one dedicated directory and keep all build inputs together:

```text
project/
├── main.tex          # entry point with \documentclass
├── refs.bib          # BibTeX database (if used)
├── figures/          # images and generated charts
└── sections/         # optional \input files
```

Rules:

- `latex_compile` runs `pdflatex` with the working directory set to the
  `.tex` file's parent. Relative paths such as `figures/plot.pdf` or
  `refs.bib` therefore resolve against the directory of the main `.tex`.
- Always pass the **absolute path** of the main `.tex` to the tool; relative
  paths are resolved against the tool's own process directory, not the
  document's.
- Copy a user-provided template into the project directory before editing.
  Never overwrite the original template or the user's source files.
- Keep one `.tex` file that contains `\documentclass` and
  `\begin{document}`. If you split content into `sections/`, pull it in with
  `\input{sections/name}` (no extension).

## 3. Write the content

### From scratch

Use a minimal, widely available preamble and add packages only when used:

```latex
\documentclass[11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{amsmath,amssymb}
\usepackage{hyperref}

\title{...}
\author{...}
\date{\today}

\begin{document}
\maketitle
...
\end{document}
```

- Put a `\section{...}`/`\subsection{...}` heading before each part; do not
  number headings yourself.
- Escape LaTeX special characters in prose: `\& \% \$ \# \_ \{ \}`, and
  `\textbackslash{}` / `\textasciitilde{}` / `\textasciicircum{}` where
  needed. Do not escape characters that are part of real markup.
- Use `~` (non-breaking space) before `\cite` and `\ref`.
- Keep the preamble packages, document class, and engine consistent with the
  content. If a package is unavailable at compile time, see step 6 — you must
  ask the user before installing anything.

### Package availability

Only use packages that are already installed unless the user explicitly
agrees to install more. Never install a package on your own initiative. If
content needs a package that is missing, follow step 6: ask the user first,
and if they decline, list what is available with `latex_list_packages` and
write the document using only those packages.

### Filling in a template

- Read the template in full before editing it. Identify the class, required
  packages, and the placeholder convention (e.g. `{{TITLE}}`, `\TITLE{}`,
  `\newcommand{\authorname}{...}`, comments, or sample text to replace).
- Preserve the template's class, style files, macros, and structural
  commands. Replace only the placeholders/sample content with the user's
  information.
- If a `.sty`, `.cls`, `.bst`, or image asset sits next to the template,
  copy it into the project directory and keep the relative paths intact.
- Do not leave any placeholder unresolved. Search the final file for the
  template's placeholder pattern before compiling.

## 4. Bibliography with BibTeX

Use BibTeX when the document cites sources.

1. Write a `refs.bib` database with one entry per real source. Choose stable,
   lowercase, author-year style keys (e.g. `smith2023graph`):

   ```bibtex
   @article{smith2023graph,
     author  = {Smith, Jane and Doe, John},
     title   = {A Graph Method},
     journal = {Journal of Examples},
     year    = {2023},
     volume  = {12},
     number  = {3},
     pages   = {45--67},
     doi     = {10.1000/example},
   }
   ```

2. In the preamble of `main.tex` add the citation package if the template
   does not already provide one (e.g. `\usepackage{natbib}` or
   `\usepackage{cite}`), and at the end of the document add:

   ```latex
   \bibliographystyle{plain}
   \bibliography{refs}
   ```

   Use the style the template specifies; otherwise prefer `plain`, `unsrt`,
   or `abbrv`, which need no extra package. `plainnat`/`apalike` require
   `natbib`.

3. Cite only keys that exist in `refs.bib`, with `\cite{key}` (or
   `\citep`/`\citet` when `natbib` is loaded). Never invent a key or a
   source.

4. Build the bibliography with the `bibtex_compile` tool. `latex_compile`
   runs `pdflatex` only, so BibTeX has to run between compiles:

   ```text
   latex_compile(main.tex)                  # pass 1: writes main.aux
   bibtex_compile(document=main.tex)        # reads main.aux, writes main.bbl
   latex_compile(main.tex)                  # pass 2: includes the bibliography
   latex_compile(main.tex)                  # pass 3: resolves citations/cross-refs
   ```

   Pass `bibtex_compile` the **main `.tex` file** (the one that declares
   `\bibliography{...}`), not the `.bib` file. It runs `bibtex` on the
   document's job name and returns `bbl_path`, the generated `.bbl`. It must
   run after the first `latex_compile`, which writes the `.aux` file BibTeX
   reads. If the `.aux` is missing it returns `AUX_NOT_FOUND`; if `bibtex`
   is not installed it returns `MIKTEX_NOT_FOUND`.

5. If BibTeX is unavailable (`bibtex_compile` returns `MIKTEX_NOT_FOUND`),
   fall back to a self-contained bibliography that needs no extra pass:

   ```latex
   \begin{thebibliography}{9}
   \bibitem{smith2023graph} J. Smith and J. Doe.
     \newblock A Graph Method.
     \newblock \emph{Journal of Examples}, 12(3):45--67, 2023.
   \end{thebibliography}
   ```

   Report the fallback to the user.

## 5. Figures, charts, and images

### User-provided images

- Copy each image into `figures/` and reference it with a relative path.
- Ensure `\usepackage{graphicx}` is loaded.

### Agent-generated charts

- Choose whatever method fits the data and the environment (e.g. matplotlib
  saved to PDF/PNG, gnuplot, or TikZ/pgfplots). Prefer vector PDF for plots.
- Write the plotting code to a file in the project (e.g.
  `figures/make_plot.py`) and run it with your shell tool, so the chart is
  reproducible. Save the output under `figures/`.
- Plot only real data from the request or source material. Never fabricate
  values, axes, or trends to fill a chart.
- Load the data at run time; do not hardcode results that are available in a
  file.

### Including a figure

```latex
\begin{figure}[htbp]
  \centering
  \includegraphics[width=0.8\linewidth]{figures/plot.pdf}
  \caption{What the figure actually shows.}
  \label{fig:plot}
\end{figure}
```

- Give every figure a descriptive `\caption` and a stable `\label`, and
  reference it in the prose with `Figure~\ref{fig:plot}`.
- If using TikZ/pgfplots, load the required packages and expect longer
  compile times; keep diagrams modest.

## 6. Compile with `latex_compile`

Call the `latex_compile` tool with the absolute path to the main `.tex`:

```json
{ "document": "/abs/path/to/project/main.tex" }
```

- Run `pdflatex` at least **twice** whenever the document uses `\ref`,
  `\cite`, `\tableofcontents`, or a bibliography, so cross-references and
  page numbers resolve.
- **Always ask before installing packages.** If a compile fails because a
  package is missing, stop and ask the user whether you may install it. Only
  after the user agrees, retry with `"install_missing_packages": true`. Do
  not attempt to locate, install, or hardcode a path to a TeX distribution
  yourself.
- If the user declines installation, call the `latex_list_packages` tool to
  list the packages already available in the environment, then revise the
  document to use only those packages (or a plain LaTeX equivalent). Do not
  retry with the install flag and do not keep asking for the same package.
- Inspect the returned fields:
  - `success: true` → use `pdf_path` as the deliverable.
  - `success: false` → read `error` and `output`, fix the reported problem,
    then compile again. Error codes include `INVALID_DOCUMENT`,
    `DOCUMENT_NOT_FOUND`, `MIKTEX_NOT_FOUND`, `COMPILATION_TIMEOUT`,
    `MIKTEX_EXECUTION_FAILED`, and `COMPILATION_FAILED`.
- If `MIKTEX_NOT_FOUND` is returned, stop retrying: LaTeX is not installed
  in the environment. Report this and hand over the assembled `.tex` files
  as the deliverable. Do not try to work around it by editing tracked files
  or installing a distribution.
- Make the smallest fix that addresses the compiler's own `! <error>`
  message: unescaped special characters, an unclosed environment, a missing
  package, a malformed table/figure, or an undefined command. Do not rewrite
  prose or delete content to force a build.
- Limit the fix-and-recompile loop to about four attempts. If it still
  fails, stop and report the exact error and the file/line it points to
  instead of claiming success.

## 7. Verify and report

Before finishing:

- Confirm `latex_compile` returned `success: true` and the `pdf_path` file
  exists; open it if you can.
- If the document cites sources, confirm `bibtex_compile` returned
  `success: true` and the returned `bbl_path` file exists.
- Confirm no unresolved placeholders, `??` references, or `[?]` citations
  remain in the output.
- Confirm every `\cite` key exists in `refs.bib` and every `\ref` has a
  matching `\label`.
- Confirm every `\includegraphics` path resolves.

Report the absolute paths of the main `.tex`, the `.bib` file (if any), the
`figures/` directory, and the compiled PDF. If anything was skipped or fell
back (for example an embedded `thebibliography` because BibTeX was
unavailable), say so explicitly.
