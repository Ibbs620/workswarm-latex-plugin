from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path
from typing import Any

from openjiuwen.core.foundation.tool import Tool, ToolCard


class BibtexCompileTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                name="bibtex_compile",
                id="bibtex_compile",
                description=(
                    "Run BibTeX on a LaTeX document to build its bibliography "
                    "(.bbl). Pass the main .tex file after latex_compile has "
                    "produced its .aux file."
                ),
                input_params={
                    "type": "object",
                    "properties": {
                        "document": {
                            "type": "string",
                            "description": (
                                "Path to the main .tex document (the file that "
                                "declares \\bibliography{...}). Its .aux file, "
                                "written by a previous latex_compile run, must "
                                "already exist."
                            ),
                        },
                    },
                    "required": ["document"],
                },
            )
        )

    async def invoke(self, inputs: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        """Run BibTeX for the given main document and return the generated .bbl path."""

        document = inputs.get("document")
        if not isinstance(document, str) or not document.strip():
            return {
                "success": False,
                "error_code": "INVALID_DOCUMENT",
                "error": "The 'document' parameter must be a non-empty path.",
            }

        source = Path(document).expanduser()
        if not source.is_absolute():
            source = source.resolve()

        if source.suffix.lower() != ".tex":
            return {
                "success": False,
                "error_code": "INVALID_DOCUMENT",
                "error": (
                    "The document must be the main .tex file (the one with "
                    "\\bibliography), not a .bib file."
                ),
            }
        if not source.is_file():
            return {
                "success": False,
                "error_code": "DOCUMENT_NOT_FOUND",
                "error": f"LaTeX document not found: {source}",
            }

        aux_path = source.with_suffix(".aux")
        if not aux_path.is_file():
            return {
                "success": False,
                "error_code": "AUX_NOT_FOUND",
                "error": (
                    f"Auxiliary file not found: {aux_path}. Run latex_compile on "
                    f"{source.name} first so BibTeX has an .aux file to read."
                ),
            }

        executable = shutil.which("bibtex") or shutil.which("miktex-bibtex")
        if executable is None:
            return {
                "success": False,
                "error_code": "MIKTEX_NOT_FOUND",
                "error": "MiKTeX was not found. Install MiKTeX and ensure bibtex is on PATH.",
            }

        # BibTeX takes the job name (main.aux -> main.bbl), not the .tex/.bib path.
        command = [executable, source.stem]

        try:
            result = await asyncio.to_thread(
                subprocess.run,
                command,
                cwd=str(source.parent),
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error_code": "COMPILATION_TIMEOUT",
                "error": f"BibTeX timed out after 300 seconds: {source}",
            }
        except OSError as exc:
            return {
                "success": False,
                "error_code": "BIBTEX_EXECUTION_FAILED",
                "error": f"Could not run BibTeX: {exc}",
            }

        output = "\n".join(
            part for part in (result.stdout or "", result.stderr or "") if part
        ).strip()
        bbl_path = source.with_suffix(".bbl")

        if result.returncode != 0 or not bbl_path.is_file():
            error = output or f"BibTeX exited with code {result.returncode}."
            return {
                "success": False,
                "error_code": "COMPILATION_FAILED",
                "error": error,
                "output": output,
                "bbl_path": None,
            }

        return {
            "success": True,
            "bbl_path": str(bbl_path),
            "document": str(source),
            "output": output,
        }

    async def stream(self, inputs: dict[str, Any], **kwargs: Any):
        """Yield the single result of invoke."""
        yield await self.invoke(inputs, **kwargs)
