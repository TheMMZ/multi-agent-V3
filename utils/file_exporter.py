"""
File Exporter — writes generated code from state to disk.
==========================================================
Creates a structured project folder under `output/<project_name>/`
with separate directories for frontend, backend, and deployment files.
"""

import os
import re
import shutil
from typing import Dict, List, Tuple

# Base output directory (relative to project root)
OUTPUT_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")


def _slugify(text: str, max_len: int = 40) -> str:
    """Turn a user prompt into a safe directory name."""
    slug = text.lower().strip()
    slug = re.sub(r"[^a-z0-9\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug[:max_len] or "project"


def _extract_code_blocks(text: str) -> List[Tuple[str, str]]:
    """
    Extract fenced code blocks with optional filenames from LLM output.
    Returns [(filename_or_lang, code), ...].
    
    Handles patterns like:
      ```java  or  ```Application.java  or  **Application.java**\n```java
    """
    blocks = []
    # Pattern: ```<label>\n<code>\n```
    pattern = re.compile(r"```(\S*)\s*\n(.*?)```", re.DOTALL)
    for match in pattern.finditer(text):
        label = match.group(1).strip()
        code = match.group(2).strip()
        if code:
            blocks.append((label, code))

    return blocks


def _write_file(path: str, content: str) -> None:
    """Write content to a file, creating parent dirs as needed."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def export_project(
    user_prompt: str,
    frontend_code: Dict[str, str],
    backend_code: Dict[str, str],
    deployment_files: Dict[str, str],
    architecture_specs: str = "",
) -> str:
    """
    Export all generated artefacts to disk.

    Returns the absolute path of the project output directory.
    """
    project_name = _slugify(user_prompt)
    project_dir = os.path.join(OUTPUT_ROOT, project_name)

    # Clean previous run
    if os.path.exists(project_dir):
        shutil.rmtree(project_dir)
    os.makedirs(project_dir, exist_ok=True)

    # ── Frontend files ─────────────────────────────────────────────────
    frontend_dir = os.path.join(project_dir, "frontend")
    for filename, content in frontend_code.items():
        # If the content contains code blocks, try to extract proper files
        blocks = _extract_code_blocks(content)
        if blocks:
            for label, code in blocks:
                fname = label if "." in label else filename
                _write_file(os.path.join(frontend_dir, fname), code)
        else:
            _write_file(os.path.join(frontend_dir, filename), content)

    # ── Backend files ──────────────────────────────────────────────────
    backend_dir = os.path.join(project_dir, "backend")
    for filename, content in backend_code.items():
        blocks = _extract_code_blocks(content)
        if blocks:
            for label, code in blocks:
                fname = label if "." in label else filename
                _write_file(os.path.join(backend_dir, fname), code)
        else:
            _write_file(os.path.join(backend_dir, filename), content)

    # ── Deployment files ───────────────────────────────────────────────
    for filename, content in deployment_files.items():
        blocks = _extract_code_blocks(content)
        if blocks:
            for label, code in blocks:
                fname = label if "." in label else filename
                _write_file(os.path.join(project_dir, fname), code)
        else:
            _write_file(os.path.join(project_dir, filename), content)

    # ── Architecture specs (for reference) ─────────────────────────────
    if architecture_specs:
        _write_file(os.path.join(project_dir, "ARCHITECTURE.md"), architecture_specs)

    return project_dir


def get_file_tree(directory: str, prefix: str = "") -> str:
    """
    Generate a text-based file tree string for display.
    Example output:
        📂 project-name/
        ├── 📂 frontend/
        │   └── 📄 main.ts
        ├── 📂 backend/
        │   └── 📄 Application.java
        ├── 📄 docker-compose.yml
        └── 📄 ARCHITECTURE.md
    """
    if not os.path.isdir(directory):
        return "(directory not found)"

    lines = []
    entries = sorted(os.listdir(directory))

    for i, entry in enumerate(entries):
        path = os.path.join(directory, entry)
        is_last = i == len(entries) - 1
        connector = "└── " if is_last else "├── "
        child_prefix = prefix + ("    " if is_last else "│   ")

        if os.path.isdir(path):
            lines.append(f"{prefix}{connector}📂 {entry}/")
            lines.append(get_file_tree(path, child_prefix))
        else:
            size_kb = os.path.getsize(path) / 1024
            lines.append(f"{prefix}{connector}📄 {entry} ({size_kb:.1f} KB)")

    return "\n".join(line for line in lines if line)
