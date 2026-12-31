# Krita 3D Studio
*by: tyisuscorp*

<p align="center">
  <img src="docs/preview.png" alt="Krita 3D Studio Preview" width="100%">
</p>

An advanced 3D viewport docker and floating studio window for Krita featuring procedural articulated wooden mannequins, `.OBJ` and rigged `.GLB` character support (including skeletal skinning and Shape Keys/morph targets), 3D transform gizmos, a dedicated **3-camera system with Head POV**, real-time optical lens FX, pose/scene management, and transparent HD canvas rendering.

---

## 🎨 Compatibility with Krita Simple Mode
Krita 3D Studio was engineered to blend seamlessly with **[Krita Simple Mode](https://github.com/tyisuscorp67/krita-simple-mode)**:
- **Unified Visual Identity:** Designed with matching dark capsule containers, clean borders, and warm amber accents (`#c97318`).
- **Integration API & Theme Hooks:** Exposes `STUDIO_THEME`, `apply_studio_theme()`, `create_studio_workspace()`, and `open_3d_studio_window()` so Krita Simple Mode can directly embed the 3D canvas or trigger the floating studio dialog from its custom interface.

---

## ✨ Features
- **Articulated Mannequins & Models:** Procedural male and female wooden mannequins with morphable proportions, static `.OBJ` meshes, and rigged `.GLB` characters with textures and facial/body Shape Keys.
- **Dynamic Assets Directory:** Drop any `.glb` or `.gltf` model into `krita_3d_studio/assets/` and it will automatically appear in the **+ Add** dropdown menu on startup.
- **3-Camera Setup with Head POV:**
  - **Cam 1 & Cam 2:** Free orbit cameras with dedicated FOV and transform settings.
  - **Cam 3 (Head POV):** First-person perspective anchored directly to the character's head bone with automatic head mesh hiding (supporting both procedural mannequins and rigged GLBs), bone selection, and customizable eye offsets.
- **Real-Time Optical Lens FX:** Hardware-accelerated Fisheye, Circle Frame, Bokeh Depth-of-Field (DoF) with Auto-Focus, and Chromatic Aberration.
- **Direct Canvas Export:** High-resolution transparent FBO rendering sent directly to a new paint layer on the active Krita document.
- **Scene & Pose Management:** Save and load complete scenes or individual bone poses in lightweight JSON format.
- **Bilingual Core:** Automatically detects Krita's locale (English / Spanish) for all internal UI labels.

---

## 🖥️ System Requirements

> **No external dependencies:** Pure Python + PyQt5 + OpenGL built into Krita. No Blender, NumPy, or pip packages required.

### Minimum
- **Software:** Krita **5.0+** (5.2+ recommended) with Python scripting enabled.
- **Operating System:** Linux (native, AppImage, Flatpak), Windows 10/11 (64-bit), or macOS 11+.
- **Processor (CPU):** Dual-core 64-bit CPU (Intel Core i3 / AMD Ryzen 3 or equivalent).
- **Memory (RAM):** **4 GB** (sufficient for Krita, procedural mannequins, and lightweight models).
- **Graphics (GPU):** Dedicated or integrated GPU with **OpenGL 2.1 / 3.0+** and Framebuffer Object (FBO) support (Canvas Graphics Acceleration enabled in *Settings → Configure Krita → Display*).

### Recommended
- **Processor (CPU):** Quad-core or higher modern CPU with strong single-core performance (Intel Core i5 / AMD Ryzen 5 or better).  
  *Note: GLB skeletal skinning and morph deformations run on the CPU via pure Python; faster single-thread speeds provide smoother real-time posing.*
- **Memory (RAM):** **8 GB – 16 GB+** (recommended when handling 2K–4K Krita canvases, textured GLB models, or multi-character scenes).
- **Graphics (GPU):** Dedicated GPU or modern integrated graphics (Intel Iris Xe / AMD Radeon Vega / NVIDIA GTX / RTX) with **OpenGL 3.3+** for smooth real-time post-FX supersampling and instant HD FBO export.
- **Target Model Polycount:** Keep `.GLB` models around **2,000 to 30,000 triangles** with `1024×1024` or `2048×2048` textures for a smooth 60 FPS viewport experience.

---

## 📦 Installation
1. Click **Code → Download ZIP** on this repository.
2. In Krita, navigate to **Tools → Scripts → Import Python Plugin from File...** and select the downloaded `.zip`.
3. Restart Krita, go to **Settings → Configure Krita → Python Plugin Manager**, and enable **3D Studio**.
4. Activate the docker in **Settings → Dockers → 3D Studio** (or launch the floating studio window from **Tools → Scripts → 3D Studio**).

---

## 📄 License
Released under the [Apache-2.0 License](LICENSE).
