"""
recorder.py — Website Video Recorder
Scrolls through every page of the generated website and records a smooth
MP4 video tour saved as  website_tour.mp4  inside the site's output folder.

Dependencies (auto-detected at runtime):
  • selenium  +  chromedriver  →  best quality (headless Chrome screenshots)
  • Pillow                     →  fallback (pure-Python screenshot stitching)
  • opencv-python              →  MP4 encoding (preferred)
  • Pillow alone               →  animated GIF fallback when cv2 unavailable

Install recommended deps:
    pip install selenium webdriver-manager opencv-python Pillow
"""

import os
import sys
import time
import tempfile
import shutil
from typing import Callable, Optional, List
from PIL import Image, ImageDraw, ImageFont
import io


# ─────────────────────────────────────────────────────────────────
#  Helper: try importing optional heavy libs
# ─────────────────────────────────────────────────────────────────

def _try_import(name):
    try:
        return __import__(name)
    except ImportError:
        return None


# ─────────────────────────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────────────────────────

VIDEO_WIDTH  = 1280
VIDEO_HEIGHT = 720
FPS          = 20          # frames per second in output video
SCROLL_STEP  = 80          # pixels to scroll per tick
SCROLL_PAUSE = 0.04        # seconds between scroll ticks
PAGE_PAUSE   = 1.5         # seconds pause at top & bottom of each page
TRANSITION_FRAMES = 12     # black frames between pages


# ─────────────────────────────────────────────────────────────────
#  Main Recorder Class
# ─────────────────────────────────────────────────────────────────

class WebsiteRecorder:
    """
    Records a full scrolling video tour of a generated website.

    Parameters
    ----------
    output_dir   : str  – root folder of the generated site
    pages        : list – HTML filenames relative to output_dir
                          e.g. ["index.html", "about.html", "gallery.html"]
    progress_callback : callable – receives log string messages
    """

    def __init__(
        self,
        output_dir: str,
        pages: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[str], None]] = None,
    ):
        self.output_dir = output_dir
        self.pages      = pages or ["index.html", "about.html", "gallery.html"]
        self.log        = progress_callback or print
        self._frames: List[Image.Image] = []
        self._temp_dir  = tempfile.mkdtemp(prefix="wsrec_")

    # ─────────────────────────────────────────────────────────────
    #  Public entry point
    # ─────────────────────────────────────────────────────────────

    def record(self) -> Optional[str]:
        """
        Run the recording. Returns path to output video/gif, or None on failure.
        """
        self.log("🎬  Starting website video recorder …")

        # Choose backend
        driver = self._try_selenium_driver()

        if driver:
            self.log("✅  Using Selenium (Chrome) for high-quality recording")
            try:
                self._capture_with_selenium(driver)
            finally:
                try:
                    driver.quit()
                except Exception:
                    pass
        else:
            self.log("⚠️  Selenium/Chrome not available — using Pillow renderer")
            self._capture_with_pillow_renderer()

        if not self._frames:
            self.log("❌  No frames captured — video skipped.")
            self._cleanup()
            return None

        self.log(f"🎞️   {len(self._frames)} frames captured — encoding video …")
        out_path = self._encode_video()
        self._cleanup()

        if out_path:
            self.log(f"✅  Video saved → {out_path}")
        return out_path

    # ─────────────────────────────────────────────────────────────
    #  Selenium capture (preferred)
    # ─────────────────────────────────────────────────────────────

    def _try_selenium_driver(self):
        """Return a configured headless Chrome driver, or None."""
        selenium = _try_import("selenium")
        if not selenium:
            return None
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options

            opts = Options()
            opts.add_argument("--headless=new")
            opts.add_argument(f"--window-size={VIDEO_WIDTH},{VIDEO_HEIGHT}")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-dev-shm-usage")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--hide-scrollbars")
            opts.add_argument("--force-device-scale-factor=1")

            # Try webdriver-manager first, then raw chromedriver
            try:
                from webdriver_manager.chrome import ChromeDriverManager
                from selenium.webdriver.chrome.service import Service
                driver = webdriver.Chrome(
                    service=Service(ChromeDriverManager().install()), options=opts
                )
            except Exception:
                driver = webdriver.Chrome(options=opts)

            driver.set_window_size(VIDEO_WIDTH, VIDEO_HEIGHT)
            return driver
        except Exception as e:
            self.log(f"  ℹ️  Chrome driver unavailable ({e}) — using fallback")
            return None

    def _capture_with_selenium(self, driver) -> None:
        """Scroll through each page and screenshot each step."""
        for page_name in self.pages:
            page_path = os.path.join(self.output_dir, page_name)
            if not os.path.isfile(page_path):
                self.log(f"  ⚠️  Page not found, skipping: {page_name}")
                continue

            file_url = f"file:///{page_path.replace(os.sep, '/')}"
            self.log(f"  📄  Recording: {page_name} …")

            driver.get(file_url)
            time.sleep(1.2)  # let JS + fonts load

            # Pause at top
            for _ in range(int(PAGE_PAUSE * FPS)):
                self._add_selenium_frame(driver)

            # Scroll down
            scroll_pos  = 0
            page_height = driver.execute_script("return document.body.scrollHeight")
            while scroll_pos < page_height - VIDEO_HEIGHT:
                driver.execute_script(f"window.scrollTo(0, {scroll_pos})")
                time.sleep(SCROLL_PAUSE)
                self._add_selenium_frame(driver)
                scroll_pos  += SCROLL_STEP
                page_height  = driver.execute_script("return document.body.scrollHeight")

            # Ensure we hit the very bottom
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(0.3)
            for _ in range(int(PAGE_PAUSE * FPS)):
                self._add_selenium_frame(driver)

            # Black transition between pages
            self._add_transition()

    def _add_selenium_frame(self, driver) -> None:
        """Take a PNG screenshot and append as a PIL Image frame."""
        try:
            png = driver.get_screenshot_as_png()
            img = Image.open(io.BytesIO(png)).convert("RGB")
            img = img.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.LANCZOS)
            self._frames.append(img)
        except Exception as e:
            self.log(f"  ⚠️  Frame capture error: {e}")

    # ─────────────────────────────────────────────────────────────
    #  Pure-Pillow fallback renderer
    # ─────────────────────────────────────────────────────────────

    def _capture_with_pillow_renderer(self) -> None:
        """
        Renders a simplified visual representation of each page using Pillow.
        Produces a clean, branded slideshow when no browser is available.
        """
        for page_name in self.pages:
            page_path = os.path.join(self.output_dir, page_name)
            page_title = os.path.splitext(page_name)[0].capitalize()
            self.log(f"  📄  Rendering: {page_name} …")

            # Build a full-page rendered image
            full_img = self._render_page_pillow(page_path, page_title)
            if full_img is None:
                continue

            fw, fh = full_img.size
            # Simulate scrolling through the full page
            scroll_pos = 0
            # Pause at top
            for _ in range(int(PAGE_PAUSE * FPS)):
                crop = full_img.crop((0, scroll_pos, fw, scroll_pos + VIDEO_HEIGHT))
                self._frames.append(crop.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.LANCZOS))

            while scroll_pos < fh - VIDEO_HEIGHT:
                crop = full_img.crop((0, scroll_pos, fw, scroll_pos + VIDEO_HEIGHT))
                self._frames.append(crop.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.LANCZOS))
                scroll_pos = min(scroll_pos + SCROLL_STEP, fh - VIDEO_HEIGHT)

            # Pause at bottom
            for _ in range(int(PAGE_PAUSE * FPS)):
                crop = full_img.crop((0, fh - VIDEO_HEIGHT, fw, fh))
                self._frames.append(crop.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.LANCZOS))

            self._add_transition()

    def _render_page_pillow(self, page_path: str, page_title: str) -> Optional[Image.Image]:
        """
        Parse the HTML and render a styled visual representation using Pillow.
        Extracts text content (headings, paragraphs, nav items) for display.
        """
        import re

        # Read HTML
        try:
            with open(page_path, "r", encoding="utf-8", errors="ignore") as f:
                html = f.read()
        except Exception as e:
            self.log(f"  ⚠️  Could not read {page_path}: {e}")
            return None

        # Try BeautifulSoup for better parsing
        bs4 = _try_import("bs4")
        sections = []
        primary_color = "#1A56DB"

        if bs4:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "lxml")

            # Extract colour theme from CSS variable if present
            style_tags = soup.find_all("style")
            for st in style_tags:
                m = re.search(r"--primary:\s*(#[0-9a-fA-F]{3,6})", st.string or "")
                if m:
                    primary_color = m.group(1)
                    break

            # Collect visible text blocks
            for tag in soup.find_all(["h1","h2","h3","h4","p","li"]):
                text = tag.get_text(" ", strip=True)
                if text and len(text) > 3:
                    level = tag.name
                    sections.append((level, text[:120]))
        else:
            # Regex fallback
            for m in re.finditer(r"<(h[1-4]|p)[^>]*>([^<]{4,120})<", html):
                sections.append((m.group(1), m.group(2).strip()))

        # Build a tall canvas
        PAD        = 48
        LINE_H     = 38
        canvas_h   = max(VIDEO_HEIGHT * 3, len(sections) * LINE_H + 300)
        canvas_w   = VIDEO_WIDTH

        # Parse hex colour
        def hex_to_rgb(h):
            h = h.lstrip("#")
            if len(h) == 3:
                h = "".join(c*2 for c in h)
            return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

        pc = hex_to_rgb(primary_color)
        bg_color   = (15, 23, 42)       # dark navy
        card_color = (30, 41, 59)
        text_white = (241, 245, 249)
        text_muted = (148, 163, 184)
        accent_rgb = pc

        img  = Image.new("RGB", (canvas_w, canvas_h), bg_color)
        draw = ImageDraw.Draw(img)

        # Try to get a font; fall back to default
        def get_font(size):
            try:
                return ImageFont.truetype("arial.ttf", size)
            except Exception:
                try:
                    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
                except Exception:
                    return ImageFont.load_default()

        font_h1    = get_font(42)
        font_h2    = get_font(28)
        font_h3    = get_font(22)
        font_body  = get_font(17)
        font_small = get_font(13)

        # Draw hero banner
        draw.rectangle([0, 0, canvas_w, 200], fill=(*accent_rgb, 255))
        # Overlay gradient strip
        for i in range(60):
            alpha = int(180 * (1 - i / 60))
            draw.rectangle([0, 140 + i, canvas_w, 141 + i], fill=(0, 0, 0))

        # Page title in hero
        draw.text((PAD, 60), page_title.upper(), font=font_h1, fill=text_white)
        draw.text((PAD, 115), "Generated by AI Website Builder · ServingSol",
                  font=font_small, fill=(200, 220, 255))

        # Navbar bar
        draw.rectangle([0, 200, canvas_w, 248], fill=card_color)
        nav_items = ["Home", "About", "Gallery", "Contact"]
        nx = PAD
        for ni in nav_items:
            draw.text((nx, 216), ni, font=font_body, fill=text_muted)
            nx += 140

        # Content area
        y = 280
        for tag, text in sections:
            if y + LINE_H > canvas_h - 60:
                break

            if tag == "h1":
                draw.rectangle([PAD - 12, y - 4, canvas_w - PAD, y + 46], fill=card_color)
                draw.rectangle([PAD - 12, y - 4, PAD - 6, y + 46], fill=accent_rgb)
                draw.text((PAD + 4, y + 4), text, font=font_h2, fill=text_white)
                y += 60
            elif tag in ("h2", "h3"):
                draw.text((PAD, y), text, font=font_h3, fill=(*accent_rgb,))
                draw.line([PAD, y + 28, PAD + 200, y + 28], fill=accent_rgb, width=2)
                y += 44
            elif tag == "h4":
                draw.text((PAD, y), text, font=font_body, fill=text_white)
                y += 34
            elif tag == "li":
                draw.ellipse([PAD, y + 8, PAD + 8, y + 16], fill=accent_rgb)
                draw.text((PAD + 16, y), text, font=font_body, fill=text_muted)
                y += 30
            else:
                # Wrap long paragraphs
                words  = text.split()
                line   = ""
                max_w  = canvas_w - PAD * 2
                for word in words:
                    test = (line + " " + word).strip()
                    bbox = draw.textbbox((0, 0), test, font=font_body)
                    if bbox[2] - bbox[0] > max_w and line:
                        draw.text((PAD, y), line, font=font_body, fill=text_muted)
                        y += LINE_H
                        line = word
                    else:
                        line = test
                if line:
                    draw.text((PAD, y), line, font=font_body, fill=text_muted)
                    y += LINE_H + 4

        # Footer strip
        footer_y = canvas_h - 60
        draw.rectangle([0, footer_y, canvas_w, canvas_h], fill=card_color)
        draw.text((PAD, footer_y + 18),
                  "AI Website Builder & Cloner  ·  Created by ServingSol",
                  font=font_small, fill=text_muted)

        return img

    # ─────────────────────────────────────────────────────────────
    #  Transition helper
    # ─────────────────────────────────────────────────────────────

    def _add_transition(self) -> None:
        """Add a smooth fade-to-black transition between pages."""
        if not self._frames:
            return
        last = self._frames[-1]
        # Fade out
        for i in range(TRANSITION_FRAMES):
            factor = 1 - (i / TRANSITION_FRAMES)
            faded = Image.blend(Image.new("RGB", last.size, (0, 0, 0)), last, factor)
            self._frames.append(faded)
        # Hold black
        black = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0))
        for _ in range(6):
            self._frames.append(black)

    # ─────────────────────────────────────────────────────────────
    #  Video encoding
    # ─────────────────────────────────────────────────────────────

    def _encode_video(self) -> Optional[str]:
        """Encode frames to MP4 (preferred) or animated GIF (fallback)."""
        cv2 = _try_import("cv2")

        if cv2:
            return self._encode_mp4(cv2)
        else:
            self.log("  ℹ️  opencv-python not installed — saving as animated GIF")
            return self._encode_gif()

    def _encode_mp4(self, cv2) -> Optional[str]:
        """Write MP4 using OpenCV."""
        import numpy as np
        out_path = os.path.join(self.output_dir, "website_tour.mp4")
        fourcc   = cv2.VideoWriter_fourcc(*"mp4v")
        writer   = cv2.VideoWriter(out_path, fourcc, FPS, (VIDEO_WIDTH, VIDEO_HEIGHT))

        if not writer.isOpened():
            self.log("  ⚠️  VideoWriter failed to open — trying AVI")
            out_path = os.path.join(self.output_dir, "website_tour.avi")
            fourcc   = cv2.VideoWriter_fourcc(*"XVID")
            writer   = cv2.VideoWriter(out_path, fourcc, FPS, (VIDEO_WIDTH, VIDEO_HEIGHT))

        total = len(self._frames)
        for idx, frame in enumerate(self._frames):
            arr = np.array(frame.convert("RGB"))
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            writer.write(bgr)
            if idx % 50 == 0:
                self.log(f"  🎞️  Encoding … {idx}/{total} frames")

        writer.release()
        size_mb = os.path.getsize(out_path) / (1024 * 1024)
        self.log(f"  📦  MP4 size: {size_mb:.1f} MB")
        return out_path

    def _encode_gif(self) -> Optional[str]:
        """Write animated GIF using Pillow."""
        out_path = os.path.join(self.output_dir, "website_tour.gif")
        # GIFs look better at lower resolution & fewer frames
        gif_w, gif_h = 960, 540
        duration_ms  = int(1000 / FPS)

        # Subsample to every 2nd frame to reduce file size
        frames_gif = [
            f.resize((gif_w, gif_h), Image.LANCZOS).convert("P", palette=Image.ADAPTIVE, colors=256)
            for f in self._frames[::2]
        ]

        if not frames_gif:
            return None

        frames_gif[0].save(
            out_path,
            save_all=True,
            append_images=frames_gif[1:],
            optimize=False,
            duration=duration_ms * 2,
            loop=0,
        )
        size_mb = os.path.getsize(out_path) / (1024 * 1024)
        self.log(f"  📦  GIF size: {size_mb:.1f} MB  ({len(frames_gif)} frames)")
        return out_path

    # ─────────────────────────────────────────────────────────────
    #  Cleanup
    # ─────────────────────────────────────────────────────────────

    def _cleanup(self) -> None:
        self._frames.clear()
        shutil.rmtree(self._temp_dir, ignore_errors=True)
