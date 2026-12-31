# Krita 3D Studio
*by:tyisuscorp*

3D viewport docker & floating studio window for Krita with articulated wooden mannequins, `.OBJ` and rigged `.GLB` support (including Shape Keys/morphs), 3D transform gizmos, **3 cameras (Cam 1, Cam 2 & Camera 3 Head POV)**, lens post-FX (Bokeh, Fisheye, Chromatic Aberration), scene/pose saving, and transparent HD canvas rendering. Automatically adapts to Krita's language (English / Español).

---

## 🎨 Compatibility with Krita Simple Mode / Compatibilidad con Simple Mode
This addon was designed to integrate seamlessly with **[Krita Simple Mode](https://github.com/tyisuscorp67/krita-simple-mode)**:
- **Matching Visual Aesthetics:** Built with the same dark capsule UI design, clean borders, and warm amber accents (`#c97318`).
- **Integration API & Theme Hooks:** Exports `STUDIO_THEME`, `apply_studio_theme()`, `create_studio_workspace()`, and `open_3d_studio_window()` so Simple Mode can embed the 3D canvas or launch the floating studio window directly from its toolbar.

> *Este complemento fue diseñado para integrarse a la perfección con **[Krita Simple Mode](https://github.com/tyisuscorp67/krita-simple-mode)**: comparte la misma estética visual de cápsulas oscuras con acento ámbar y expone funciones listas para incrustar el visor 3D o abrir la ventana del estudio desde la interfaz de Simple Mode.*

---

## Features / Características
- **Mannequins & Models:** Procedural articulated male/female mannequins, `.OBJ` meshes, and rigged `.GLB` characters with morph targets (Shape Keys) and textures.
- **Dynamic `assets/` folder:** Drop any `.glb` or `.gltf` file into `krita_3d_studio/assets/` and it will automatically appear in the **+ Add (`+ Añadir`)** menu.
- **3-Camera System + Head POV:** Two free orbit cameras (**Cam 1**, **Cam 2**) plus **Cam 3 (POV)** positioned from the character's head bone (with optional head hiding for mannequin & `.GLB`, bone selector, and forward/height offsets).
- **Camera Lens FX & HD Export:** Real-time Fisheye, Circle Frame, Bokeh (DoF) with Auto-Focus, Chromatic Aberration, and transparent-background HD rendering directly to a new Krita paint layer.
- **Modern Dark UI & Theme Hooks:** Compact rounded dark interface with amber accents (`STUDIO_THEME`, `apply_studio_theme()`, `create_studio_workspace()` for external UI integration).

---

## System Requirements / Requisitos del PC

> **No external dependencies required:** Everything runs in pure Python + PyQt5 + OpenGL built into Krita (no Blender, NumPy, or pip packages needed).  
> **Sin dependencias externas:** Todo funciona con Python, PyQt5 y OpenGL incluidos en Krita (no requiere instalar Blender, NumPy ni paquetes extra).

### Minimum / Mínimos
- **Software:** Krita **5.0+** (5.2+ recommended) with Python plugin support enabled.
- **OS / Sistema Operativo:** Linux (native, AppImage or Flatpak), Windows 10/11 (64-bit), or macOS 11+.
- **CPU / Procesador:** Dual-core 64-bit processor (Intel Core i3 / AMD Ryzen 3 or equivalent).
- **RAM:** **4 GB** (for Krita + procedural mannequins or low-poly `.GLB` models).
- **GPU / Gráficos:** Dedicated or integrated GPU with **OpenGL 2.1 / 3.0+** support and **Framebuffer Objects (FBO)** (hardware acceleration enabled in *Settings → Configure Krita → Display*).

### Recommended / Recomendados
- **CPU / Procesador:** Quad-core+ modern CPU with strong single-core performance (Intel Core i5 / AMD Ryzen 5 or higher). *`.GLB` skeletal skinning and shape-key deformation run on the CPU in pure Python, so faster single-thread speed gives smoother posing.*
- **RAM:** **8 GB – 16 GB+** (recommended when working with high-resolution Krita canvases 2K–4K, textured `.GLB` models, or multiple characters in one scene).
- **GPU / Gráficos:** Dedicated GPU or modern integrated GPU (Intel Iris Xe / AMD Radeon Vega / NVIDIA GTX / RTX) with **OpenGL 3.3+** for smooth real-time post-FX (Bokeh, Fisheye, Supersampling) and fast HD FBO export.
- **Model Polycount Tip / Modelos recomendados:** Keep `.GLB` characters around **2,000 – 30,000 triangles** with `1024×1024` or `2048×2048` textures for fluid 60 FPS interaction.

---

## Installation / Instalación
1. Click **Code → Download ZIP** on this repository.
2. In Krita, go to **Tools → Scripts → Import Python Plugin from File...** (*Herramientas → Guiones → Importar complemento de Python desde archivo...*) and select the downloaded `.zip`.
3. Restart Krita and enable **3D Studio** in **Settings → Configure Krita → Python Plugin Manager**, then activate the docker in **Settings → Dockers → 3D Studio**.
