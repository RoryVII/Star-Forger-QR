from datetime import datetime
import io
import math
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog
import webbrowser
import ctypes
import tempfile

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageFont
import qrcode

# Warm dark appearance
ctk.set_appearance_mode("dark")

COFFEE_URL = "https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA"

# Warm Forge UI Palette
BG_MAIN = "#18100C"         # Deep roasted espresso
BG_CARD = "#251913"         # Warm dark cocoa card
BG_INPUT = "#32221A"        # Toasted umber input background
BORDER_WARM = "#4A3225"     # Subtle bronze border
ACCENT_PRIMARY = "#EA580C"  # Molten forge orange
ACCENT_HOVER = "#C2410C"    # Deep ember hover
ACCENT_GOLD = "#F59E0B"     # Warm amber gold
ACCENT_GOLD_HVR = "#D97706" # Rich honey hover
TEXT_CREAM = "#FFF7ED"      # Warm cream white
TEXT_MUTED = "#C2A896"      # Warm sandstone muted text
SUCCESS_GREEN = "#10B981"
SUCCESS_HOVER = "#059669"

PRESETS = {
    "Solar Flare": {
        "c1": "#FF4500", "c2": "#FFB703", "c3": "#9D0208",
        "bg": "#FFFDF7", "eye": "#9D0208", "grad": "Diagonal",
        "module": "Rounded", "eye_style": "Rounded", "use_c3": True,
    },
    "Prismatic Star": {
        "c1": "#6366F1", "c2": "#EC4899", "c3": "#06B6D4",
        "bg": "#FFFFFF", "eye": "#4F46E5", "grad": "Conic Sweep",
        "module": "Starlight", "eye_style": "Diamond", "use_c3": True,
    },
    "Molten Gold": {
        "c1": "#B45309", "c2": "#F59E0B", "c3": "#78350F",
        "bg": "#18100C", "eye": "#FBBF24", "grad": "Radial",
        "module": "Diamonds", "eye_style": "Rounded", "use_c3": True,
    },
    "Sakura Sunset": {
        "c1": "#E11D48", "c2": "#FB923C", "c3": "#9333EA",
        "bg": "#FFF5F7", "eye": "#BE123C", "grad": "Diagonal",
        "module": "Hearts", "eye_style": "Circle", "use_c3": True,
    },
    "Cyberpunk": {
        "c1": "#F72585", "c2": "#4CC9F0", "c3": "#7209B7",
        "bg": "#0D0B14", "eye": "#F72585", "grad": "Horizontal",
        "module": "Liquid Bars", "eye_style": "Rounded", "use_c3": True,
    },
    "Aurora": {
        "c1": "#059669", "c2": "#0284C7", "c3": "#7C3AED",
        "bg": "#F8FAFC", "eye": "#0F766E", "grad": "Diagonal",
        "module": "Circles", "eye_style": "Circle", "use_c3": True,
    },
    "Royal Hex": {
        "c1": "#7C2D12", "c2": "#D97706", "c3": "#451A03",
        "bg": "#FEF3C7", "eye": "#7C2D12", "grad": "Vertical",
        "module": "Hexagons", "eye_style": "Diamond", "use_c3": False,
    },
    "Classic Ink": {
        "c1": "#1C1917", "c2": "#1C1917", "c3": "#1C1917",
        "bg": "#FFFFFF", "eye": "#1C1917", "grad": "Solid",
        "module": "Squares", "eye_style": "Classic", "use_c3": False,
    },
}


def resource_path(relative_path: str) -> Path:
    """Locate bundled files reliably in both Python and PyInstaller --onefile."""
    if hasattr(sys, "_MEIPASS"):
        base_path = Path(sys._MEIPASS)
    else:
        base_path = Path(__file__).resolve().parent
    return base_path / relative_path


def clean_name(url: str) -> str:
    text = re.sub(r"^https?://", "", url.strip())
    text = re.sub(r"[^a-zA-Z0-9_-]+", "_", text).strip("_")
    return text[:40] or "link"


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return (255, 100, 0)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def prepare_transparent_star(img_path: Path) -> Image.Image | None:
    """Fast C-level Pillow channel math to knock out pure/near-white backgrounds cleanly."""
    if not img_path.exists():
        return None
    try:
        img = Image.open(img_path).convert("RGBA")
        r, g, b, a = img.split()

        min_rgb = ImageChops.darker(ImageChops.darker(r, g), b)
        max_rgb = ImageChops.lighter(ImageChops.lighter(r, g), b)
        sat = ImageChops.subtract(max_rgb, min_rgb)

        white_fade_lut = [
            255 if i <= 232 else (0 if i > 246 else int(255 * (246 - i) / 14.0))
            for i in range(256)
        ]
        sat_keep_lut = [
            0 if i < 10 else (255 if i >= 18 else int(255 * (i - 10) / 8.0))
            for i in range(256)
        ]

        alpha_from_white = min_rgb.point(white_fade_lut)
        alpha_from_sat = sat.point(sat_keep_lut)
        bg_mask = ImageChops.lighter(alpha_from_white, alpha_from_sat)
        final_alpha = ImageChops.multiply(a, bg_mask)

        img.putalpha(final_alpha)
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        return img
    except Exception:
        return None


class StarForgerApp(ctk.CTk):
    def __init__(self):
        # Give Windows a unique taskbar AppUserModelID BEFORE creating the window
        if sys.platform.startswith("win"):
            try:
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RA.StarForger.QRGenerator.1")
            except Exception:
                pass

        super().__init__()

        self.title("Star Forger - QR Generator By RA")
        self.geometry("1080x760")
        self.minsize(940, 680)
        self.configure(fg_color=BG_MAIN)

        # Caches & debounce handles
        self._grad_cache: dict[tuple, Image.Image] = {}
        self._font_cache: dict[int, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
        self._typing_job: str | None = None
        self._resize_job: str | None = None
        self._last_disp_size: tuple[int, int] = (0, 0)
        self._preview_ctk_img: ctk.CTkImage | None = None

        # Locate & process logo
        self.star_logo_pil = self._load_brand_logo()
        self._temp_ico_path: str | None = None
        self._apply_window_icon()
        # CustomTkinter sets its blue 'C' icon at 200ms; override right after at 250ms & 600ms
        self.after(250, self._apply_window_icon)
        self.after(600, self._apply_window_icon)

        # State
        default_dl = Path.home() / "Downloads"
        self.download_dir = default_dl if default_dl.exists() else Path.home()
        self.custom_logo_pil: Image.Image | None = None
        self.current_qr_pil: Image.Image | None = None

        # Color states
        self.color1 = "#FF4500"
        self.color2 = "#FFB703"
        self.color3 = "#9D0208"
        self.bg_color = "#FFFDF7"
        self.eye_color = "#9D0208"

        # Control variables
        self.grad_var = ctk.StringVar(value="Diagonal")
        self.use_c3_var = ctk.BooleanVar(value=True)
        self.custom_eye_color_var = ctk.BooleanVar(value=True)
        self.module_var = ctk.StringVar(value="Starlight")
        self.eye_style_var = ctk.StringVar(value="Rounded")
        self.logo_mode_var = ctk.StringVar(value="Star Forger Logo")
        self.logo_bg_var = ctk.StringVar(value="Circle Badge")
        self.frame_var = ctk.BooleanVar(value=True)
        self.format_var = ctk.StringVar(value="PNG")
        self.res_var = ctk.StringVar(value="1200px (HD)")

        self._build_ui()

        # Populate default link and trigger initial render once layout settles
        self.url_entry.insert(0, "https://github.com/RoryVII")
        self.update_idletasks()
        self.apply_preset("Prismatic Star")

    def _load_brand_logo(self) -> Image.Image | None:
        for name in ("logo.png", "Gemini_Generated_Image_apm59vapm59vapm5.png"):
            p = resource_path(name)
            img = prepare_transparent_star(p)
            if img is not None:
                return img
        return None

    def _apply_window_icon(self):
        """Applies the crystal star icon to both the Windows title bar and taskbar."""
        ico_path = resource_path("logo.ico")
        applied_ico = False

        # 1. Try bundled/local logo.ico first
        if ico_path.exists():
            try:
                self.wm_iconbitmap(str(ico_path))
                self.iconbitmap(default=str(ico_path))
                applied_ico = True
            except Exception:
                applied_ico = False

        # 2. Fallback: build a genuine multi-size .ico from logo.png if logo.ico is missing or invalid
        if not applied_ico and self.star_logo_pil is not None:
            try:
                if self._temp_ico_path is None or not Path(self._temp_ico_path).exists():
                    tmp = Path(tempfile.gettempdir()) / "starforger_brand_icon.ico"
                    self.star_logo_pil.save(
                        tmp,
                        format="ICO",
                        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)],
                    )
                    self._temp_ico_path = str(tmp)
                self.wm_iconbitmap(self._temp_ico_path)
                self.iconbitmap(default=self._temp_ico_path)
            except Exception:
                pass
    @staticmethod
    def _pil_to_png_bytes(img: Image.Image) -> bytes:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    # =========================================================================
    # RESPONSIVE UI LAYOUT
    # =========================================================================
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # --- TOP HEADER BAR ---
        header = ctk.CTkFrame(
            self, fg_color=BG_CARD, corner_radius=16,
            border_width=1, border_color=BORDER_WARM
        )
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 10))

        header_inner = ctk.CTkFrame(header, fg_color="transparent")
        header_inner.pack(fill="x", padx=18, pady=10)

        if self.star_logo_pil is not None:
            self._header_logo_img = ctk.CTkImage(
                light_image=self.star_logo_pil,
                dark_image=self.star_logo_pil,
                size=(48, 48),
            )
            ctk.CTkLabel(header_inner, image=self._header_logo_img, text="").pack(
                side="left", padx=(0, 14)
            )

        title_col = ctk.CTkFrame(header_inner, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text="Star Forger - QR Generator By RA",
            font=ctk.CTkFont(size=21, weight="bold"),
            text_color=TEXT_CREAM,
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Artisanal Multi-Gradient & Vector Shape QR Studio",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).pack(anchor="w")

        coffee_btn = ctk.CTkButton(
            header_inner,
            text="Buy Me A Coffee? :3",
            height=38,
            corner_radius=19,
            fg_color=ACCENT_GOLD,
            hover_color=ACCENT_GOLD_HVR,
            text_color="#1C1008",
            border_width=2,
            border_color="#FDE68A",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: webbrowser.open(COFFEE_URL),
        )
        coffee_btn.pack(side="right", padx=(10, 0))

        support_lbl = ctk.CTkLabel(
            header_inner,
            text="Enjoying the app? If you'd like to\nsupport my journey, you can right here  ───►",
            justify="right",
            font=ctk.CTkFont(size=11, slant="italic"),
            text_color=TEXT_MUTED,
        )
        support_lbl.pack(side="right", padx=(12, 2))

        # --- MAIN WORKSPACE (2 PROPORTIONAL DYNAMIC COLUMNS) ---
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 16))
        workspace.grid_columnconfigure(0, weight=3)
        workspace.grid_columnconfigure(1, weight=2)
        workspace.grid_rowconfigure(0, weight=1)

        # LEFT COLUMN: Scrollable Forge Controls
        controls_card = ctk.CTkScrollableFrame(
            workspace,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_WARM,
            scrollbar_button_color=BORDER_WARM,
            scrollbar_button_hover_color=ACCENT_PRIMARY,
        )
        controls_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        controls_card.grid_columnconfigure(0, weight=1)

        self._build_controls(controls_card)

        # RIGHT COLUMN: Dynamic Live Preview & Export Dock
        right_card = ctk.CTkFrame(
            workspace,
            fg_color=BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_WARM,
        )
        right_card.grid(row=0, column=1, sticky="nsew")

        self._build_preview_panel(right_card)

    def _section_title(self, parent, title: str, subtitle: str = ""):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.pack(fill="x", padx=14, pady=(14, 6))
        ctk.CTkLabel(
            box,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=ACCENT_GOLD,
        ).pack(side="left")
        if subtitle:
            ctk.CTkLabel(
                box,
                text=f"  •  {subtitle}",
                font=ctk.CTkFont(size=11),
                text_color=TEXT_MUTED,
            ).pack(side="left")

    def _build_controls(self, parent):
        # 1. URL / Link Input
        self._section_title(parent, "1. Destination Link or Text", "Updates live or press Enter")
        url_row = ctk.CTkFrame(parent, fg_color="transparent")
        url_row.pack(fill="x", padx=14, pady=(0, 6))
        url_row.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(
            url_row,
            placeholder_text="Paste your link here (https://...)...",
            height=42,
            corner_radius=10,
            fg_color=BG_INPUT,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
        )
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.url_entry.bind("<Return>", lambda e: self.generate_qr())
        self.url_entry.bind("<KeyRelease>", self._schedule_debounced_qr)

        ctk.CTkButton(
            url_row,
            text="Forge QR",
            width=105,
            height=42,
            corner_radius=10,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.generate_qr,
        ).grid(row=0, column=1, sticky="e")

        # 2. One-Click Designer Presets
        self._section_title(parent, "2. Forge Theme Presets", "Instant creative styles")
        preset_grid = ctk.CTkFrame(parent, fg_color="transparent")
        preset_grid.pack(fill="x", padx=14, pady=(0, 6))
        for idx, name in enumerate(PRESETS.keys()):
            r, c = divmod(idx, 4)
            preset_grid.grid_columnconfigure(c, weight=1, uniform="preset_col")
            btn = ctk.CTkButton(
                preset_grid,
                text=name,
                height=34,
                corner_radius=8,
                fg_color=BG_INPUT,
                hover_color=ACCENT_PRIMARY,
                border_width=1,
                border_color=BORDER_WARM,
                text_color=TEXT_CREAM,
                font=ctk.CTkFont(size=12),
                command=lambda n=name: self.apply_preset(n),
            )
            btn.grid(row=r, column=c, padx=3, pady=3, sticky="ew")

        # 3. Colors & Multi-Stop Gradients
        self._section_title(parent, "3. Gradient & Color Alchemy", "Click swatches to customize")

        grad_row = ctk.CTkFrame(parent, fg_color="transparent")
        grad_row.pack(fill="x", padx=14, pady=(0, 8))
        grad_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            grad_row, text="Gradient Flow:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)
        ).grid(row=0, column=0, sticky="w")

        grad_menu = ctk.CTkOptionMenu(
            grad_row,
            variable=self.grad_var,
            values=["Diagonal", "Horizontal", "Vertical", "Radial", "Conic Sweep", "Solid"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            command=lambda _: self.generate_qr(),
        )
        grad_menu.grid(row=0, column=1, sticky="ew", padx=(8, 16))

        ctk.CTkCheckBox(
            grad_row,
            text="3-Color Blend",
            variable=self.use_c3_var,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
            font=ctk.CTkFont(size=12),
            command=self.generate_qr,
        ).grid(row=0, column=2, sticky="e")

        # Responsive Color Swatch Pickers
        swatch_frame = ctk.CTkFrame(parent, fg_color=BG_INPUT, corner_radius=12)
        swatch_frame.pack(fill="x", padx=14, pady=(0, 6))

        self.swatch_btns = {}
        swatch_defs = [
            ("c1", "Color 1", self.color1),
            ("c2", "Color 2", self.color2),
            ("c3", "Color 3", self.color3),
            ("eye", "Eye Color", self.eye_color),
            ("bg", "Backdrop", self.bg_color),
        ]
        for idx, (key, label, col) in enumerate(swatch_defs):
            swatch_frame.grid_columnconfigure(idx, weight=1, uniform="swatch_col")
            cell = ctk.CTkFrame(swatch_frame, fg_color="transparent")
            cell.grid(row=0, column=idx, padx=5, pady=8, sticky="ew")
            ctk.CTkLabel(cell, text=label, font=ctk.CTkFont(size=11), text_color=TEXT_MUTED).pack()
            b = ctk.CTkButton(
                cell,
                text=col.upper(),
                height=30,
                corner_radius=8,
                fg_color=col,
                hover_color=col,
                border_width=2,
                border_color=TEXT_CREAM,
                text_color=self._ideal_text_color(col),
                font=ctk.CTkFont(size=10, weight="bold"),
                command=lambda k=key: self.pick_color(k),
            )
            b.pack(fill="x", padx=2, pady=(3, 0))
            self.swatch_btns[key] = b

        eye_toggle_row = ctk.CTkFrame(parent, fg_color="transparent")
        eye_toggle_row.pack(fill="x", padx=14, pady=(2, 6))
        ctk.CTkCheckBox(
            eye_toggle_row,
            text="Use Separate Accent Color for Corner Finder Eyes",
            variable=self.custom_eye_color_var,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            border_color=BORDER_WARM,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=12),
            command=self.generate_qr,
        ).pack(side="left")

        # 4. Pattern Geometry & Eye Architecture
        self._section_title(parent, "4. Pattern Geometry & Corner Eyes", "Mix shapes freely")

        shape_box = ctk.CTkFrame(parent, fg_color="transparent")
        shape_box.pack(fill="x", padx=14, pady=(0, 6))
        shape_box.grid_columnconfigure(1, weight=1)
        shape_box.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            shape_box, text="Data Dots:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)
        ).grid(row=0, column=0, sticky="w", pady=4)

        ctk.CTkOptionMenu(
            shape_box,
            variable=self.module_var,
            values=[
                "Starlight",
                "Diamonds",
                "Rounded",
                "Circles",
                "Hearts",
                "Hexagons",
                "Liquid Bars",
                "Squares",
            ],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            command=lambda _: self.generate_qr(),
        ).grid(row=0, column=1, padx=(8, 16), pady=4, sticky="ew")

        ctk.CTkLabel(
            shape_box, text="Corner Eyes:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)
        ).grid(row=0, column=2, sticky="w", pady=4)

        ctk.CTkOptionMenu(
            shape_box,
            variable=self.eye_style_var,
            values=["Rounded", "Circle", "Diamond", "Classic"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            command=lambda _: self.generate_qr(),
        ).grid(row=0, column=3, padx=(8, 0), pady=4, sticky="ew")

        # 5. Center Emblem & Decorative Frame
        self._section_title(parent, "5. Center Emblem & Outer Frame", "High error-correction safe")

        logo_row = ctk.CTkFrame(parent, fg_color="transparent")
        logo_row.pack(fill="x", padx=14, pady=(0, 6))
        logo_row.grid_columnconfigure(0, weight=1)
        logo_row.grid_columnconfigure(1, weight=1)

        ctk.CTkOptionMenu(
            logo_row,
            variable=self.logo_mode_var,
            values=["Star Forger Logo", "Custom Image...", "No Center Logo"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            command=self._on_logo_mode_change,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))

        ctk.CTkOptionMenu(
            logo_row,
            variable=self.logo_bg_var,
            values=["Circle Badge", "Rounded Badge", "Clean Cutout"],
            fg_color=BG_INPUT,
            button_color=BORDER_WARM,
            button_hover_color=ACCENT_PRIMARY,
            dropdown_fg_color=BG_CARD,
            command=lambda _: self.generate_qr(),
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            logo_row,
            text="Upload Icon",
            width=100,
            height=28,
            corner_radius=8,
            fg_color=BG_INPUT,
            hover_color=BORDER_WARM,
            border_width=1,
            border_color=BORDER_WARM,
            font=ctk.CTkFont(size=12),
            command=self.upload_custom_logo,
        ).grid(row=0, column=2, sticky="e")

        frame_row = ctk.CTkFrame(parent, fg_color="transparent")
        frame_row.pack(fill="x", padx=14, pady=(4, 16))
        frame_row.grid_columnconfigure(1, weight=1)

        ctk.CTkCheckBox(
            frame_row,
            text="Glow Border Frame",
            variable=self.frame_var,
            fg_color=ACCENT_PRIMARY,
            hover_color=ACCENT_HOVER,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
            font=ctk.CTkFont(size=12),
            command=self.generate_qr,
        ).grid(row=0, column=0, sticky="w", padx=(0, 14))

        self.caption_entry = ctk.CTkEntry(
            frame_row,
            placeholder_text="Optional bottom badge text (e.g. SCAN ME)",
            height=34,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
        )
        self.caption_entry.grid(row=0, column=1, sticky="ew")
        self.caption_entry.bind("<KeyRelease>", self._schedule_debounced_qr)

    def _build_preview_panel(self, parent):
        # Pack bottom dock FIRST so Download button & folder settings are NEVER pushed off-screen
        ctk.CTkLabel(
            parent,
            text="Live Forge Preview",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=ACCENT_GOLD,
        ).pack(side="top", pady=(14, 6))

        self.status_lbl = ctk.CTkLabel(
            parent,
            text="Defaults to your Downloads folder",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
        )
        self.status_lbl.pack(side="bottom", pady=(2, 12))

        self.download_btn = ctk.CTkButton(
            parent,
            text="Download Forged QR",
            height=44,
            corner_radius=12,
            fg_color=SUCCESS_GREEN,
            hover_color=SUCCESS_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.save_qr,
        )
        self.download_btn.pack(side="bottom", fill="x", padx=18, pady=(2, 2))

        export_box = ctk.CTkFrame(parent, fg_color=BG_INPUT, corner_radius=12)
        export_box.pack(side="bottom", fill="x", padx=18, pady=(8, 8))

        # Folder Picker Row
        dir_row = ctk.CTkFrame(export_box, fg_color="transparent")
        dir_row.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            dir_row, text="Save To:", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT_CREAM
        ).pack(side="left")

        self.path_lbl = ctk.CTkLabel(
            dir_row,
            text=self._short_path(self.download_dir),
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self.path_lbl.pack(side="left", padx=8, fill="x", expand=True)

        ctk.CTkButton(
            dir_row,
            text="Browse",
            width=72,
            height=26,
            corner_radius=8,
            fg_color=BORDER_WARM,
            hover_color=ACCENT_PRIMARY,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.browse_folder,
        ).pack(side="right")

        # Format & Resolution Row
        opt_row = ctk.CTkFrame(export_box, fg_color="transparent")
        opt_row.pack(fill="x", padx=12, pady=(4, 10))

        self.fmt_seg = ctk.CTkSegmentedButton(
            opt_row,
            values=["PNG", "JPG"],
            variable=self.format_var,
            height=28,
            selected_color=ACCENT_PRIMARY,
            selected_hover_color=ACCENT_HOVER,
            unselected_color=BG_CARD,
        )
        self.fmt_seg.pack(side="left")

        ctk.CTkOptionMenu(
            opt_row,
            variable=self.res_var,
            values=["800px (Web)", "1200px (HD)", "2000px (Print 4K)"],
            fg_color=BG_CARD,
            button_color=BORDER_WARM,
            button_hover_color=ACCENT_PRIMARY,
            dropdown_fg_color=BG_CARD,
            height=28,
            width=155,
        ).pack(side="right")

        # Dynamic Preview Stage fills remaining middle space cleanly with locked propagation
        self.preview_stage = ctk.CTkFrame(
            parent,
            fg_color=BG_MAIN,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_WARM,
        )
        self.preview_stage.pack(side="top", fill="both", expand=True, padx=18, pady=(2, 4))
        self.preview_stage.pack_propagate(False)
        self.preview_stage.bind("<Configure>", self._on_preview_stage_resize)

        self.qr_preview_lbl = ctk.CTkLabel(
            self.preview_stage,
            text="Forging preview...",
            text_color=TEXT_MUTED,
        )
        self.qr_preview_lbl.pack(expand=True)

    # =========================================================================
    # DYNAMIC RESIZING (HIDPI-ACCURATE) & DEBOUNCING HANDLERS
    # =========================================================================
    def _schedule_debounced_qr(self, _event=None):
        """Coalesces rapid typing into a single smooth render after 110ms."""
        if self._typing_job is not None:
            self.after_cancel(self._typing_job)
        self._typing_job = self.after(110, self.generate_qr)

    def _on_preview_stage_resize(self, _event=None):
        """Debounces window resize events so scaling stays silky-smooth."""
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(25, lambda: self._refresh_preview_widget(force=False))

    def _get_logical_stage_size(self) -> tuple[float, float] | None:
        """Returns preview_stage width & height in CustomTkinter logical pixels (fixes 125%/150% DPI zoom)."""
        raw_w = self.preview_stage.winfo_width()
        raw_h = self.preview_stage.winfo_height()
        if raw_w < 60 or raw_h < 60:
            return None

        # Convert physical pixels -> logical CTk pixels accurately across Windows HiDPI settings
        try:
            logical_w = self.preview_stage._reverse_widget_scaling(raw_w)
            logical_h = self.preview_stage._reverse_widget_scaling(raw_h)
        except Exception:
            try:
                scale = float(ctk.ScalingTracker.get_widget_scaling(self.preview_stage))
            except Exception:
                scale = 1.0
            logical_w = raw_w / max(1.0, scale)
            logical_h = raw_h / max(1.0, scale)

        return logical_w, logical_h

    def _refresh_preview_widget(self, force: bool = True):
        """Fits the QR cleanly inside preview_stage with crisp breathing margins on all 4 sides."""
        self._resize_job = None
        if self.current_qr_pil is None:
            return

        logical_dims = self._get_logical_stage_size()
        if logical_dims is None:
            # Window hasn't mapped yet—retry right after initial draw
            self.after(40, lambda: self._refresh_preview_widget(force=True))
            return

        logical_w, logical_h = logical_dims

        # Generous breathing margin (14% or at least 44 logical px total) so borders & corners never clip
        pad_x = max(44.0, logical_w * 0.14)
        pad_y = max(44.0, logical_h * 0.14)
        avail_w = max(100.0, logical_w - pad_x)
        avail_h = max(100.0, logical_h - pad_y)

        img_w, img_h = self.current_qr_pil.size
        fit_scale = min(avail_w / img_w, avail_h / img_h)
        disp_w = max(80, int(img_w * fit_scale))
        disp_h = max(80, int(img_h * fit_scale))

        if not force and (
            abs(disp_w - self._last_disp_size[0]) < 2
            and abs(disp_h - self._last_disp_size[1]) < 2
        ):
            return

        self._last_disp_size = (disp_w, disp_h)
        self._preview_ctk_img = ctk.CTkImage(
            light_image=self.current_qr_pil,
            dark_image=self.current_qr_pil,
            size=(disp_w, disp_h),
        )
        self.qr_preview_lbl.configure(image=self._preview_ctk_img, text="")

    # =========================================================================
    # INTERACTION HANDLERS
    # =========================================================================
    @staticmethod
    def _ideal_text_color(hex_col: str) -> str:
        r, g, b = hex_to_rgb(hex_col)
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        return "#18100C" if lum > 145 else "#FFF7ED"

    def _update_swatch_ui(self, key: str, hex_col: str):
        btn = self.swatch_btns[key]
        btn.configure(
            text=hex_col.upper(),
            fg_color=hex_col,
            hover_color=hex_col,
            text_color=self._ideal_text_color(hex_col),
        )

    def pick_color(self, key: str):
        current = {
            "c1": self.color1,
            "c2": self.color2,
            "c3": self.color3,
            "eye": self.eye_color,
            "bg": self.bg_color,
        }[key]
        chosen = colorchooser.askcolor(color=current, title="Choose Forge Color")
        if chosen and chosen[1]:
            hex_val = chosen[1]
            if key == "c1":
                self.color1 = hex_val
            elif key == "c2":
                self.color2 = hex_val
            elif key == "c3":
                self.color3 = hex_val
            elif key == "eye":
                self.eye_color = hex_val
                self.custom_eye_color_var.set(True)
            elif key == "bg":
                self.bg_color = hex_val
            self._update_swatch_ui(key, hex_val)
            self.generate_qr()

    def apply_preset(self, name: str):
        p = PRESETS[name]
        self.color1 = p["c1"]
        self.color2 = p["c2"]
        self.color3 = p["c3"]
        self.bg_color = p["bg"]
        self.eye_color = p["eye"]

        for k, val in (
            ("c1", self.color1),
            ("c2", self.color2),
            ("c3", self.color3),
            ("eye", self.eye_color),
            ("bg", self.bg_color),
        ):
            self._update_swatch_ui(k, val)

        self.grad_var.set(p["grad"])
        self.module_var.set(p["module"])
        self.eye_style_var.set(p["eye_style"])
        self.use_c3_var.set(p["use_c3"])
        self.custom_eye_color_var.set(True)
        self.generate_qr()
        self.status_lbl.configure(text=f"Applied '{name}' forge theme!", text_color=ACCENT_GOLD)

    def _on_logo_mode_change(self, choice: str):
        if choice == "Custom Image..." and self.custom_logo_pil is None:
            self.upload_custom_logo()
        else:
            self.generate_qr()

    def upload_custom_logo(self):
        path = filedialog.askopenfilename(
            title="Choose Center Logo Image",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if path:
            try:
                img = Image.open(path).convert("RGBA")
                self.custom_logo_pil = img
                self.logo_mode_var.set("Custom Image...")
                self.generate_qr()
                self.status_lbl.configure(text=f"Loaded icon: {Path(path).name}", text_color=ACCENT_GOLD)
            except Exception as e:
                self.status_lbl.configure(text=f"Image error: {e}", text_color="#F87171")
        else:
            if self.custom_logo_pil is None:
                self.logo_mode_var.set("Star Forger Logo")
                self.generate_qr()

    def _short_path(self, path: Path) -> str:
        s = str(path)
        return s if len(s) <= 32 else f"...{s[-29:]}"

    def browse_folder(self):
        selected = filedialog.askdirectory(initialdir=self.download_dir)
        if selected:
            self.download_dir = Path(selected)
            self.path_lbl.configure(text=self._short_path(self.download_dir))
            self.status_lbl.configure(text="Download destination updated.", text_color=ACCENT_GOLD)

    # =========================================================================
    # HIGH-SPEED CACHED VECTOR & MULTI-GRADIENT QR ENGINE
    # =========================================================================
    @staticmethod
    def _is_finder_eye(r: int, c: int, n: int) -> bool:
        return (r < 7 and c < 7) or (r < 7 and c >= n - 7) or (r >= n - 7 and c < 7)

    def _in_center_cutout(self, r: int, c: int, n: int, has_logo: bool) -> bool:
        if not has_logo or self.logo_bg_var.get() != "Clean Cutout":
            return False
        center = (n - 1) * 0.5
        radius = n * 0.135
        return abs(r - center) <= radius and abs(c - center) <= radius

    def _build_gradient_image(self, size: int) -> Image.Image:
        """Fast cached multi-stop RGBA gradient generator."""
        mode = self.grad_var.get()
        use_three = self.use_c3_var.get()
        cache_key = (size, mode, use_three, self.color1, self.color2, self.color3)

        cached = self._grad_cache.get(cache_key)
        if cached is not None:
            return cached

        c1 = hex_to_rgb(self.color1)
        c2 = hex_to_rgb(self.color2)
        c3 = hex_to_rgb(self.color3)

        if mode == "Solid":
            result = Image.new("RGBA", (size, size), c1 + (255,))
        elif mode in ("Horizontal", "Vertical"):
            span = 256
            strip_data = []
            c1_r, c1_g, c1_b = c1
            c2_r, c2_g, c2_b = c2
            c3_r, c3_g, c3_b = c3
            inv_span = 1.0 / (span - 1)
            for i in range(span):
                t = i * inv_span
                if use_three:
                    if t < 0.5:
                        u = t * 2.0
                        col = (
                            int(c1_r + (c2_r - c1_r) * u),
                            int(c1_g + (c2_g - c1_g) * u),
                            int(c1_b + (c2_b - c1_b) * u),
                        )
                    else:
                        u = (t - 0.5) * 2.0
                        col = (
                            int(c2_r + (c3_r - c2_r) * u),
                            int(c2_g + (c3_g - c2_g) * u),
                            int(c2_b + (c3_b - c2_b) * u),
                        )
                else:
                    col = (
                        int(c1_r + (c2_r - c1_r) * t),
                        int(c1_g + (c2_g - c1_g) * t),
                        int(c1_b + (c2_b - c1_b) * t),
                    )
                strip_data.append(col)

            strip = Image.new("RGB", (span, 1) if mode == "Horizontal" else (1, span))
            strip.putdata(strip_data)
            result = strip.resize((size, size), Image.Resampling.BICUBIC).convert("RGBA")
        else:
            small = 192
            inv = 1.0 / (small - 1)
            c1_r, c1_g, c1_b = c1
            c2_r, c2_g, c2_b = c2
            c3_r, c3_g, c3_b = c3
            dc12_r, dc12_g, dc12_b = c2_r - c1_r, c2_g - c1_g, c2_b - c1_b
            dc23_r, dc23_g, dc23_b = c3_r - c2_r, c3_g - c2_g, c3_b - c2_b
            dc31_r, dc31_g, dc31_b = c1_r - c3_r, c1_g - c3_g, c1_b - c3_b

            buf = bytearray(small * small * 3)
            idx = 0
            hypot = math.hypot
            atan2 = math.atan2
            pi = math.pi
            two_pi_inv = 1.0 / (2.0 * pi)

            for y in range(small):
                ny = y * inv
                dy = ny - 0.5
                for x in range(small):
                    nx = x * inv
                    if mode == "Diagonal":
                        t = (nx + ny) * 0.5
                    elif mode == "Radial":
                        t = hypot(nx - 0.5, dy) * 1.41421356
                        if t > 1.0:
                            t = 1.0
                    else:
                        t = (atan2(dy, nx - 0.5) + pi) * two_pi_inv

                    if use_three:
                        if mode == "Conic Sweep":
                            if t < 0.333333:
                                u = t * 3.0
                                r_v = int(c1_r + dc12_r * u)
                                g_v = int(c1_g + dc12_g * u)
                                b_v = int(c1_b + dc12_b * u)
                            elif t < 0.666667:
                                u = (t - 0.333333) * 3.0
                                r_v = int(c2_r + dc23_r * u)
                                g_v = int(c2_g + dc23_g * u)
                                b_v = int(c2_b + dc23_b * u)
                            else:
                                u = (t - 0.666667) * 3.0
                                if u > 1.0:
                                    u = 1.0
                                r_v = int(c3_r + dc31_r * u)
                                g_v = int(c3_g + dc31_g * u)
                                b_v = int(c3_b + dc31_b * u)
                        else:
                            if t < 0.5:
                                u = t * 2.0
                                r_v = int(c1_r + dc12_r * u)
                                g_v = int(c1_g + dc12_g * u)
                                b_v = int(c1_b + dc12_b * u)
                            else:
                                u = (t - 0.5) * 2.0
                                r_v = int(c2_r + dc23_r * u)
                                g_v = int(c2_g + dc23_g * u)
                                b_v = int(c2_b + dc23_b * u)
                    else:
                        r_v = int(c1_r + dc12_r * t)
                        g_v = int(c1_g + dc12_g * t)
                        b_v = int(c1_b + dc12_b * t)

                    buf[idx] = r_v
                    buf[idx + 1] = g_v
                    buf[idx + 2] = b_v
                    idx += 3

            grad = Image.frombytes("RGB", (small, small), bytes(buf))
            result = grad.resize((size, size), Image.Resampling.BICUBIC).convert("RGBA")

        if len(self._grad_cache) >= 16:
            self._grad_cache.pop(next(iter(self._grad_cache)))
        self._grad_cache[cache_key] = result
        return result

    def _draw_module_shape(
        self,
        draw: ImageDraw.ImageDraw,
        shape: str,
        x0: float,
        y0: float,
        cell: float,
        matrix,
        r: int,
        c: int,
        n: int,
        has_logo: bool,
        unit_poly: list[tuple[float, float]] | None = None,
    ):
        cx = x0 + cell * 0.5
        cy = y0 + cell * 0.5

        if shape == "Squares":
            draw.rectangle([x0, y0, x0 + cell, y0 + cell], fill=255)

        elif shape == "Rounded":
            pad = cell * 0.07
            draw.rounded_rectangle(
                [x0 + pad, y0 + pad, x0 + cell - pad, y0 + cell - pad],
                radius=cell * 0.34,
                fill=255,
            )

        elif shape == "Circles":
            pad = cell * 0.08
            draw.ellipse([x0 + pad, y0 + pad, x0 + cell - pad, y0 + cell - pad], fill=255)

        elif shape == "Diamonds":
            pad = cell * 0.03
            draw.polygon(
                [
                    (cx, y0 + pad),
                    (x0 + cell - pad, cy),
                    (cx, y0 + cell - pad),
                    (x0 + pad, cy),
                ],
                fill=255,
            )

        elif shape in ("Starlight", "Hexagons") and unit_poly is not None:
            draw.polygon([(cx + dx, cy + dy) for dx, dy in unit_poly], fill=255)

        elif shape == "Hearts":
            w = cell * 0.46
            top_y = cy - w * 0.35
            bot_y = cy + w * 0.95
            r_lobe = w * 0.52
            draw.ellipse([cx - w, top_y - r_lobe * 0.5, cx, top_y + r_lobe * 1.3], fill=255)
            draw.ellipse([cx, top_y - r_lobe * 0.5, cx + w, top_y + r_lobe * 1.3], fill=255)
            draw.polygon(
                [(cx - w * 0.96, cy + w * 0.05), (cx + w * 0.96, cy + w * 0.05), (cx, bot_y)],
                fill=255,
            )

        elif shape == "Liquid Bars":
            pad = cell * 0.11
            up = (
                r > 0
                and matrix[r - 1][c]
                and not self._is_finder_eye(r - 1, c, n)
                and not self._in_center_cutout(r - 1, c, n, has_logo)
            )
            dn = (
                r < n - 1
                and matrix[r + 1][c]
                and not self._is_finder_eye(r + 1, c, n)
                and not self._in_center_cutout(r + 1, c, n, has_logo)
            )
            draw.ellipse([x0 + pad, y0 + pad, x0 + cell - pad, y0 + cell - pad], fill=255)
            if up:
                draw.rectangle([x0 + pad, y0, x0 + cell - pad, cy], fill=255)
            if dn:
                draw.rectangle([x0 + pad, cy, x0 + cell - pad, y0 + cell], fill=255)

    @staticmethod
    def _precompute_shape_offsets(shape: str, cell: float) -> list[tuple[float, float]] | None:
        if shape == "Starlight":
            outer = cell * 0.54
            inner = cell * 0.23
            pts = []
            for i in range(8):
                ang = i * (math.pi / 4.0) - (math.pi / 2.0)
                rad = outer if i % 2 == 0 else inner
                pts.append((math.cos(ang) * rad, math.sin(ang) * rad))
            return pts
        if shape == "Hexagons":
            rad = cell * 0.50
            return [
                (rad * math.cos(math.radians(60 * i - 30)), rad * math.sin(math.radians(60 * i - 30)))
                for i in range(6)
            ]
        return None

    def _draw_finder_eye(self, draw: ImageDraw.ImageDraw, style: str, x0: float, y0: float, cell: float):
        s7 = 7.0 * cell
        if style == "Classic":
            draw.rectangle([x0, y0, x0 + s7, y0 + s7], fill=255)
            draw.rectangle([x0 + cell, y0 + cell, x0 + 6 * cell, y0 + 6 * cell], fill=0)
            draw.rectangle([x0 + 2 * cell, y0 + 2 * cell, x0 + 5 * cell, y0 + 5 * cell], fill=255)

        elif style == "Rounded":
            draw.rounded_rectangle([x0, y0, x0 + s7, y0 + s7], radius=cell * 1.8, fill=255)
            draw.rounded_rectangle(
                [x0 + cell, y0 + cell, x0 + 6 * cell, y0 + 6 * cell], radius=cell * 1.2, fill=0
            )
            draw.rounded_rectangle(
                [x0 + 2 * cell, y0 + 2 * cell, x0 + 5 * cell, y0 + 5 * cell],
                radius=cell * 0.85,
                fill=255,
            )

        elif style == "Circle":
            draw.ellipse([x0, y0, x0 + s7, y0 + s7], fill=255)
            draw.ellipse([x0 + cell, y0 + cell, x0 + 6 * cell, y0 + 6 * cell], fill=0)
            draw.ellipse([x0 + 2 * cell, y0 + 2 * cell, x0 + 5 * cell, y0 + 5 * cell], fill=255)

        elif style == "Diamond":
            draw.rounded_rectangle([x0, y0, x0 + s7, y0 + s7], radius=cell * 1.6, fill=255)
            draw.rounded_rectangle(
                [x0 + cell, y0 + cell, x0 + 6 * cell, y0 + 6 * cell], radius=cell * 1.0, fill=0
            )
            cx, cy = x0 + 3.5 * cell, y0 + 3.5 * cell
            r_in = 1.75 * cell
            draw.polygon([(cx, cy - r_in), (cx + r_in, cy), (cx, cy + r_in), (cx - r_in, cy)], fill=255)

    def _render_forged_qr(self, data: str, target_px: int = 1200, is_preview: bool = False) -> Image.Image:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=0,
        )
        qr.add_data(data)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        n = len(matrix)

        logo_mode = self.logo_mode_var.get()
        active_logo = None
        if logo_mode == "Star Forger Logo" and self.star_logo_pil is not None:
            active_logo = self.star_logo_pil
        elif logo_mode == "Custom Image..." and self.custom_logo_pil is not None:
            active_logo = self.custom_logo_pil
        has_logo = active_logo is not None

        caption = self.caption_entry.get().strip()
        quiet_modules = 3.2
        total_modules = n + quiet_modules * 2

        internal_qr_px = 900 if is_preview else max(1400, target_px + 200)
        cell = internal_qr_px / total_modules
        offset = quiet_modules * cell

        extra_bottom = int(internal_qr_px * 0.12) if caption else 0
        canvas_w = internal_qr_px
        canvas_h = internal_qr_px + extra_bottom

        bg_rgb = hex_to_rgb(self.bg_color)
        base_img = Image.new("RGBA", (canvas_w, canvas_h), bg_rgb + (255,))

        # 1. Build Module Mask
        mod_mask = Image.new("L", (internal_qr_px, internal_qr_px), 0)
        mod_draw = ImageDraw.Draw(mod_mask)
        shape = self.module_var.get()
        unit_poly = self._precompute_shape_offsets(shape, cell)

        for r in range(n):
            row_vals = matrix[r]
            y0 = offset + r * cell
            for c in range(n):
                if not row_vals[c]:
                    continue
                if self._is_finder_eye(r, c, n):
                    continue
                if self._in_center_cutout(r, c, n, has_logo):
                    continue
                x0 = offset + c * cell
                self._draw_module_shape(
                    mod_draw, shape, x0, y0, cell, matrix, r, c, n, has_logo, unit_poly
                )

        # 2. Build Finder Eyes Mask
        eye_mask = Image.new("L", (internal_qr_px, internal_qr_px), 0)
        eye_draw = ImageDraw.Draw(eye_mask)
        eye_style = self.eye_style_var.get()
        for er, ec in ((0, 0), (0, n - 7), (n - 7, 0)):
            self._draw_finder_eye(eye_draw, eye_style, offset + ec * cell, offset + er * cell, cell)

        # 3. Composite Gradient onto Modules & Eyes
        grad_rgba = self._build_gradient_image(internal_qr_px)

        if self.custom_eye_color_var.get():
            base_img.paste(grad_rgba, (0, 0), mod_mask)
            eye_fill = Image.new("RGBA", (internal_qr_px, internal_qr_px), hex_to_rgb(self.eye_color) + (255,))
            base_img.paste(eye_fill, (0, 0), eye_mask)
        else:
            combined_mask = ImageChops.lighter(mod_mask, eye_mask)
            base_img.paste(grad_rgba, (0, 0), combined_mask)

        # 4. Embed Center Logo & Optional Backing Badge
        if has_logo:
            logo_max = int(n * cell * 0.24)
            badge_pad = int(logo_max * 0.18)
            cx = internal_qr_px // 2
            cy = internal_qr_px // 2
            badge_mode = self.logo_bg_var.get()

            overlay_draw = ImageDraw.Draw(base_img)
            half_b = (logo_max // 2) + badge_pad
            accent_col = hex_to_rgb(self.eye_color if self.custom_eye_color_var.get() else self.color1)

            if badge_mode == "Circle Badge":
                overlay_draw.ellipse(
                    [cx - half_b, cy - half_b, cx + half_b, cy + half_b],
                    fill=bg_rgb + (255,),
                    outline=accent_col + (255,),
                    width=max(3, int(cell * 0.22)),
                )
            elif badge_mode == "Rounded Badge":
                overlay_draw.rounded_rectangle(
                    [cx - half_b, cy - half_b, cx + half_b, cy + half_b],
                    radius=int(half_b * 0.38),
                    fill=bg_rgb + (255,),
                    outline=accent_col + (255,),
                    width=max(3, int(cell * 0.22)),
                )

            logo_copy = active_logo.copy()
            logo_copy.thumbnail((logo_max, logo_max), Image.Resampling.LANCZOS)
            lx = cx - logo_copy.width // 2
            ly = cy - logo_copy.height // 2
            base_img.paste(logo_copy, (lx, ly), logo_copy)

        # 5. Decorative Outer Frame & Optional Bottom Banner Text
        if self.frame_var.get() or caption:
            frame_mask = Image.new("L", (canvas_w, canvas_h), 0)
            f_draw = ImageDraw.Draw(frame_mask)
            margin = int(cell * 1.1)
            stroke = max(6, int(cell * 0.42))

            if self.frame_var.get():
                f_draw.rounded_rectangle(
                    [margin, margin, canvas_w - margin, canvas_h - margin],
                    radius=int(cell * 2.2),
                    outline=255,
                    width=stroke,
                )

            if caption:
                pill_h = int(extra_bottom * 0.68)
                pill_w = min(
                    canvas_w - margin * 4,
                    max(int(canvas_w * 0.44), len(caption) * int(pill_h * 0.52)),
                )
                px0 = (canvas_w - pill_w) // 2
                py0 = internal_qr_px - int(cell * 0.6)
                f_draw.rounded_rectangle(
                    [px0, py0, px0 + pill_w, py0 + pill_h],
                    radius=pill_h // 2,
                    fill=255,
                )

            if canvas_h == canvas_w:
                full_grad = grad_rgba
            else:
                full_grad = self._build_gradient_image(max(canvas_w, canvas_h)).crop(
                    (0, 0, canvas_w, canvas_h)
                )
            base_img.paste(full_grad, (0, 0), frame_mask)

            if caption:
                txt_draw = ImageDraw.Draw(base_img)
                font_size = int(extra_bottom * 0.40)
                font = self._load_clean_font(font_size)
                pill_center_y = internal_qr_px - int(cell * 0.6) + int(extra_bottom * 0.68) // 2
                txt_draw.text(
                    (canvas_w // 2, pill_center_y),
                    caption,
                    fill=bg_rgb + (255,),
                    font=font,
                    anchor="mm",
                )

        if not is_preview and canvas_w != target_px:
            scale = target_px / float(canvas_w)
            final_size = (target_px, int(canvas_h * scale))
            base_img = base_img.resize(final_size, Image.Resampling.LANCZOS)

        return base_img.convert("RGB")

    def _load_clean_font(self, size: int):
        cached = self._font_cache.get(size)
        if cached is not None:
            return cached
        for font_name in ("segoeuib.ttf", "arialbd.ttf", "calibrib.ttf", "DejaVuSans-Bold.ttf"):
            try:
                f = ImageFont.truetype(font_name, size)
                self._font_cache[size] = f
                return f
            except Exception:
                continue
        f = ImageFont.load_default()
        self._font_cache[size] = f
        return f

    # =========================================================================
    # GENERATE & DOWNLOAD
    # =========================================================================
    def generate_qr(self):
        if self._typing_job is not None:
            self.after_cancel(self._typing_job)
            self._typing_job = None

        link = self.url_entry.get().strip()
        if not link:
            self.status_lbl.configure(text="Paste a URL or text above to forge!", text_color="#F87171")
            return

        try:
            self.current_qr_pil = self._render_forged_qr(link, is_preview=True)
            self._refresh_preview_widget(force=True)
        except Exception as e:
            self.status_lbl.configure(text=f"Render error: {e}", text_color="#F87171")

    def save_qr(self):
        link = self.url_entry.get().strip()
        if not link:
            self.status_lbl.configure(text="Paste a URL first before downloading!", text_color="#F87171")
            return

        res_text = self.res_var.get()
        target_px = 1200
        if "800" in res_text:
            target_px = 800
        elif "2000" in res_text:
            target_px = 2000

        try:
            export_img = self._render_forged_qr(link, target_px=target_px, is_preview=False)
        except Exception as e:
            self.status_lbl.configure(text=f"Render error: {e}", text_color="#F87171")
            return

        ext = self.format_var.get().lower()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"StarForger_{clean_name(link)}_{timestamp}.{ext}"
        save_path = self.download_dir / filename

        try:
            if ext == "jpg":
                export_img.save(save_path, format="JPEG", quality=96, subsampling=0)
            else:
                export_img.save(save_path, format="PNG", optimize=True)
            self.status_lbl.configure(text=f"Saved ({target_px}px): {filename}", text_color="#34D399")
        except Exception as e:
            self.status_lbl.configure(text=f"Save failed: {e}", text_color="#F87171")


if __name__ == "__main__":
    app = StarForgerApp()
    app.mainloop()