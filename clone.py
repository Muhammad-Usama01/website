"""
clone.py — Website frontend cloning engine
Fetches HTML, parses assets, downloads them, rewrites paths.
"""

import os
import re
import requests
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from typing import Callable, Optional

from utils import (
    ensure_dir, resolve_url, url_to_local_filename,
    sanitize_filename, write_text_file
)

# ─── Default HTTP headers to mimic a real browser ───
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

TIMEOUT = 15  # seconds per request


class WebsiteCloner:
    """
    Clones the frontend of a website at `url` into `output_dir`.

    Folder structure produced:
        output_dir/
            index.html
            assets/
                css/
                js/
                images/
    """

    def __init__(
        self,
        url: str,
        output_dir: str,
        progress_callback: Optional[Callable[[str], None]] = None,
    ):
        self.url = url.rstrip("/")
        self.output_dir = output_dir
        self.log = progress_callback or print

        # Sub-directories
        self.css_dir    = ensure_dir(os.path.join(output_dir, "assets", "css"))
        self.js_dir     = ensure_dir(os.path.join(output_dir, "assets", "js"))
        self.img_dir    = ensure_dir(os.path.join(output_dir, "assets", "images"))

        # Track downloaded URLs to avoid duplicates
        self._downloaded: set[str] = set()

        # Base domain (for filtering same-origin assets)
        parsed = urlparse(url)
        self.base_domain = f"{parsed.scheme}://{parsed.netloc}"

    # ─────────────────────────────────────────
    #  Public entry point
    # ─────────────────────────────────────────

    def clone(self) -> str:
        """Run the full clone. Returns path to index.html."""
        self.log(f"📡  Fetching  {self.url} …")
        html = self._fetch_text(self.url)
        if html is None:
            raise ConnectionError(f"Could not fetch page: {self.url}")

        self.log("🔍  Parsing HTML …")
        soup = BeautifulSoup(html, "lxml")

        self.log("🎨  Downloading CSS …")
        self._process_css_links(soup)

        self.log("⚙️   Downloading JS …")
        self._process_js_links(soup)

        self.log("🖼️   Downloading images …")
        self._process_images(soup)

        self.log("🔗  Rewriting inline styles & srcsets …")
        self._rewrite_inline_styles(soup)
        self._rewrite_srcsets(soup)

        self.log("💾  Saving index.html …")
        index_path = os.path.join(self.output_dir, "index.html")
        write_text_file(index_path, self._pretty_html(soup))

        self.log(f"✅  Clone complete → {self.output_dir}")
        return index_path

    # ─────────────────────────────────────────
    #  Asset processors
    # ─────────────────────────────────────────

    def _process_css_links(self, soup: BeautifulSoup) -> None:
        for tag in soup.find_all("link", rel=lambda r: r and "stylesheet" in r):
            href = tag.get("href", "")
            if not href or href.startswith("data:"):
                continue
            full_url = resolve_url(self.url, href)
            local = self._download_asset(full_url, self.css_dir)
            if local:
                tag["href"] = f"assets/css/{os.path.basename(local)}"

    def _process_js_links(self, soup: BeautifulSoup) -> None:
        for tag in soup.find_all("script", src=True):
            src = tag.get("src", "")
            if not src or src.startswith("data:"):
                continue
            full_url = resolve_url(self.url, src)
            local = self._download_asset(full_url, self.js_dir)
            if local:
                tag["src"] = f"assets/js/{os.path.basename(local)}"

    def _process_images(self, soup: BeautifulSoup) -> None:
        for tag in soup.find_all(["img", "source"]):
            src = tag.get("src") or tag.get("data-src", "")
            if not src or src.startswith("data:"):
                continue
            full_url = resolve_url(self.url, src)
            local = self._download_asset(full_url, self.img_dir)
            if local:
                attr = "src" if tag.name == "img" else "src"
                tag[attr] = f"assets/images/{os.path.basename(local)}"

    def _rewrite_inline_styles(self, soup: BeautifulSoup) -> None:
        """Handle background-image: url(...) in style attributes."""
        url_pattern = re.compile(r'url\(["\']?([^)"\']+)["\']?\)')
        for tag in soup.find_all(style=True):
            style = tag["style"]
            def replacer(m):
                asset_url = m.group(1)
                if asset_url.startswith("data:"):
                    return m.group(0)
                full = resolve_url(self.url, asset_url)
                local = self._download_asset(full, self.img_dir)
                if local:
                    return f"url('assets/images/{os.path.basename(local)}')"
                return m.group(0)
            tag["style"] = url_pattern.sub(replacer, style)

    def _rewrite_srcsets(self, soup: BeautifulSoup) -> None:
        """Handle srcset attributes with multiple URLs."""
        for tag in soup.find_all(srcset=True):
            srcset = tag["srcset"]
            parts = []
            for part in srcset.split(","):
                part = part.strip()
                if not part:
                    continue
                tokens = part.split()
                asset_url = tokens[0]
                descriptor = tokens[1] if len(tokens) > 1 else ""
                full = resolve_url(self.url, asset_url)
                local = self._download_asset(full, self.img_dir)
                if local:
                    new_url = f"assets/images/{os.path.basename(local)}"
                else:
                    new_url = asset_url
                parts.append(f"{new_url} {descriptor}".strip())
            tag["srcset"] = ", ".join(parts)

    # ─────────────────────────────────────────
    #  Download helpers
    # ─────────────────────────────────────────

    def _download_asset(self, url: str, dest_dir: str) -> Optional[str]:
        """
        Download `url` into `dest_dir`.
        Skips if already downloaded or if URL is from a different domain
        (CDNs are still allowed — we download everything).
        Returns local file path or None on failure.
        """
        if url in self._downloaded:
            # Return the previously saved path
            filename = url_to_local_filename(url)
            return os.path.join(dest_dir, filename)

        self._downloaded.add(url)

        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True)
            resp.raise_for_status()
        except Exception as exc:
            self.log(f"  ⚠️  Skip  {url[:60]}  ({exc})")
            return None

        filename = url_to_local_filename(url)
        dest_path = os.path.join(dest_dir, filename)

        with open(dest_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        self.log(f"  ↓  {filename}")
        return dest_path

    def _fetch_text(self, url: str) -> Optional[str]:
        """Fetch URL and return text content, or None on failure."""
        try:
            resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.text
        except Exception as exc:
            self.log(f"❌  Fetch error: {exc}")
            return None

    @staticmethod
    def _pretty_html(soup: BeautifulSoup) -> str:
        """Return prettified HTML string."""
        return soup.prettify()
