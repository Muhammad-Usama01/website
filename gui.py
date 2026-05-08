"""
gui.py — Main GUI for AI Website Builder & Cloner
Built with CustomTkinter for a modern, polished look.
Created by ServingSol
"""

import os
import threading
import urllib.request
import urllib.parse
import urllib.error
import json
import shutil
import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image

from utils import (
    is_valid_url, normalize_url, get_output_base,
    ensure_dir, open_in_browser, open_folder, sanitize_filename
)


# ── Appearance ──────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ═══════════════════════════════════════════════════════
#  Colour palette constants
# ═══════════════════════════════════════════════════════
BG_DARK   = "#0f172a"
BG_CARD   = "#1e293b"
BG_INPUT  = "#273549"
ACCENT    = "#3b82f6"
ACCENT_HV = "#2563eb"
SUCCESS   = "#10b981"
DANGER    = "#ef4444"
WARNING   = "#f59e0b"
TEXT_PRI  = "#f1f5f9"
TEXT_SEC  = "#94a3b8"
BORDER    = "#334155"


# ═══════════════════════════════════════════════════════
#  Helper widgets
# ═══════════════════════════════════════════════════════

class SectionLabel(ctk.CTkLabel):
    def __init__(self, parent, text, **kw):
        super().__init__(
            parent, text=text,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=TEXT_SEC, **kw
        )


class StyledEntry(ctk.CTkEntry):
    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            fg_color=BG_INPUT, border_color=BORDER,
            text_color=TEXT_PRI, placeholder_text_color=TEXT_SEC,
            border_width=1, corner_radius=8,
            font=ctk.CTkFont(size=13), **kw
        )


class StyledTextbox(ctk.CTkTextbox):
    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            fg_color=BG_INPUT, border_color=BORDER,
            text_color=TEXT_PRI, border_width=1, corner_radius=8,
            font=ctk.CTkFont(size=13), **kw
        )


class PrimaryButton(ctk.CTkButton):
    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            fg_color=ACCENT, hover_color=ACCENT_HV,
            text_color="white", corner_radius=10,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=44, **kw
        )


class GhostButton(ctk.CTkButton):
    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            fg_color="transparent", hover_color=BG_INPUT,
            text_color=TEXT_SEC, border_color=BORDER, border_width=1,
            corner_radius=10, font=ctk.CTkFont(size=13), height=36, **kw
        )


class SuccessButton(ctk.CTkButton):
    def __init__(self, parent, **kw):
        super().__init__(
            parent,
            fg_color=SUCCESS, hover_color="#0a9268",
            text_color="white", corner_radius=10,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36, **kw
        )


# ═══════════════════════════════════════════════════════
#  Log Panel (shared across modes)
# ═══════════════════════════════════════════════════════

class LogPanel(ctk.CTkFrame):
    def __init__(self, parent, **kw):
        super().__init__(parent, fg_color=BG_CARD, corner_radius=12, **kw)
        ctk.CTkLabel(
            self, text="Activity Log",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_SEC
        ).pack(anchor="w", padx=14, pady=(10, 4))
        self.textbox = ctk.CTkTextbox(
            self, fg_color="#0a1628", text_color="#7dd3fc",
            font=ctk.CTkFont(family="Consolas", size=12),
            border_width=0, corner_radius=8, state="disabled", height=160
        )
        self.textbox.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def append(self, msg: str) -> None:
        self.textbox.configure(state="normal")
        self.textbox.insert("end", msg + "\n")
        self.textbox.see("end")
        self.textbox.configure(state="disabled")

    def clear(self) -> None:
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        self.textbox.configure(state="disabled")


# ═══════════════════════════════════════════════════════
#  GALLERY PANEL (reusable for the Create tab)
# ═══════════════════════════════════════════════════════

class GalleryPanel(ctk.CTkFrame):
    """
    Embeddable widget that lets users:
      1. Upload images from their device
      2. Auto-import up to 5 images from Google (via free Custom Search API or SerpAPI)
    """

    MAX_IMAGES = 5

    def __init__(self, parent, log_fn=None, **kw):
        super().__init__(parent, fg_color=BG_CARD, corner_radius=12, **kw)
        self.log = log_fn or print
        self.gallery_paths: list[str] = []   # final resolved local paths
        self._temp_dir = os.path.join(os.path.expanduser("~"), ".websitebuilder_temp_gallery")
        ensure_dir(self._temp_dir)
        self._build_ui()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            header, text="🖼️  Gallery Images",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=TEXT_PRI
        ).pack(side="left")

        ctk.CTkLabel(
            header, text=f"(up to {self.MAX_IMAGES} images)",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        ).pack(side="left", padx=(8, 0))

        # Buttons row
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(4, 4))

        GhostButton(
            btn_row, text="📁  Upload from Device", width=190,
            command=self._upload_from_device
        ).pack(side="left", padx=(0, 8))

        self.google_btn = GhostButton(
            btn_row, text="🔗  Import from Google Image Links", width=230,
            command=self._show_google_import
        )
        self.google_btn.pack(side="left")

        # ── Link-entry panel (hidden until button clicked) ──────────────
        self.google_frame = ctk.CTkFrame(self, fg_color=BG_INPUT, corner_radius=8)
        self.google_frame.pack(fill="x", padx=14, pady=(4, 4))
        self.google_frame.pack_forget()   # hidden by default

        # Header
        hdr = ctk.CTkFrame(self.google_frame, fg_color="transparent")
        hdr.pack(fill="x", padx=10, pady=(10, 4))
        ctk.CTkLabel(
            hdr,
            text="📋  Paste up to 5 Google image links  (right-click any image → Copy image address)",
            font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_PRI,
            wraplength=500, anchor="w", justify="left"
        ).pack(anchor="w")
        ctk.CTkLabel(
            hdr,
            text="Supports: .jpg  .jpeg  .png  .webp  .gif  .bmp  .tiff  .avif  and more",
            font=ctk.CTkFont(size=10), text_color=TEXT_SEC
        ).pack(anchor="w", pady=(2, 0))

        # 5 URL entry rows
        self._link_entries: list = []
        for i in range(5):
            row_f = ctk.CTkFrame(self.google_frame, fg_color="transparent")
            row_f.pack(fill="x", padx=10, pady=(2, 0))

            ctk.CTkLabel(
                row_f, text=f"{i+1}.", width=20,
                font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_SEC
            ).pack(side="left", padx=(0, 4))

            entry = StyledEntry(
                row_f,
                placeholder_text="https://images.google.com/… or any direct image URL"
            )
            entry.pack(side="left", fill="x", expand=True)

            # Per-row clear button
            ctk.CTkButton(
                row_f, text="✕", width=26, height=28,
                fg_color="transparent", hover_color=DANGER,
                text_color=TEXT_SEC, font=ctk.CTkFont(size=11),
                command=lambda e=entry: (e.delete(0, "end"))
            ).pack(side="left", padx=(4, 0))

            self._link_entries.append(entry)

        # Bottom action row
        action_row = ctk.CTkFrame(self.google_frame, fg_color="transparent")
        action_row.pack(fill="x", padx=10, pady=(8, 10))

        self._fetch_btn = SuccessButton(
            action_row, text="⬇  Fetch & Add All Images", width=200,
            command=self._fetch_links
        )
        self._fetch_btn.pack(side="left")

        GhostButton(
            action_row, text="Clear All", width=90,
            command=self._clear_all_links
        ).pack(side="left", padx=(10, 0))

        self._link_status = ctk.CTkLabel(
            action_row, text="",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        )
        self._link_status.pack(side="left", padx=(12, 0))

        # Image list display
        self.img_list_frame = ctk.CTkScrollableFrame(
            self, fg_color="transparent", height=100, corner_radius=0
        )
        self.img_list_frame.pack(fill="x", padx=14, pady=(4, 6))

        # Count label
        self.count_lbl = ctk.CTkLabel(
            self, text="0 images added",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        )
        self.count_lbl.pack(anchor="w", padx=14, pady=(0, 8))

    def _show_google_import(self):
        """Toggle the link-entry panel."""
        if self.google_frame.winfo_ismapped():
            self.google_frame.pack_forget()
        else:
            self.google_frame.pack(fill="x", padx=14, pady=(4, 4),
                                   before=self.img_list_frame)

    def _clear_all_links(self):
        for e in self._link_entries:
            e.delete(0, "end")
        self._link_status.configure(text="")

    def _fetch_links(self):
        """Collect non-empty URLs and download them in a background thread."""
        urls = [e.get().strip() for e in self._link_entries if e.get().strip()]
        if not urls:
            messagebox.showwarning(
                "No Links",
                "Please paste at least one image URL in the fields above.\n\n"
                "Tip: right-click any Google image → 'Copy image address'"
            )
            return

        remaining = self.MAX_IMAGES - len(self.gallery_paths)
        if remaining <= 0:
            messagebox.showwarning("Gallery Full", f"Maximum {self.MAX_IMAGES} images already added.")
            return

        urls = urls[:remaining]   # respect the cap

        self._fetch_btn.configure(state="disabled", text="⏳  Downloading…")
        self._link_status.configure(text=f"Fetching {len(urls)} image(s)…", text_color=TEXT_SEC)
        self.log(f"  🔗  Fetching {len(urls)} image link(s) …")

        threading.Thread(
            target=self._do_fetch_links,
            args=(urls,),
            daemon=True
        ).start()

    # Supported image MIME types we'll accept
    _IMG_MIMES = {
        "image/jpeg", "image/jpg", "image/png", "image/webp",
        "image/gif",  "image/bmp", "image/tiff", "image/avif",
        "image/svg+xml", "image/heic", "image/heif",
        "image/x-icon", "image/vnd.microsoft.icon",
    }
    # Extension map from content-type
    _MIME_EXT = {
        "image/jpeg":                  ".jpg",
        "image/jpg":                   ".jpg",
        "image/png":                   ".png",
        "image/webp":                  ".webp",
        "image/gif":                   ".gif",
        "image/bmp":                   ".bmp",
        "image/tiff":                  ".tiff",
        "image/avif":                  ".avif",
        "image/svg+xml":               ".svg",
        "image/heic":                  ".heic",
        "image/heif":                  ".heif",
        "image/x-icon":                ".ico",
        "image/vnd.microsoft.icon":    ".ico",
    }

    def _guess_ext_from_url(self, url: str) -> str:
        """Derive extension from the URL path, fallback to .jpg."""
        import urllib.parse, os
        path = urllib.parse.urlparse(url).path
        ext  = os.path.splitext(path)[1].lower()
        # Strip query strings that survived e.g. ".jpg?v=2"
        ext  = ext.split("?")[0].split("&")[0]
        allowed = {".jpg",".jpeg",".png",".webp",".gif",
                   ".bmp",".tiff",".tif",".avif",".svg",".ico",".heic",".heif"}
        return ext if ext in allowed else ".jpg"

    def _do_fetch_links(self, urls: list):
        """Background: download each URL, detect format, save to temp dir."""
        downloaded = []
        HEADERS = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            "Referer": "https://www.google.com/",
        }

        for i, url in enumerate(urls):
            try:
                self.log(f"  ↓  [{i+1}/{len(urls)}] {url[:70]}{'…' if len(url)>70 else ''}")

                req  = urllib.request.Request(url, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    content_type = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
                    raw          = resp.read()

                # Determine extension
                if content_type in self._MIME_EXT:
                    ext = self._MIME_EXT[content_type]
                else:
                    ext = self._guess_ext_from_url(url)

                fname = f"glink_{i+1}_{abs(hash(url)) % 99999}{ext}"
                dest  = os.path.join(self._temp_dir, fname)
                with open(dest, "wb") as f:
                    f.write(raw)

                size_kb = len(raw) // 1024
                self.log(f"  ✅  Saved as {fname}  ({size_kb} KB, {content_type or 'unknown type'})")
                downloaded.append(dest)

            except Exception as e:
                self.log(f"  ⚠️  Link {i+1} failed: {e}")

        self.after(0, self._finish_fetch_links, downloaded)

    def _finish_fetch_links(self, downloaded: list):
        added = 0
        for path in downloaded:
            if len(self.gallery_paths) < self.MAX_IMAGES and path not in self.gallery_paths:
                self.gallery_paths.append(path)
                added += 1

        self._refresh_list()
        self._fetch_btn.configure(state="normal", text="⬇  Fetch & Add All Images")

        if added:
            self._link_status.configure(
                text=f"✅  {added} image(s) added!", text_color=SUCCESS
            )
            self.log(f"  🎉  {added} image(s) fetched from links and added to gallery.")
        else:
            self._link_status.configure(text="⚠️  No images added.", text_color=WARNING)
            self.log("  ⚠️  No images could be fetched from the provided links.")

    def _upload_from_device(self):
        """Open a file dialog and add selected images to the gallery."""
        remaining = self.MAX_IMAGES - len(self.gallery_paths)
        if remaining <= 0:
            messagebox.showwarning("Gallery Full", f"Maximum {self.MAX_IMAGES} images already added.")
            return

        paths = filedialog.askopenfilenames(
            title=f"Select up to {remaining} images (any format)",
            filetypes=[
                ("All image formats",
                 "*.jpg *.jpeg *.jfif *.pjpeg *.pjp "
                 "*.png *.webp *.gif *.bmp *.tiff *.tif "
                 "*.ico *.heic *.heif *.avif *.svg "
                 "*.JPG *.JPEG *.PNG *.WEBP *.GIF *.BMP *.TIFF *.TIF "
                 "*.ICO *.HEIC *.HEIF *.AVIF *.SVG"),
                ("JPEG / JPG",    "*.jpg *.jpeg *.jfif *.pjpeg *.pjp *.JPG *.JPEG"),
                ("PNG",           "*.png *.PNG"),
                ("WebP",          "*.webp *.WEBP"),
                ("GIF",           "*.gif *.GIF"),
                ("BMP",           "*.bmp *.BMP"),
                ("TIFF",          "*.tiff *.tif *.TIFF *.TIF"),
                ("HEIC / HEIF",   "*.heic *.heif *.HEIC *.HEIF"),
                ("AVIF",          "*.avif *.AVIF"),
                ("SVG",           "*.svg *.SVG"),
                ("ICO",           "*.ico *.ICO"),
                ("All files",     "*.*"),
            ]
        )
        added = 0
        for path in paths:
            if len(self.gallery_paths) >= self.MAX_IMAGES:
                break
            if path not in self.gallery_paths:
                self.gallery_paths.append(path)
                added += 1

        if added:
            self._refresh_list()
            self.log(f"  🖼️  Added {added} gallery image(s) from device.")

    def _refresh_list(self):
        """Redraw the image list."""
        for w in self.img_list_frame.winfo_children():
            w.destroy()

        for i, path in enumerate(self.gallery_paths):
            row = ctk.CTkFrame(self.img_list_frame, fg_color=BG_INPUT, corner_radius=6)
            row.pack(fill="x", pady=2)

            ctk.CTkLabel(
                row,
                text=f"  {i+1}. {os.path.basename(path)}",
                font=ctk.CTkFont(size=11), text_color=TEXT_PRI,
                anchor="w"
            ).pack(side="left", fill="x", expand=True, padx=4, pady=4)

            idx = i
            ctk.CTkButton(
                row, text="✕", width=28, height=24,
                fg_color="transparent", hover_color=DANGER,
                text_color=TEXT_SEC, font=ctk.CTkFont(size=11),
                command=lambda ix=idx: self._remove_image(ix)
            ).pack(side="right", padx=4)

        self.count_lbl.configure(
            text=f"{len(self.gallery_paths)} / {self.MAX_IMAGES} images added",
            text_color=SUCCESS if self.gallery_paths else TEXT_SEC
        )

    def _remove_image(self, idx: int):
        if 0 <= idx < len(self.gallery_paths):
            removed = self.gallery_paths.pop(idx)
            self._refresh_list()
            self.log(f"  🗑️  Removed: {os.path.basename(removed)}")

    def get_paths(self) -> list:
        return list(self.gallery_paths)

    def clear_temp(self):
        """Remove downloaded temp files."""
        try:
            shutil.rmtree(self._temp_dir, ignore_errors=True)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════
#  CLONE TAB
# ═══════════════════════════════════════════════════════

class CloneTab(ctk.CTkFrame):
    def __init__(self, parent, log_panel: LogPanel, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self.log_panel  = log_panel
        self.result_path: str = ""
        self._build_ui()

    def _build_ui(self) -> None:
        card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=16)
        card.pack(fill="both", expand=True, padx=0, pady=0)

        ctk.CTkLabel(
            card, text="🌐  Clone a Website",
            font=ctk.CTkFont(size=20, weight="bold"), text_color=TEXT_PRI
        ).pack(anchor="w", padx=24, pady=(24, 4))
        ctk.CTkLabel(
            card, text="Paste any public URL — we'll download HTML, CSS, JS & images.",
            font=ctk.CTkFont(size=13), text_color=TEXT_SEC
        ).pack(anchor="w", padx=24, pady=(0, 20))

        SectionLabel(card, text="Website URL").pack(anchor="w", padx=24)
        self.url_entry = StyledEntry(card, placeholder_text="https://example.com", width=500)
        self.url_entry.pack(anchor="w", padx=24, pady=(4, 14), fill="x")

        SectionLabel(card, text="Output Folder  (optional — defaults to Desktop)").pack(anchor="w", padx=24)
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(4, 20))
        self.out_entry = StyledEntry(row, placeholder_text="Leave blank for Desktop/cloned_site")
        self.out_entry.pack(side="left", fill="x", expand=True)
        GhostButton(row, text="Browse", width=90, command=self._browse_out).pack(side="left", padx=(8, 0))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(padx=24, pady=(0, 20), anchor="w")
        self.clone_btn = PrimaryButton(btn_row, text="⬇  Clone Website", command=self._start_clone, width=200)
        self.clone_btn.pack(side="left")
        self.open_btn = GhostButton(btn_row, text="🌍 Open in Browser", command=self._open_browser, width=170)
        self.open_btn.pack(side="left", padx=(10, 0))
        self.open_btn.configure(state="disabled")
        self.folder_btn = GhostButton(btn_row, text="📁 Open Folder", command=self._open_folder_fn, width=140)
        self.folder_btn.pack(side="left", padx=(10, 0))
        self.folder_btn.configure(state="disabled")

        self.progress = ctk.CTkProgressBar(card, mode="indeterminate", height=4,
                                            fg_color=BORDER, progress_color=ACCENT)
        self.progress.pack(fill="x", padx=24, pady=(0, 4))
        self.progress.set(0)

        self.status_lbl = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=12), text_color=TEXT_SEC)
        self.status_lbl.pack(anchor="w", padx=24, pady=(0, 16))

    def _browse_out(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.out_entry.delete(0, "end")
            self.out_entry.insert(0, folder)

    def _start_clone(self) -> None:
        url = normalize_url(self.url_entry.get().strip())
        if not is_valid_url(url):
            messagebox.showerror("Invalid URL", "Please enter a valid http/https URL.")
            return

        out_base = self.out_entry.get().strip() or get_output_base()
        domain = url.split("//")[-1].split("/")[0].replace(".", "_")
        out_dir = ensure_dir(os.path.join(out_base, f"cloned_{domain}"))

        self.log_panel.clear()
        self.clone_btn.configure(state="disabled", text="Cloning…")
        self.progress.start()
        self._set_status("Cloning in progress…", TEXT_SEC)
        self.open_btn.configure(state="disabled")
        self.folder_btn.configure(state="disabled")
        self.result_path = ""

        threading.Thread(
            target=self._run_clone,
            args=(url, out_dir),
            daemon=True
        ).start()

    def _run_clone(self, url: str, out_dir: str) -> None:
        from clone import WebsiteCloner
        try:
            cloner = WebsiteCloner(url, out_dir, progress_callback=self.log_panel.append)
            index = cloner.clone()
            self.result_path = index
            self.after(0, self._clone_success, index)
        except Exception as exc:
            self.after(0, self._clone_error, str(exc))

    def _clone_success(self, index: str) -> None:
        self.progress.stop(); self.progress.set(1)
        self.clone_btn.configure(state="normal", text="⬇  Clone Website")
        self._set_status(f"✅  Saved to: {os.path.dirname(index)}", SUCCESS)
        self.open_btn.configure(state="normal")
        self.folder_btn.configure(state="normal")
        self.log_panel.append(f"\n🎉  Done! → {index}")

    def _clone_error(self, msg: str) -> None:
        self.progress.stop(); self.progress.set(0)
        self.clone_btn.configure(state="normal", text="⬇  Clone Website")
        self._set_status(f"❌  Error: {msg}", DANGER)
        self.log_panel.append(f"❌  Failed: {msg}")

    def _set_status(self, msg: str, color: str) -> None:
        self.status_lbl.configure(text=msg, text_color=color)

    def _open_browser(self) -> None:
        if self.result_path and os.path.isfile(self.result_path):
            open_in_browser(self.result_path)

    def _open_folder_fn(self) -> None:
        if self.result_path:
            open_folder(os.path.dirname(self.result_path))


# ═══════════════════════════════════════════════════════
#  CREATE TAB
# ═══════════════════════════════════════════════════════

class CreateTab(ctk.CTkFrame):
    def __init__(self, parent, log_panel: LogPanel, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self.log_panel   = log_panel
        self.logo_path   = ""
        self.result_path = ""
        self.video_path  = ""
        self._build_ui()

    def _build_ui(self) -> None:
        card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=16)
        card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            card, text="✨  Create a Website",
            font=ctk.CTkFont(size=20, weight="bold"), text_color=TEXT_PRI
        ).pack(anchor="w", padx=24, pady=(24, 4))
        ctk.CTkLabel(
            card, text="Fill in your business details — we'll build a stunning multi-page responsive website.",
            font=ctk.CTkFont(size=13), text_color=TEXT_SEC
        ).pack(anchor="w", padx=24, pady=(0, 16))

        scroll = ctk.CTkScrollableFrame(card, fg_color="transparent", corner_radius=0)
        scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self._build_form(scroll)

    def _build_form(self, parent) -> None:
        f = parent

        def row(label, widget_fn, **kw):
            SectionLabel(f, text=label).pack(anchor="w", padx=16, pady=(10, 2))
            w = widget_fn(f, **kw)
            w.pack(fill="x", padx=16, pady=(0, 2))
            return w

        # ── Business Info ──
        self.name_entry = row("Business / Website Name *", StyledEntry,
                               placeholder_text="e.g. Al-Noor Medical Centre")
        self.type_entry = row("Business Type *", StyledEntry,
                               placeholder_text="e.g. Hospital, Law Firm, Restaurant…")
        self.desc_entry = row("Short Description *", StyledTextbox, height=70)
        self.desc_entry.insert("1.0", "")
        self.svc_entry  = row("Services (one per line)", StyledTextbox, height=100)
        self.svc_entry.insert("1.0", "")

        # ── Contact ──
        ctk.CTkLabel(f, text="Contact Details",
                     font=ctk.CTkFont(size=13, weight="bold"), text_color=ACCENT
                     ).pack(anchor="w", padx=16, pady=(18, 6))

        contact_grid = ctk.CTkFrame(f, fg_color="transparent")
        contact_grid.pack(fill="x", padx=16)
        contact_grid.columnconfigure((0, 1), weight=1)

        def grid_entry(label, col, row_idx, placeholder):
            SectionLabel(contact_grid, text=label).grid(row=row_idx*2, column=col, sticky="w", padx=(0,10), pady=(6,2))
            e = StyledEntry(contact_grid, placeholder_text=placeholder)
            e.grid(row=row_idx*2+1, column=col, sticky="ew", padx=(0,10), pady=(0,4))
            return e

        self.phone_entry    = grid_entry("Phone",    0, 0, "+92 300 1234567")
        self.wa_entry       = grid_entry("WhatsApp", 1, 0, "+92 300 1234567")
        self.email_entry    = grid_entry("Email",    0, 1, "info@yourbusiness.com")
        self.addr_entry     = grid_entry("Address",  1, 1, "123 Main St, Karachi")

        # ── Customisation ──
        ctk.CTkLabel(f, text="Customisation",
                     font=ctk.CTkFont(size=13, weight="bold"), text_color=ACCENT
                     ).pack(anchor="w", padx=16, pady=(18, 6))

        cust_row = ctk.CTkFrame(f, fg_color="transparent")
        cust_row.pack(fill="x", padx=16)

        SectionLabel(cust_row, text="Color Theme").pack(anchor="w")
        self.theme_menu = ctk.CTkOptionMenu(
            cust_row,
            values=["blue","green","red","purple","teal","orange","gold","navy"],
            fg_color=BG_INPUT, button_color=ACCENT, button_hover_color=ACCENT_HV,
            dropdown_fg_color=BG_CARD, text_color=TEXT_PRI, font=ctk.CTkFont(size=13),
            corner_radius=8, dynamic_resizing=False
        )
        self.theme_menu.pack(anchor="w", pady=(4, 10))
        self.theme_menu.set("blue")

        logo_row = ctk.CTkFrame(cust_row, fg_color="transparent")
        logo_row.pack(fill="x", pady=(0, 10))
        SectionLabel(logo_row, text="Logo Image (optional)").pack(anchor="w")
        inner = ctk.CTkFrame(logo_row, fg_color="transparent")
        inner.pack(fill="x")
        self.logo_label = ctk.CTkLabel(inner, text="No logo selected", text_color=TEXT_SEC,
                                       font=ctk.CTkFont(size=12))
        self.logo_label.pack(side="left")
        GhostButton(inner, text="Upload Logo", width=120, command=self._pick_logo).pack(side="left", padx=(12,0))

        # ── GALLERY SECTION ──
        ctk.CTkLabel(f, text="Gallery Section",
                     font=ctk.CTkFont(size=13, weight="bold"), text_color=ACCENT
                     ).pack(anchor="w", padx=16, pady=(18, 6))

        ctk.CTkLabel(
            f, text="Add photos to your website's gallery page. Upload from device or auto-import from Google.",
            font=ctk.CTkFont(size=12), text_color=TEXT_SEC, wraplength=600, anchor="w"
        ).pack(anchor="w", padx=16, pady=(0, 8))

        self.gallery_panel = GalleryPanel(f, log_fn=self.log_panel.append)
        self.gallery_panel.pack(fill="x", padx=16, pady=(0, 8))

        # ── OpenAI key ──
        SectionLabel(f, text="OpenAI API Key (optional — enables AI content)").pack(anchor="w", padx=16, pady=(12,2))
        self.ai_key_entry = StyledEntry(f, placeholder_text="sk-… leave blank to skip", show="*")
        self.ai_key_entry.pack(fill="x", padx=16, pady=(0,4))

        # ── Output folder ──
        SectionLabel(f, text="Output Folder (optional)").pack(anchor="w", padx=16, pady=(12,2))
        out_row = ctk.CTkFrame(f, fg_color="transparent")
        out_row.pack(fill="x", padx=16, pady=(0,10))
        self.out_entry = StyledEntry(out_row, placeholder_text="Leave blank → Desktop/my_website")
        self.out_entry.pack(side="left", fill="x", expand=True)
        GhostButton(out_row, text="Browse", width=90, command=self._browse_out).pack(side="left", padx=(8,0))

        # ── Generate button ──
        btn_row = ctk.CTkFrame(f, fg_color="transparent")
        btn_row.pack(padx=16, pady=(4, 6), anchor="w")
        self.gen_btn  = PrimaryButton(btn_row, text="🚀  Generate Website", command=self._start_generate, width=210)
        self.gen_btn.pack(side="left")
        self.open_btn = GhostButton(btn_row, text="🌍 Open in Browser", command=self._open_browser, width=170)
        self.open_btn.pack(side="left", padx=(10,0))
        self.open_btn.configure(state="disabled")
        self.folder_btn = GhostButton(btn_row, text="📁 Open Folder", command=self._open_folder_fn, width=140)
        self.folder_btn.pack(side="left", padx=(10,0))
        self.folder_btn.configure(state="disabled")
        self.video_btn = GhostButton(btn_row, text="▶  Play Video", command=self._play_video, width=130)
        self.video_btn.pack(side="left", padx=(10,0))
        self.video_btn.configure(state="disabled")

        # ── Video recording toggle ──
        vid_row = ctk.CTkFrame(f, fg_color="transparent")
        vid_row.pack(fill="x", padx=16, pady=(0, 4))

        self.record_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            vid_row,
            text="🎬  Auto-record video tour of website after generation",
            variable=self.record_var,
            fg_color=ACCENT, hover_color=ACCENT_HV,
            text_color=TEXT_PRI, font=ctk.CTkFont(size=12),
            checkmark_color="white", border_color=BORDER,
            corner_radius=4,
        ).pack(side="left")

        ctk.CTkLabel(
            vid_row,
            text="  (saves website_tour.mp4 in site folder)",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        ).pack(side="left")

        self.progress = ctk.CTkProgressBar(f, mode="indeterminate", height=4,
                                            fg_color=BORDER, progress_color=ACCENT)
        self.progress.pack(fill="x", padx=16, pady=(0,4))
        self.progress.set(0)
        self.status_lbl = ctk.CTkLabel(f, text="", font=ctk.CTkFont(size=12), text_color=TEXT_SEC)
        self.status_lbl.pack(anchor="w", padx=16, pady=(0,10))

    # ── Callbacks ──────────────────────────────

    def _pick_logo(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Logo",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.svg *.webp"), ("All files","*.*")]
        )
        if path:
            self.logo_path = path
            self.logo_label.configure(text=os.path.basename(path), text_color=SUCCESS)

    def _browse_out(self) -> None:
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.out_entry.delete(0, "end")
            self.out_entry.insert(0, folder)

    def _collect_data(self) -> dict:
        return {
            "business_name":  self.name_entry.get().strip(),
            "business_type":  self.type_entry.get().strip(),
            "description":    self.desc_entry.get("1.0", "end").strip(),
            "services":       self.svc_entry.get("1.0", "end").strip(),
            "phone":          self.phone_entry.get().strip(),
            "whatsapp":       self.wa_entry.get().strip(),
            "email":          self.email_entry.get().strip(),
            "address":        self.addr_entry.get().strip(),
            "color_theme":    self.theme_menu.get(),
        }

    def _start_generate(self) -> None:
        data = self._collect_data()
        if not data["business_name"]:
            messagebox.showerror("Missing Field", "Business / Website Name is required.")
            return

        safe_name    = sanitize_filename(data["business_name"].replace(" ", "_"))
        out_base     = self.out_entry.get().strip() or get_output_base()
        out_dir      = ensure_dir(os.path.join(out_base, safe_name))
        ai_key       = self.ai_key_entry.get().strip() or None
        gallery      = self.gallery_panel.get_paths()
        record_video = self.record_var.get()
        self.video_path = ""

        self.log_panel.clear()
        self.gen_btn.configure(state="disabled", text="Generating…")
        self.open_btn.configure(state="disabled")
        self.folder_btn.configure(state="disabled")
        self.video_btn.configure(state="disabled")
        self.progress.start()
        self._set_status("Building your multi-page website…", TEXT_SEC)

        threading.Thread(
            target=self._run_generate,
            args=(data, out_dir, ai_key, gallery, record_video),
            daemon=True
        ).start()

    def _run_generate(self, data: dict, out_dir: str, ai_key: str, gallery: list, record_video: bool) -> None:
        from generate import WebsiteGenerator
        try:
            gen = WebsiteGenerator(
                data=data,
                output_dir=out_dir,
                logo_path=self.logo_path or None,
                gallery_images=gallery,
                progress_callback=self.log_panel.append,
                openai_api_key=ai_key,
            )
            index = gen.generate()
            self.result_path = index

            if record_video:
                self.after(0, lambda: self._set_status("🎬  Recording website video tour …", WARNING))
                self._record_video(out_dir)

            self.after(0, self._gen_success, index)
        except Exception as exc:
            self.after(0, self._gen_error, str(exc))

    def _record_video(self, out_dir: str) -> None:
        """Called from background thread — runs recorder and saves video."""
        try:
            from recorder import WebsiteRecorder
            rec = WebsiteRecorder(
                output_dir=out_dir,
                pages=["index.html", "about.html", "gallery.html"],
                progress_callback=self.log_panel.append,
            )
            video_path = rec.record()
            if video_path:
                self.video_path = video_path
        except Exception as e:
            self.log_panel.append(f"  ⚠️  Video recording failed: {e}")

    def _gen_success(self, index: str) -> None:
        self.progress.stop(); self.progress.set(1)
        self.gen_btn.configure(state="normal", text="🚀  Generate Website")
        self.open_btn.configure(state="normal")
        self.folder_btn.configure(state="normal")

        video_info = ""
        if getattr(self, "video_path", "") and os.path.isfile(self.video_path):
            vname    = os.path.basename(self.video_path)
            size_mb  = os.path.getsize(self.video_path) / (1024 * 1024)
            video_info = f"  |  🎬 {vname} ({size_mb:.1f} MB)"
            self.video_btn.configure(state="normal")

        self._set_status(
            f"✅  3-page site saved to: {os.path.dirname(index)}{video_info}", SUCCESS
        )
        self.log_panel.append(f"\n🎉  Website ready (index + about + gallery) → {index}")
        if video_info:
            self.log_panel.append(f"🎬  Video tour saved → {self.video_path}")

    def _gen_error(self, msg: str) -> None:
        self.progress.stop(); self.progress.set(0)
        self.gen_btn.configure(state="normal", text="🚀  Generate Website")
        self._set_status(f"❌  Error: {msg}", DANGER)
        self.log_panel.append(f"❌  Failed: {msg}")

    def _set_status(self, msg: str, color: str) -> None:
        self.status_lbl.configure(text=msg, text_color=color)

    def _open_browser(self) -> None:
        if self.result_path and os.path.isfile(self.result_path):
            open_in_browser(self.result_path)

    def _play_video(self) -> None:
        vp = getattr(self, "video_path", "")
        if vp and os.path.isfile(vp):
            import subprocess, sys as _sys
            if _sys.platform == "win32":
                os.startfile(vp)
            elif _sys.platform == "darwin":
                subprocess.Popen(["open", vp])
            else:
                subprocess.Popen(["xdg-open", vp])

    def _open_folder_fn(self) -> None:
        if self.result_path:
            open_folder(os.path.dirname(self.result_path))
# ═══════════════════════════════════════════════════════

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AI Website Builder & Cloner — ServingSol")
        self.geometry("980x820")
        self.minsize(880, 700)
        self.configure(fg_color=BG_DARK)

        self._build_header()
        self._build_tabs()
        self._build_log()
        self._build_footer()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=70)
        header.pack(fill="x")
        header.pack_propagate(False)

        inner = ctk.CTkFrame(header, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24)

        # Left — title
        title_frame = ctk.CTkFrame(inner, fg_color="transparent")
        title_frame.pack(side="left", fill="y")
        ctk.CTkLabel(
            title_frame,
            text="⚡ AI Website Builder & Cloner",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=TEXT_PRI
        ).pack(side="left", pady=10)

        # Right — brand tag
        right_frame = ctk.CTkFrame(inner, fg_color="transparent")
        right_frame.pack(side="right", fill="y")

        ctk.CTkLabel(
            right_frame,
            text="Clone · Generate · Multi-page",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SEC
        ).pack(side="top", pady=(12, 0))

        ctk.CTkLabel(
            right_frame,
            text="Created by  ServingSol",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=ACCENT
        ).pack(side="top", pady=(0, 10))

    def _build_tabs(self) -> None:
        tab_bar = ctk.CTkFrame(self, fg_color=BG_DARK, height=52)
        tab_bar.pack(fill="x", padx=20, pady=(12, 0))
        tab_bar.pack_propagate(False)

        self.active_tab = ctk.StringVar(value="clone")

        def switch(name):
            self.active_tab.set(name)
            if name == "clone":
                clone_tab_frame.pack(fill="both", expand=True, padx=20, pady=(4, 0))
                create_tab_frame.pack_forget()
                clone_btn.configure(fg_color=ACCENT, text_color="white")
                create_btn.configure(fg_color="transparent", text_color=TEXT_SEC)
            else:
                create_tab_frame.pack(fill="both", expand=True, padx=20, pady=(4, 0))
                clone_tab_frame.pack_forget()
                create_btn.configure(fg_color=ACCENT, text_color="white")
                clone_btn.configure(fg_color="transparent", text_color=TEXT_SEC)

        clone_btn  = ctk.CTkButton(tab_bar, text="🌐  Clone Website",  width=180, height=38,
                                    corner_radius=8, fg_color=ACCENT, text_color="white",
                                    hover_color=ACCENT_HV,
                                    font=ctk.CTkFont(size=13, weight="bold"),
                                    command=lambda: switch("clone"))
        clone_btn.pack(side="left", padx=(0, 6))

        create_btn = ctk.CTkButton(tab_bar, text="✨  Create Website", width=180, height=38,
                                    corner_radius=8, fg_color="transparent",
                                    text_color=TEXT_SEC, border_color=BORDER, border_width=1,
                                    hover_color=BG_INPUT,
                                    font=ctk.CTkFont(size=13, weight="bold"),
                                    command=lambda: switch("create"))
        create_btn.pack(side="left")

        # Multi-page badge
        ctk.CTkLabel(
            tab_bar,
            text="✦ Multi-page output: index · about · gallery",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        ).pack(side="right", padx=8)

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=0, pady=0)

        self.log_panel = LogPanel(self)
        self.log_panel.pack(fill="x", padx=20, pady=(8, 0))

        clone_tab_frame  = CloneTab(content, log_panel=self.log_panel)
        create_tab_frame = CreateTab(content, log_panel=self.log_panel)

        clone_tab_frame.pack(fill="both", expand=True, padx=20, pady=(4, 0))

    def _build_log(self) -> None:
        pass  # Log built inside _build_tabs

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=0, height=34)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        inner = ctk.CTkFrame(footer, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24)

        ctk.CTkLabel(
            inner,
            text="AI Website Builder & Cloner  ·  Built with Python & CustomTkinter",
            font=ctk.CTkFont(size=11), text_color=TEXT_SEC
        ).pack(side="left", pady=8)

        ctk.CTkLabel(
            inner,
            text="Created by  ServingSol",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=ACCENT
        ).pack(side="right", pady=8)
