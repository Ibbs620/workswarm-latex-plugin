from __future__ import annotations

import asyncio
import shutil
import subprocess
from typing import Any

from openjiuwen.core.foundation.tool import Tool, ToolCard

class LatexListPackagesTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                name="latex_list_packages",
                id="latex_list_packages",
                description="List all installed LaTeX packages and their versions.",
                input_params={
                    "type": "object",
                    "properties": {},
                },
            )
        )

    async def invoke(self, inputs: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        """List all installed LaTeX packages and their versions, returning the information in a structured format."""

        executable = shutil.which("miktex")
        if executable is None:
            return {
                "success": False,
                "error_code": "MIKTEX_NOT_FOUND",
                "error": "MiKTeX was not found. Install MiKTeX and ensure miktex is on PATH.",
            }

        command = [
            executable,
            "packages",
            "list",
        ]

        try:
            result = await asyncio.to_thread(
                subprocess.run,
                command,
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error_code": "LIST_TIMEOUT",
                "error": "MiKTeX timed out after 300 seconds",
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

        if result.returncode != 0:
            error = output or f"MiKTeX exited with code {result.returncode}."
            return {
                "success": False,
                "error_code": "LIST_FAILED",
                "error": error,
                "output": output,
            }

        return {
            "success": True,
            "packages": output.splitlines(),
        }
    
    async def stream(self, inputs: dict[str, Any], **kwargs: Any):
        """Yield the single result of invoke."""
        yield await self.invoke(inputs, **kwargs)