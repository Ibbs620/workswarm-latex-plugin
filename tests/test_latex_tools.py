"""Tests for the LaTeX plugin tools.

Covers ``latex_compile_tool.py``, ``latex_list_packages_tool.py``, and
``bibtex_compile_tool.py``.

The tools shell out to MiKTeX/``pdflatex``. MiKTeX is not assumed to be
installed, so the subprocess boundary (``shutil.which`` and
``subprocess.run``) is mocked. This exercises every result branch without
needing a TeX distribution.

Run with the project venv::

    .venv/Scripts/python.exe -m unittest discover -s tests -v

The tests are plain ``unittest`` so no third-party test runner is required;
they are also discoverable by pytest if it is added later.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = Path(__file__).resolve().parent.parent / "latex" / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import bibtex_compile_tool as bibtex_mod  # noqa: E402
import latex_compile_tool as compile_mod  # noqa: E402
import latex_list_packages_tool as list_mod  # noqa: E402


def completed(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


def invoke(tool, inputs):
    return asyncio.run(tool.invoke(inputs))


def write_bbl_and_succeed(command, **kwargs):
    """Fake bibtex run: create the expected .bbl, then report success."""
    (Path(kwargs["cwd"]) / (command[-1] + ".bbl")).write_text("x", encoding="utf-8")
    return completed(0)


class ToolCardTests(unittest.TestCase):
    def test_compile_card_metadata(self):
        card = compile_mod.LatexCompileTool().card
        self.assertEqual(card.name, "latex_compile")
        self.assertEqual(card.id, "latex_compile")
        self.assertIn("document", card.input_params["properties"])
        self.assertEqual(card.input_params["required"], ["document"])

    def test_list_card_metadata(self):
        card = list_mod.LatexListPackagesTool().card
        self.assertEqual(card.name, "latex_list_packages")
        self.assertEqual(card.id, "latex_list_packages")
        self.assertIn("packages", card.description.lower())

    def test_bibtex_card_metadata(self):
        card = bibtex_mod.BibtexCompileTool().card
        self.assertEqual(card.name, "bibtex_compile")
        self.assertEqual(card.id, "bibtex_compile")
        self.assertIn("document", card.input_params["properties"])
        self.assertEqual(card.input_params["required"], ["document"])
        self.assertIn("bibtex", card.description.lower())


class LatexCompileToolTests(unittest.TestCase):
    def setUp(self):
        self.tool = compile_mod.LatexCompileTool()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _make_tex(self, name="doc.tex", content="\\documentclass{article}"):
        path = self.tmp / name
        path.write_text(content, encoding="utf-8")
        return path

    # --- input validation -------------------------------------------------

    def test_missing_document_is_invalid(self):
        result = invoke(self.tool, {})
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "INVALID_DOCUMENT")

    def test_empty_document_is_invalid(self):
        result = invoke(self.tool, {"document": "   "})
        self.assertEqual(result["error_code"], "INVALID_DOCUMENT")

    def test_non_string_document_is_invalid(self):
        result = invoke(self.tool, {"document": 123})
        self.assertEqual(result["error_code"], "INVALID_DOCUMENT")

    def test_non_tex_extension_is_invalid(self):
        result = invoke(self.tool, {"document": str(self.tmp / "doc.txt")})
        self.assertEqual(result["error_code"], "INVALID_DOCUMENT")
        self.assertIn(".tex", result["error"])

    def test_missing_file_is_not_found(self):
        result = invoke(self.tool, {"document": str(self.tmp / "missing.tex")})
        self.assertEqual(result["error_code"], "DOCUMENT_NOT_FOUND")

    def test_miktex_not_found(self):
        tex = self._make_tex()
        with mock.patch("shutil.which", return_value=None):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MIKTEX_NOT_FOUND")

    # --- success paths ----------------------------------------------------

    def test_successful_compile(self):
        tex = self._make_tex()
        captured = {}

        def fake_run(command, **kwargs):
            captured["command"] = command
            captured["cwd"] = kwargs.get("cwd")
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0, stdout="Output written on doc.pdf")

        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertTrue(result["success"])
        self.assertEqual(result["pdf_path"], str(tex.with_suffix(".pdf")))
        self.assertEqual(result["document"], str(tex))
        self.assertIn("Output written", result["output"])
        self.assertEqual(captured["command"][0], "/fake/pdflatex")
        self.assertIn("--halt-on-error", captured["command"])
        self.assertIn("--interaction=nonstopmode", captured["command"])
        self.assertIn("--disable-installer", captured["command"])
        self.assertNotIn("--enable-installer", captured["command"])
        self.assertEqual(captured["cwd"], str(tex.parent))

    def test_install_missing_packages_enables_installer(self):
        tex = self._make_tex()
        commands = []

        def fake_run(command, **kwargs):
            commands.append(command)
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0)

        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(
                self.tool,
                {"document": str(tex), "install_missing_packages": True},
            )

        self.assertTrue(result["success"])
        self.assertIn("--enable-installer", commands[0])
        self.assertNotIn("--disable-installer", commands[0])

    def test_non_boolean_install_flag_disables_installer(self):
        tex = self._make_tex()
        commands = []

        def fake_run(command, **kwargs):
            commands.append(command)
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0)

        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
            invoke(self.tool, {"document": str(tex), "install_missing_packages": "yes"})

        self.assertIn("--disable-installer", commands[0])

    def test_falls_back_to_miktex_pdflatex(self):
        tex = self._make_tex()

        def fake_which(name):
            return "/fake/miktex-pdflatex" if name == "miktex-pdflatex" else None

        def fake_run(command, **kwargs):
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0)

        with mock.patch("shutil.which", side_effect=fake_which), \
                mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertTrue(result["success"])

    def test_relative_document_path_is_resolved(self):
        tex = self._make_tex()

        def fake_run(command, **kwargs):
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0)

        original_cwd = Path.cwd()
        try:
            import os

            os.chdir(self.tmp)
            with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                    mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
                result = invoke(self.tool, {"document": "doc.tex"})
        finally:
            os.chdir(original_cwd)

        self.assertTrue(result["success"])
        self.assertEqual(result["document"], str(tex.resolve()))

    # --- failure paths ----------------------------------------------------

    def test_compilation_failure_returns_output(self):
        tex = self._make_tex()
        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(
                    compile_mod.subprocess,
                    "run",
                    return_value=completed(1, stdout="! Undefined control sequence."),
                ):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "COMPILATION_FAILED")
        self.assertIn("Undefined control sequence", result["error"])
        self.assertIn("Undefined control sequence", result["output"])
        self.assertIsNone(result["pdf_path"])

    def test_success_code_without_pdf_is_failure(self):
        tex = self._make_tex()
        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(compile_mod.subprocess, "run", return_value=completed(0)):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "COMPILATION_FAILED")

    def test_timeout(self):
        tex = self._make_tex()
        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(
                    compile_mod.subprocess,
                    "run",
                    side_effect=subprocess.TimeoutExpired(cmd="pdflatex", timeout=300),
                ):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "COMPILATION_TIMEOUT")

    def test_oserror(self):
        tex = self._make_tex()
        with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                mock.patch.object(
                    compile_mod.subprocess, "run", side_effect=OSError("boom")
                ):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MIKTEX_EXECUTION_FAILED")
        self.assertIn("boom", result["error"])

    # --- stream -----------------------------------------------------------

    def test_stream_yields_single_result(self):
        tex = self._make_tex()

        def fake_run(command, **kwargs):
            Path(command[-1]).with_suffix(".pdf").write_bytes(b"%PDF-1.4")
            return completed(0)

        async def collect():
            with mock.patch("shutil.which", return_value="/fake/pdflatex"), \
                    mock.patch.object(compile_mod.subprocess, "run", side_effect=fake_run):
                return [chunk async for chunk in self.tool.stream({"document": str(tex)})]

        chunks = asyncio.run(collect())
        self.assertEqual(len(chunks), 1)
        self.assertTrue(chunks[0]["success"])


class LatexListPackagesToolTests(unittest.TestCase):
    def setUp(self):
        self.tool = list_mod.LatexListPackagesTool()

    def test_miktex_not_found(self):
        with mock.patch("shutil.which", return_value=None):
            result = invoke(self.tool, {})
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MIKTEX_NOT_FOUND")

    def test_success_lists_packages(self):
        captured = {}

        def fake_run(command, **kwargs):
            captured["command"] = command
            return completed(0, stdout="article 2024.01\ngeometry 5.9\n")

        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(list_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(self.tool, {})

        self.assertTrue(result["success"])
        self.assertEqual(result["packages"], ["article 2024.01", "geometry 5.9"])
        self.assertEqual(captured["command"], ["/fake/miktex", "packages", "list"])

    def test_stderr_is_merged_into_output(self):
        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(
                    list_mod.subprocess,
                    "run",
                    return_value=completed(0, stdout="pkg-a", stderr="warning"),
                ):
            result = invoke(self.tool, {})

        self.assertTrue(result["success"])
        self.assertEqual(result["packages"], ["pkg-a", "warning"])

    def test_empty_output_is_success(self):
        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(list_mod.subprocess, "run", return_value=completed(0)):
            result = invoke(self.tool, {})

        self.assertTrue(result["success"])
        self.assertEqual(result["packages"], [])

    def test_nonzero_returncode_is_failure(self):
        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(
                    list_mod.subprocess,
                    "run",
                    return_value=completed(2, stdout="something went wrong"),
                ):
            result = invoke(self.tool, {})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "LIST_FAILED")
        self.assertIn("something went wrong", result["error"])
        self.assertNotIn("pdf_path", result)

    def test_timeout(self):
        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(
                    list_mod.subprocess,
                    "run",
                    side_effect=subprocess.TimeoutExpired(cmd="miktex", timeout=300),
                ):
            result = invoke(self.tool, {})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "LIST_TIMEOUT")

    def test_oserror(self):
        with mock.patch("shutil.which", return_value="/fake/miktex"), \
                mock.patch.object(list_mod.subprocess, "run", side_effect=OSError("nope")):
            result = invoke(self.tool, {})

        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "MIKTEX_EXECUTION_FAILED")
        self.assertIn("nope", result["error"])

    def test_stream_yields_single_result(self):
        async def collect():
            with mock.patch("shutil.which", return_value="/fake/miktex"), \
                    mock.patch.object(
                        list_mod.subprocess, "run", return_value=completed(0, stdout="a\nb")
                    ):
                return [chunk async for chunk in self.tool.stream({})]

        chunks = asyncio.run(collect())
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["packages"], ["a", "b"])


class BibtexCompileToolTests(unittest.TestCase):
    def setUp(self):
        self.tool = bibtex_mod.BibtexCompileTool()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _make_main(self, name="main.tex", with_aux=True):
        tex = self.tmp / name
        tex.write_text(
            "\\documentclass{article}\n\\begin{document}"
            "\\bibliography{refs}\\end{document}",
            encoding="utf-8",
        )
        if with_aux:
            tex.with_suffix(".aux").write_text(
                "\\citation{smith2023graph}\n\\bibdata{refs}\n", encoding="utf-8"
            )
        return tex

    # --- input validation -------------------------------------------------

    def test_missing_document_is_invalid(self):
        self.assertEqual(invoke(self.tool, {})["error_code"], "INVALID_DOCUMENT")

    def test_empty_document_is_invalid(self):
        self.assertEqual(
            invoke(self.tool, {"document": "   "})["error_code"], "INVALID_DOCUMENT"
        )

    def test_non_string_document_is_invalid(self):
        self.assertEqual(
            invoke(self.tool, {"document": 7})["error_code"], "INVALID_DOCUMENT"
        )

    def test_bib_file_is_rejected_with_guidance(self):
        bib = self.tmp / "refs.bib"
        bib.write_text("@article{smith2023graph, title={A Graph Method}}", encoding="utf-8")
        result = invoke(self.tool, {"document": str(bib)})
        self.assertEqual(result["error_code"], "INVALID_DOCUMENT")
        self.assertIn(".tex", result["error"])

    def test_missing_file_is_not_found(self):
        result = invoke(self.tool, {"document": str(self.tmp / "missing.tex")})
        self.assertEqual(result["error_code"], "DOCUMENT_NOT_FOUND")

    def test_missing_aux_is_reported_before_running_bibtex(self):
        tex = self._make_main(with_aux=False)
        with mock.patch.object(bibtex_mod.subprocess, "run") as run:
            result = invoke(self.tool, {"document": str(tex)})
        self.assertEqual(result["error_code"], "AUX_NOT_FOUND")
        run.assert_not_called()

    def test_bibtex_not_found(self):
        tex = self._make_main()
        with mock.patch("shutil.which", return_value=None):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertEqual(result["error_code"], "MIKTEX_NOT_FOUND")

    # --- success paths ----------------------------------------------------

    def test_successful_bibtex_run(self):
        tex = self._make_main()
        captured = {}

        def fake_run(command, **kwargs):
            captured["command"] = command
            captured["cwd"] = kwargs.get("cwd")
            (Path(kwargs["cwd"]) / (command[-1] + ".bbl")).write_text(
                "\\begin{thebibliography}{1}", encoding="utf-8"
            )
            return completed(0, stdout="This is BibTeX, Version 0.99e")

        with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                mock.patch.object(bibtex_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertTrue(result["success"])
        self.assertEqual(result["bbl_path"], str(tex.with_suffix(".bbl")))
        self.assertEqual(result["document"], str(tex))
        self.assertIn("BibTeX", result["output"])
        # BibTeX takes the job name, not the .tex path, and takes no pdflatex flags.
        self.assertEqual(captured["command"], ["/fake/bibtex", "main"])
        self.assertEqual(captured["cwd"], str(tex.parent))
        self.assertNotIn("--halt-on-error", captured["command"])
        self.assertNotIn("--interaction=nonstopmode", captured["command"])

    def test_falls_back_to_miktex_bibtex(self):
        tex = self._make_main()

        def fake_which(name):
            return "/fake/miktex-bibtex" if name == "miktex-bibtex" else None

        def fake_run(command, **kwargs):
            (Path(kwargs["cwd"]) / (command[-1] + ".bbl")).write_text("x", encoding="utf-8")
            return completed(0)

        with mock.patch("shutil.which", side_effect=fake_which), \
                mock.patch.object(bibtex_mod.subprocess, "run", side_effect=fake_run):
            result = invoke(self.tool, {"document": str(tex)})

        self.assertTrue(result["success"])

    def test_relative_document_path_is_resolved(self):
        tex = self._make_main()
        original_cwd = Path.cwd()
        try:
            import os

            os.chdir(self.tmp)
            with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                    mock.patch.object(
                        bibtex_mod.subprocess, "run", side_effect=write_bbl_and_succeed
                    ):
                result = invoke(self.tool, {"document": "main.tex"})
        finally:
            os.chdir(original_cwd)
        self.assertTrue(result["success"])
        self.assertEqual(result["document"], str(tex.resolve()))

    # --- failure paths ----------------------------------------------------

    def test_nonzero_returncode_is_failure(self):
        tex = self._make_main()
        with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                mock.patch.object(
                    bibtex_mod.subprocess,
                    "run",
                    return_value=completed(2, stdout="I couldn't open database file refs.bib"),
                ):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "COMPILATION_FAILED")
        self.assertIn("couldn't open database", result["error"])
        self.assertIsNone(result["bbl_path"])

    def test_success_code_without_bbl_is_failure(self):
        tex = self._make_main()
        with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                mock.patch.object(bibtex_mod.subprocess, "run", return_value=completed(0)):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertFalse(result["success"])
        self.assertEqual(result["error_code"], "COMPILATION_FAILED")

    def test_timeout(self):
        tex = self._make_main()
        with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                mock.patch.object(
                    bibtex_mod.subprocess,
                    "run",
                    side_effect=subprocess.TimeoutExpired(cmd="bibtex", timeout=300),
                ):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertEqual(result["error_code"], "COMPILATION_TIMEOUT")

    def test_oserror(self):
        tex = self._make_main()
        with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                mock.patch.object(bibtex_mod.subprocess, "run", side_effect=OSError("boom")):
            result = invoke(self.tool, {"document": str(tex)})
        self.assertEqual(result["error_code"], "BIBTEX_EXECUTION_FAILED")
        self.assertIn("boom", result["error"])

    def test_stream_yields_single_result(self):
        tex = self._make_main()

        async def collect():
            with mock.patch("shutil.which", return_value="/fake/bibtex"), \
                    mock.patch.object(
                        bibtex_mod.subprocess, "run", side_effect=write_bbl_and_succeed
                    ):
                return [chunk async for chunk in self.tool.stream({"document": str(tex)})]

        chunks = asyncio.run(collect())
        self.assertEqual(len(chunks), 1)
        self.assertTrue(chunks[0]["success"])


if __name__ == "__main__":
    unittest.main()
