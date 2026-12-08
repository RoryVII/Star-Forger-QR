from datetime import datetime
import math
import os
from pathlib import Path
import re
import sys
import tkinter as tk
from tkinter import colorchooser, filedialog
import webbrowser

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


def lerp_color(c1: tuple, c2: tuple, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def prepare_transparent_star(img_path: Path) -> Image.Image | None:
    """Loads the star image, knocks out pure/near-white background smoothly, and crops tight."""
    if not img_path.exists():
        return None
    try:
        img = Image.open(img_path).convert("RGBA")
        datas = img.getdata()
        new_data = []
        for r, g, b, a in datas:
            # Measure distance from pure white to create smooth anti-aliased alpha edges
            whiteness = min(r, g, b)
            max_c = max(r, g, b)
            saturation = max_c - whiteness
            if whiteness > 246 and saturation < 10:
                new_data.append((r, g, b, 0))
            elif whiteness > 232 and saturation < 18:
                fade = int(a * ((246 - whiteness) / 14.0))
                new_data.append((r, g, b, max(0, min(255, fade))))
            else:
                new_data.append((r, g, b, a))
        img.putdata(new_data)
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        return img
    except Exception:
        return None


class StarForgerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Star Forger - QR Generator by Rory")
        self.geometry("1040x760")
        self.minsize(960, 700)
        self.configure(fg_color=BG_MAIN)

        # Locate & process logo
        self.star_logo_pil = self._load_brand_logo()
        self._set_window_icon()
        self.after(200, self._apply_exe_icon)

        # State
        default_dl = Path.home() / "Downloads"
        self.download_dir = default_dl if default_dl.exists() else Path.home()
        self.custom_logo_pil: Image.Image | None = None
        self.custom_logo_name = "None"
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
        self.label_var = ctk.StringVar(value="")
        self.format_var = ctk.StringVar(value="PNG")
        self.res_var = ctk.StringVar(value="1200px (HD)")

        self._build_ui()
        # Generate an immediate showcase QR on startup
        self.url_entry.insert(0, "https://github.com/RoryVII")
        self.apply_preset("Prismatic Star")

    def _load_brand_logo(self) -> Image.Image | None:
        candidates = [
            "logo.png",
            "Gemini_Generated_Image_apm59vapm59vapm5.png",
        ]
        for name in candidates:
            p = resource_path(name)
            img = prepare_transparent_star(p)
            if img is not None:
                return img
        return None

    def _set_window_icon(self):
        if self.star_logo_pil is not None:
            try:
                icon_img = self.star_logo_pil.resize((64, 64), Image.Resampling.LANCZOS)
                self._tk_icon = tk.PhotoImage(data=self._pil_to_png_bytes(icon_img))
                self.wm_iconphoto(True, self._tk_icon)
            except Exception:
                pass
    def _apply_exe_icon(self):
        ico_path = resource_path("logo.ico")
        if ico_path.exists():
            try:
                self.iconbitmap(str(ico_path))
            except Exception:
                pass

    @staticmethod
    def _pil_to_png_bytes(img: Image.Image) -> bytes:
        import io
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    # =========================================================================
    # UI LAYOUT
    # =========================================================================
    def _build_ui(self):
        # --- TOP HEADER BAR ---
        header = ctk.CTkFrame(
            self, fg_color=BG_CARD, corner_radius=16,
            border_width=1, border_color=BORDER_WARM
        )
        header.pack(fill="x", padx=20, pady=(16, 10))

        header_inner = ctk.CTkFrame(header, fg_color="transparent")
        header_inner.pack(fill="x", padx=18, pady=12)

        # Brand Logo
        if self.star_logo_pil is not None:
            ctk_logo = ctk.CTkImage(
                light_image=self.star_logo_pil,
                dark_image=self.star_logo_pil,
                size=(50, 50),
            )
            ctk.CTkLabel(header_inner, image=ctk_logo, text="").pack(
                side="left", padx=(0, 14)
            )

        title_col = ctk.CTkFrame(header_inner, fg_color="transparent")
        title_col.pack(side="left")

        ctk.CTkLabel(
            title_col,
            text="Star Forger - QR Generator by Rory",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=TEXT_CREAM,
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="Artisanal Multi-Gradient & Vector Shape QR Studio",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).pack(anchor="w")

        # "Buy Me A Coffee? :3" Warm Yellow-Orange Button (anchored far right)
        coffee_btn = ctk.CTkButton(
            header_inner,
            text="Buy Me A Coffee? :3",
            height=40,
            corner_radius=20,
            fg_color=ACCENT_GOLD,
            hover_color=ACCENT_GOLD_HVR,
            text_color="#1C1008",
            border_width=2,
            border_color="#FDE68A",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: webbrowser.open(COFFEE_URL),
        )
        coffee_btn.pack(side="right", padx=(10, 0))

        # Support note sitting directly to the left of the button, pointing right at it
        support_lbl = ctk.CTkLabel(
            header_inner,
            text="Enjoying the app? If you'd like to\nsupport my journey, you can right here  ───►",
            justify="right",
            font=ctk.CTkFont(size=11, slant="italic"),
            text_color=TEXT_MUTED,
        )
        support_lbl.pack(side="right", padx=(12, 2))
        
        # --- MAIN WORKSPACE (2 COLUMNS) ---
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.pack(fill="both", expand=True, padx=20, pady=(0, 16))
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

        self._build_controls(controls_card)

        # RIGHT COLUMN: Live Preview & Export Dock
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
        self._section_title(parent, "1. Destination Link or Text", "Press Enter or Forge")
        url_row = ctk.CTkFrame(parent, fg_color="transparent")
        url_row.pack(fill="x", padx=14, pady=(0, 6))

        self.url_entry = ctk.CTkEntry(
            url_row,
            placeholder_text="Paste your link here (https://...)...",
            height=42,
            corner_radius=10,
            fg_color=BG_INPUT,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<Return>", lambda e: self.generate_qr())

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
        ).pack(side="right")

        # 2. One-Click Designer Presets
        self._section_title(parent, "2. Forge Theme Presets", "Instant creative styles")
        preset_grid = ctk.CTkFrame(parent, fg_color="transparent")
        preset_grid.pack(fill="x", padx=14, pady=(0, 6))
        for idx, name in enumerate(PRESETS.keys()):
            r, c = divmod(idx, 4)
            preset_grid.grid_columnconfigure(c, weight=1)
            btn = ctk.CTkButton(
                preset_grid,
                text=name,
                height=32,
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

        ctk.CTkLabel(grad_row, text="Gradient Flow:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)).pack(side="left")
        grad_menu = ctk.CTkOptionMenu(
            grad_row,
            variable=self.grad_var,
            values=["Diagonal", "Horizontal", "Vertical", "Radial", "Conic Sweep", "Solid"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            width=145,
            command=lambda _: self.generate_qr(),
        )
        grad_menu.pack(side="left", padx=(8, 14))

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
        ).pack(side="left")

        # Color Swatch Pickers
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
            swatch_frame.grid_columnconfigure(idx, weight=1)
            cell = ctk.CTkFrame(swatch_frame, fg_color="transparent")
            cell.grid(row=0, column=idx, padx=6, pady=8)
            ctk.CTkLabel(cell, text=label, font=ctk.CTkFont(size=11), text_color=TEXT_MUTED).pack()
            b = ctk.CTkButton(
                cell,
                text=col.upper(),
                width=82,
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
            b.pack(pady=(3, 0))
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

        ctk.CTkLabel(shape_box, text="Data Dots:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)).grid(
            row=0, column=0, sticky="w", pady=4
        )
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
            width=155,
            command=lambda _: self.generate_qr(),
        ).grid(row=0, column=1, padx=(8, 20), pady=4, sticky="w")

        ctk.CTkLabel(shape_box, text="Corner Eyes:", text_color=TEXT_CREAM, font=ctk.CTkFont(size=12)).grid(
            row=0, column=2, sticky="w", pady=4
        )
        ctk.CTkOptionMenu(
            shape_box,
            variable=self.eye_style_var,
            values=["Rounded", "Circle", "Diamond", "Classic"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            width=140,
            command=lambda _: self.generate_qr(),
        ).grid(row=0, column=3, padx=(8, 0), pady=4, sticky="w")

        # 5. Center Emblem & Decorative Frame
        self._section_title(parent, "5. Center Emblem & Outer Frame", "High error-correction safe")

        logo_row = ctk.CTkFrame(parent, fg_color="transparent")
        logo_row.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkOptionMenu(
            logo_row,
            variable=self.logo_mode_var,
            values=["Star Forger Logo", "Custom Image...", "No Center Logo"],
            fg_color=BG_INPUT,
            button_color=ACCENT_PRIMARY,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color=BG_CARD,
            width=170,
            command=self._on_logo_mode_change,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkOptionMenu(
            logo_row,
            variable=self.logo_bg_var,
            values=["Circle Badge", "Rounded Badge", "Clean Cutout"],
            fg_color=BG_INPUT,
            button_color=BORDER_WARM,
            button_hover_color=ACCENT_PRIMARY,
            dropdown_fg_color=BG_CARD,
            width=145,
            command=lambda _: self.generate_qr(),
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            logo_row,
            text="Upload Icon",
            width=95,
            height=28,
            corner_radius=8,
            fg_color=BG_INPUT,
            hover_color=BORDER_WARM,
            border_width=1,
            border_color=BORDER_WARM,
            font=ctk.CTkFont(size=12),
            command=self.upload_custom_logo,
        ).pack(side="left")

        frame_row = ctk.CTkFrame(parent, fg_color="transparent")
        frame_row.pack(fill="x", padx=14, pady=(4, 16))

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
        ).pack(side="left", padx=(0, 14))

        self.caption_entry = ctk.CTkEntry(
            frame_row,
            placeholder_text="Optional bottom badge text (e.g. SCAN ME)",
            height=32,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_WARM,
            text_color=TEXT_CREAM,
        )
        self.caption_entry.pack(side="left", fill="x", expand=True)
        self.caption_entry.bind("<KeyRelease>", lambda e: self.generate_qr())

    def _build_preview_panel(self, parent):
        ctk.CTkLabel(
            parent,
            text="Live Forge Preview",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=ACCENT_GOLD,
        ).pack(pady=(14, 6))

        # Preview Canvas Stage
        self.preview_stage = ctk.CTkFrame(
            parent,
            fg_color=BG_MAIN,
            corner_radius=16,
            border_width=1,
            border_color=BORDER_WARM,
            width=330,
            height=345,
        )
        self.preview_stage.pack(padx=18, pady=4, fill="both", expand=True)
        self.preview_stage.pack_propagate(False)

        self.qr_preview_lbl = ctk.CTkLabel(
            self.preview_stage,
            text="Forging preview...",
            text_color=TEXT_MUTED,
        )
        self.qr_preview_lbl.place(relx=0.5, rely=0.5, anchor="center")

        # Export Settings Card
        export_box = ctk.CTkFrame(parent, fg_color=BG_INPUT, corner_radius=12)
        export_box.pack(fill="x", padx=18, pady=(10, 10))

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
        )
        self.path_lbl.pack(side="left", padx=6, fill="x", expand=True)

        ctk.CTkButton(
            dir_row,
            text="Browse",
            width=68,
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
            width=150,
        ).pack(side="right")

        # Download Button
        self.download_btn = ctk.CTkButton(
            parent,
            text="Download Forged QR",
            height=46,
            corner_radius=12,
            fg_color=SUCCESS_GREEN,
            hover_color=SUCCESS_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.save_qr,
        )
        self.download_btn.pack(fill="x", padx=18, pady=(2, 4))

        self.status_lbl = ctk.CTkLabel(
            parent,
            text="Defaults to your Downloads folder",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
        )
        self.status_lbl.pack(pady=(0, 12))

    # =========================================================================
    # INTERACTION HANDLERS
    # =========================================================================
    @staticmethod
    def _ideal_text_color(hex_col: str) -> str:
        r, g, b = hex_to_rgb(hex_col)
        lum = (0.299 * r + 0.587 * g + 0.114 * b)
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

        for k, val in [("c1", self.color1), ("c2", self.color2), ("c3", self.color3), ("eye", self.eye_color), ("bg", self.bg_color)]:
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
        return s if len(s) <= 28 else f"...{s[-25:]}"

    def browse_folder(self):
        selected = filedialog.askdirectory(initialdir=self.download_dir)
        if selected:
            self.download_dir = Path(selected)
            self.path_lbl.configure(text=self._short_path(self.download_dir))
            self.status_lbl.configure(text="Download destination updated.", text_color=ACCENT_GOLD)

    # =========================================================================
    # CUSTOM VECTOR & MULTI-GRADIENT QR RENDERING ENGINE
    # =========================================================================
    @staticmethod
    def _is_finder_eye(r: int, c: int, n: int) -> bool:
        if r < 7 and c < 7:
            return True
        if r < 7 and c >= n - 7:
            return True
        if r >= n - 7 and c < 7:
            return True
        return False

    def _in_center_cutout(self, r: int, c: int, n: int, has_logo: bool) -> bool:
        if not has_logo or self.logo_bg_var.get() != "Clean Cutout":
            return False
        center = (n - 1) / 2.0
        radius = n * 0.135
        return abs(r - center) <= radius and abs(c - center) <= radius

    def _build_gradient_image(self, size: int) -> Image.Image:
        """Generates a smooth multi-stop RGB gradient surface."""
        small = 320
        grad = Image.new("RGB", (small, small))
        px = grad.load()

        c1 = hex_to_rgb(self.color1)
        c2 = hex_to_rgb(self.color2)
        c3 = hex_to_rgb(self.color3)
        mode = self.grad_var.get()
        use_three = self.use_c3_var.get()

        for y in range(small):
            ny = y / (small - 1)
            for x in range(small):
                nx = x / (small - 1)
                if mode == "Solid":
                    t = 0.0
                elif mode == "Horizontal":
                    t = nx
                elif mode == "Vertical":
                    t = ny
                elif mode == "Diagonal":
                    t = (nx + ny) / 2.0
                elif mode == "Radial":
                    dx, dy = nx - 0.5, ny - 0.5
                    t = min(1.0, math.hypot(dx, dy) / 0.7071)
                elif mode == "Conic Sweep":
                    angle = math.atan2(ny - 0.5, nx - 0.5)
                    t = (angle + math.pi) / (2.0 * math.pi)
                else:
                    t = nx

                if mode == "Solid":
                    col = c1
                elif use_three:
                    if mode == "Conic Sweep":
                        # Seamless wrap-around 3-color wheel
                        if t < 0.333:
                            col = lerp_color(c1, c2, t / 0.333)
                        elif t < 0.666:
                            col = lerp_color(c2, c3, (t - 0.333) / 0.333)
                        else:
                            col = lerp_color(c3, c1, (t - 0.666) / 0.334)
                    else:
                        if t < 0.5:
                            col = lerp_color(c1, c2, t * 2.0)
                        else:
                            col = lerp_color(c2, c3, (t - 0.5) * 2.0)
                else:
                    col = lerp_color(c1, c2, t)

                px[x, y] = col

        return grad.resize((size, size), Image.Resampling.BICUBIC)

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
    ):
        cx = x0 + cell / 2.0
        cy = y0 + cell / 2.0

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
            pts = [
                (cx, y0 + pad),
                (x0 + cell - pad, cy),
                (cx, y0 + cell - pad),
                (x0 + pad, cy),
            ]
            draw.polygon(pts, fill=255)

        elif shape == "Starlight":
            # 4-point prismatic star inspired by the Star Forger crystal!
            outer = cell * 0.54
            inner = cell * 0.23
            pts = []
            for i in range(8):
                ang = i * (math.pi / 4.0) - (math.pi / 2.0)
                rad = outer if i % 2 == 0 else inner
                pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
            draw.polygon(pts, fill=255)

        elif shape == "Hexagons":
            rad = cell * 0.50
            pts = []
            for i in range(6):
                ang = math.radians(60 * i - 30)
                pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
            draw.polygon(pts, fill=255)

        elif shape == "Hearts":
            # Crisp geometric heart module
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
            # Rounded outer cushion + crisp diamond core
            draw.rounded_rectangle([x0, y0, x0 + s7, y0 + s7], radius=cell * 1.6, fill=255)
            draw.rounded_rectangle(
                [x0 + cell, y0 + cell, x0 + 6 * cell, y0 + 6 * cell], radius=cell * 1.0, fill=0
            )
            cx, cy = x0 + 3.5 * cell, y0 + 3.5 * cell
            r_in = 1.75 * cell
            draw.polygon([(cx, cy - r_in), (cx + r_in, cy), (cx, cy + r_in), (cx - r_in, cy)], fill=255)

    def _render_forged_qr(self, data: str, target_px: int = 1200) -> Image.Image:
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,  # Max 30% recovery for logos & shapes
            box_size=10,
            border=0,
        )
        qr.add_data(data)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        n = len(matrix)

        # Pick active logo
        logo_mode = self.logo_mode_var.get()
        active_logo = None
        if logo_mode == "Star Forger Logo" and self.star_logo_pil is not None:
            active_logo = self.star_logo_pil
        elif logo_mode == "Custom Image..." and self.custom_logo_pil is not None:
            active_logo = self.custom_logo_pil
        has_logo = active_logo is not None

        # Super-sample at high internal resolution for razor-sharp anti-aliased vectors
        caption = self.caption_entry.get().strip()
        quiet_modules = 3.2
        total_modules = n + quiet_modules * 2
        internal_qr_px = 1400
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

        for r in range(n):
            for c in range(n):
                if not matrix[r][c]:
                    continue
                if self._is_finder_eye(r, c, n):
                    continue
                if self._in_center_cutout(r, c, n, has_logo):
                    continue
                x0 = offset + c * cell
                y0 = offset + r * cell
                self._draw_module_shape(mod_draw, shape, x0, y0, cell, matrix, r, c, n, has_logo)

        # 2. Build Finder Eyes Mask
        eye_mask = Image.new("L", (internal_qr_px, internal_qr_px), 0)
        eye_draw = ImageDraw.Draw(eye_mask)
        eye_style = self.eye_style_var.get()
        for er, ec in [(0, 0), (0, n - 7), (n - 7, 0)]:
            self._draw_finder_eye(eye_draw, eye_style, offset + ec * cell, offset + er * cell, cell)

        # 3. Composite Gradient onto Modules & Eyes
        grad_rgb = self._build_gradient_image(internal_qr_px).convert("RGBA")

        if self.custom_eye_color_var.get():
            base_img.paste(grad_rgb, (0, 0), mod_mask)
            eye_fill = Image.new("RGBA", (internal_qr_px, internal_qr_px), hex_to_rgb(self.eye_color) + (255,))
            base_img.paste(eye_fill, (0, 0), eye_mask)
        else:
            combined_mask = ImageChops.lighter(mod_mask, eye_mask)
            base_img.paste(grad_rgb, (0, 0), combined_mask)

        # 4. Embed Center Logo & Optional Backing Badge
        if has_logo:
            logo_max = int(n * cell * 0.24)
            badge_pad = int(logo_max * 0.18)
            cx = int(internal_qr_px / 2)
            cy = int(internal_qr_px / 2)
            badge_mode = self.logo_bg_var.get()

            overlay_draw = ImageDraw.Draw(base_img)
            half_b = (logo_max // 2) + badge_pad
            accent_col = hex_to_rgb(self.eye_color if self.custom_eye_color_var.get() else self.color1)

            if badge_mode == "Circle Badge":
                overlay_draw.ellipse(
                    [cx - half_b, cy - half_b, cx + half_b, cy + half_b],
                    fill=bg_rgb + (255,),
                    outline=accent_col + (255,),
                    width=max(4, int(cell * 0.22)),
                )
            elif badge_mode == "Rounded Badge":
                overlay_draw.rounded_rectangle(
                    [cx - half_b, cy - half_b, cx + half_b, cy + half_b],
                    radius=int(half_b * 0.38),
                    fill=bg_rgb + (255,),
                    outline=accent_col + (255,),
                    width=max(4, int(cell * 0.22)),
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
            stroke = max(8, int(cell * 0.42))

            if self.frame_var.get():
                f_draw.rounded_rectangle(
                    [margin, margin, canvas_w - margin, canvas_h - margin],
                    radius=int(cell * 2.2),
                    outline=255,
                    width=stroke,
                )

            if caption:
                pill_h = int(extra_bottom * 0.68)
                pill_w = min(canvas_w - margin * 4, max(int(canvas_w * 0.44), len(caption) * int(pill_h * 0.52)))
                px0 = (canvas_w - pill_w) // 2
                py0 = internal_qr_px - int(cell * 0.6)
                f_draw.rounded_rectangle(
                    [px0, py0, px0 + pill_w, py0 + pill_h],
                    radius=pill_h // 2,
                    fill=255,
                )

            full_grad = self._build_gradient_image(max(canvas_w, canvas_h)).crop((0, 0, canvas_w, canvas_h)).convert("RGBA")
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

        # Downsample cleanly with LANCZOS for crisp final output
        if canvas_w != target_px:
            scale = target_px / float(canvas_w)
            final_size = (target_px, int(canvas_h * scale))
            base_img = base_img.resize(final_size, Image.Resampling.LANCZOS)

        return base_img.convert("RGB")

    @staticmethod
    def _load_clean_font(size: int):
        for font_name in ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf", "DejaVuSans-Bold.ttf"]:
            try:
                return ImageFont.truetype(font_name, size)
            except Exception:
                continue
        return ImageFont.load_default()

    # =========================================================================
    # GENERATE & DOWNLOAD
    # =========================================================================
    def generate_qr(self):
        link = self.url_entry.get().strip()
        if not link:
            self.status_lbl.configure(text="Paste a URL or text above to forge!", text_color="#F87171")
            return

        res_text = self.res_var.get()
        target_px = 1200
        if "800" in res_text:
            target_px = 800
        elif "2000" in res_text:
            target_px = 2000

        try:
            self.current_qr_pil = self._render_forged_qr(link, target_px=target_px)
            # Scale proportionally for preview card
            w, h = self.current_qr_pil.size
            max_disp = 295
            scale = min(max_disp / w, max_disp / h)
            disp_size = (int(w * scale), int(h * scale))

            ctk_img = ctk.CTkImage(
                light_image=self.current_qr_pil,
                dark_image=self.current_qr_pil,
                size=disp_size,
            )
            self.qr_preview_lbl.configure(image=ctk_img, text="")
        except Exception as e:
            self.status_lbl.configure(text=f"Render error: {e}", text_color="#F87171")

    def save_qr(self):
        link = self.url_entry.get().strip()
        if not link:
            self.status_lbl.configure(text="Paste a URL first before downloading!", text_color="#F87171")
            return

        # Re-render at exact chosen export resolution right before saving
        self.generate_qr()
        if self.current_qr_pil is None:
            return

        ext = self.format_var.get().lower()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"StarForger_{clean_name(link)}_{timestamp}.{ext}"
        save_path = self.download_dir / filename

        try:
            if ext == "jpg":
                self.current_qr_pil.save(save_path, format="JPEG", quality=96, subsampling=0)
            else:
                self.current_qr_pil.save(save_path, format="PNG", optimize=True)
            self.status_lbl.configure(text=f"Saved: {filename}", text_color="#34D399")
        except Exception as e:
            self.status_lbl.configure(text=f"Save failed: {e}", text_color="#F87171")


if __name__ == "__main__":
    app = StarForgerApp()
    app.mainloop()