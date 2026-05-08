"""
utils.py — Shared utility functions for AI Website Builder & Cloner
"""

import os
import re
import shutil
import webbrowser
from urllib.parse import urlparse, urljoin


# ─────────────────────────────────────────────
#  Path Helpers
# ─────────────────────────────────────────────

def sanitize_filename(name: str) -> str:
    """Remove unsafe characters from a filename."""
    return re.sub(r'[^a-zA-Z0-9_\-.]', '_', name)


def ensure_dir(path: str) -> str:
    """Create directory if it doesn't exist; return the path."""
    os.makedirs(path, exist_ok=True)
    return path


def get_output_base() -> str:
    """Return the base output directory (Desktop or home folder)."""
    home = os.path.expanduser("~")
    desktop = os.path.join(home, "Desktop")
    return desktop if os.path.isdir(desktop) else home


def open_in_browser(html_path: str) -> None:
    """Open an HTML file in the default browser."""
    webbrowser.open(f"file://{os.path.abspath(html_path)}")


def open_folder(path: str) -> None:
    """Open a folder in the OS file manager."""
    import subprocess, sys
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ─────────────────────────────────────────────
#  URL Helpers
# ─────────────────────────────────────────────

def is_valid_url(url: str) -> bool:
    """Return True if the string is a valid HTTP/HTTPS URL."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def normalize_url(url: str) -> str:
    """Prepend https:// if the URL has no scheme."""
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


def resolve_url(base_url: str, href: str) -> str:
    """Resolve a (possibly relative) href against a base URL."""
    return urljoin(base_url, href)


def url_to_local_filename(url: str) -> str:
    """
    Convert a URL to a safe local filename.
    e.g. https://example.com/css/style.min.css → style.min.css
    """
    parsed = urlparse(url)
    filename = os.path.basename(parsed.path)
    if not filename or '.' not in filename:
        # Fallback: hash the URL
        filename = sanitize_filename(parsed.netloc + parsed.path) + ".bin"
    return sanitize_filename(filename)


# ─────────────────────────────────────────────
#  File Copy Helpers
# ─────────────────────────────────────────────

def copy_file_to(src: str, dest_folder: str) -> str:
    """Copy a file to dest_folder; return destination path."""
    ensure_dir(dest_folder)
    dest = os.path.join(dest_folder, os.path.basename(src))
    shutil.copy2(src, dest)
    return dest


def write_text_file(path: str, content: str, encoding: str = "utf-8") -> None:
    """Write a text file, creating parent dirs as needed."""
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding=encoding) as f:
        f.write(content)


def read_text_file(path: str, encoding: str = "utf-8") -> str:
    """Read and return text file contents."""
    with open(path, "r", encoding=encoding) as f:
        return f.read()
