from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path
from typing import Any

from openjiuwen.core.foundation.tool import Tool, ToolCard

class LatexCompileTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                name="latex_compile",
                id="latex_compile",
                description="Compile LaTeX code into PDF format.",
                
                input_params={
                    "type": "object",
                    "properties": {
                        "document": {
                            "type": "string",
                            "description": (
                                "Full path to the LaTeX document to be compiled. "
                                "The document should be a .tex file."
                            ),
                        },
                        "install_missing_packages": {
                            "type": "boolean",
                            "description": (
                                "If true, the tool will attempt to install any missing LaTeX packages "
                                "that are required for compilation."
                            ),
                        },
                    },
                    "required": ["document"],
                },

            )
        )

    async def invoke(self, inputs: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        """Compile the provided LaTeX document into PDF format, and return the path to the generated PDF file, or an error message if the compilation fails."""

        document = inputs.get("document")
        if not isinstance(document, str) or not document.strip():
            return {
                "success": False,
                "error_code": "INVALID_DOCUMENT",
                "error": "The 'document' parameter must be a non-empty path.",
            }

        source = Path(document).expanduser()
        if not source.is_absolute():
            source = (Path.cwd() / source).resolve()

        if source.suffix.lower() != ".tex":
            return {
                "success": False,
                "error_code": "INVALID_DOCUMENT",
                "error": "The document must be a .tex file.",
            }
        if not source.is_file():
            return {
                "success": False,
                "error_code": "DOCUMENT_NOT_FOUND",
                "error": f"LaTeX document not found: {source}",
            }

        executable = shutil.which("pdflatex") or shutil.which("miktex-pdflatex")
        if executable is None:
            return {
                "success": False,
                "error_code": "MIKTEX_NOT_FOUND",
                "error": "MiKTeX was not found. Install MiKTeX and ensure pdflatex is on PATH.",
            }

        install_missing = inputs.get("install_missing_packages", False) is True
        command = [
            executable,
            "--halt-on-error",
            "--interaction=nonstopmode",
            "--enable-installer" if install_missing else "--disable-installer",
            str(source),
        ]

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
                "error": f"LaTeX compilation timed out after 300 seconds: {source}",
            }
        except OSError as exc:
            return {
                "success": False,
                "error_code": "MIKTEX_EXECUTION_FAILED",
                "error": f"Could not run MiKTeX: {exc}",
            }

        output = "\n".join(
            part for part in (result.stdout or "", result.stderr or "") if part
        ).strip()
        pdf_path = source.with_suffix(".pdf")

        if result.returncode != 0 or not pdf_path.is_file():
            error = output or f"MiKTeX exited with code {result.returncode}."
            return {
                "success": False,
                "error_code": "COMPILATION_FAILED",
                "error": error,
                "output": output,
                "pdf_path": None,
            }

        return {
            "success": True,
            "pdf_path": str(pdf_path),
            "document": str(source),
            "output": output,
        }
    
    async def stream(self, inputs: dict[str, Any], **kwargs: Any):
        """Yield the single result of invoke."""
        yield await self.invoke(inputs, **kwargs)