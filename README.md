<div align="center">
  <img src="logo.png" alt="Star Forger Logo" width="110" />

  # ✨ Star Forger — Free QR Generator By RA
  **Artisanal Multi-Gradient & Vector Shape QR Studio by [Ramzi Azar (RA)](https://github.com/RoryVII)**

  [![Download Latest .EXE](https://img.shields.io/badge/⬇_Download_Windows_App-StarForger--QR.exe-EA580C?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/RoryVII/Star-Forger-QR/releases/latest/download/StarForger-QR.exe)
  [![Buy Me A Coffee](https://img.shields.io/badge/☕_Buy_Me_A_Coffee%3F_:3-Support_My_Journey-F59E0B?style=for-the-badge)](https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA)
</div>

---

## 🔥 Overview

**Star Forger** is an entirely free standalone desktop QR design studio built in Python. Instead of plain black-and-white blocks or locked paywalls, forge custom high-resolution QR codes locally with multi-stop gradients, custom vector data dots, styled corner eyes, and embedded center logos—packed into **one portable `.exe`** with zero installation required.

<div align="center">
  <img src="screenshot.png" alt="Star Forger App Screenshot" width="820" />
</div>

---

## 🚀 Quick Download (No Python Required!)

Want to just run the app without downloading source files or installing Python?

1. Click **[Download `StarForger-QR.exe` (Latest Release)](https://github.com/RoryVII/Star-Forger-QR/releases/latest/download/StarForger-QR.exe)**.
2. Double-click **`StarForger-QR.exe`** and start forging!
   > *Note: Because this is an independent open-source `.exe` without a paid Microsoft corporate certificate, Windows SmartScreen may show a blue "Windows protected your PC" prompt on first launch. Click **More info → Run anyway**.*

---

## 🎨 Features

- **8 Vector Data Shapes:** *Starlight (4-Point Crystal Stars)*, *Diamonds*, *Hearts*, *Hexagons*, *Liquid Bars*, *Circles*, *Rounded*, and *Classic Squares*.
- **4 Custom Corner Eye Styles:** *Rounded*, *Circle Bullseye*, *Diamond*, and *Classic* with independent accent color control.
- **Multi-Stop Gradient Engine:** *Diagonal*, *Horizontal*, *Vertical*, *Radial Burst*, *Conic Rainbow Sweep*, and *3-Color Tri-Stop* blends + **8 One-Click Forge Presets**.
- **Center Logo & Framing:** Embed the Star Forger crystal or upload your own PNG/JPG emblem with high (`30%`) error-correction safety, decorative border frames, and custom bottom pill captions (e.g., `SCAN ME`).
- **Up to 4K Print Export:** Save directly to your `Downloads` folder (or browse anywhere) in crisp **PNG** or **JPG** up to `2000px`.

---

## 🛠️ Run From Source (For Developers)

If you want to tweak the code or build it yourself:

```bash
git clone [https://github.com/RoryVII/Star-Forger-QR.git](https://github.com/RoryVII/Star-Forger-QR.git)
cd Star-Forger-QR
pip install -r requirements.txt
python app.py
```

### Build the Standalone `.exe`

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --clean --collect-all customtkinter --add-data "logo.png;." --icon="logo.ico" --name "StarForger-QR" app.py
```

---

## 🙏 Acknowledgments

Built with assistance from Google Gemini (code, GUI polish, and app icon generation).

## 💛 Support

If you find **Star Forger** useful and would like to support my journey, you can **[Buy Me A Coffee? :3](https://www.paypal.com/ncp/payment/VT3V6ALUF2UQA)**!
