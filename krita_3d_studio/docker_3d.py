import os
import json
import math
import ctypes
from krita import DockWidget, Krita
from PyQt5.QtCore import Qt, QByteArray, QObject, QLocale, pyqtSignal
from PyQt5.QtGui import (
    QImage, QSurfaceFormat, QMatrix4x4, QVector3D, QVector4D,
    QQuaternion, QOpenGLShaderProgram, QOpenGLShader, QOpenGLBuffer,
    QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QPainter
)
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QToolButton, QMenu,
    QSlider, QLabel, QOpenGLWidget, QFileDialog,
    QComboBox, QTabWidget, QListWidget, QScrollArea, QSplitter, QFrame,
    QCheckBox, QDialog, QMessageBox, QDoubleSpinBox
)
from .obj_loader import load_obj_mesh
from .glb_loader import load_glb_model
from .wooden_mannequin import WoodenMannequin, JOINTS_ORDER

_ACTIVE_LANG = None


def _detect_krita_lang():
    global _ACTIVE_LANG
    if _ACTIVE_LANG is not None:
        return _ACTIVE_LANG

    candidates = []
    env_lang = os.environ.get("LANGUAGE", "").strip()
    if env_lang:
        candidates.extend([p.strip() for p in env_lang.split(":") if p.strip()])

    for cfg_path in (
        os.path.expanduser("~/.var/app/org.kde.krita/config/klanguageoverridesrc"),
        os.path.expanduser("~/.config/klanguageoverridesrc"),
    ):
        if os.path.isfile(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("krita="):
                            val = line.split("=", 1)[1].strip()
                            if val:
                                candidates.insert(0, val.split(":")[0])
            except Exception:
                pass

    try:
        app = Krita.instance()
        if app is not None:
            k_lang = app.readSetting("Locale", "Language", "")
            if k_lang:
                candidates.insert(0, str(k_lang).strip())
    except Exception:
        pass

    try:
        loc = QLocale()
        candidates.extend(loc.uiLanguages())
        candidates.append(loc.name())
    except Exception:
        pass

    for c in candidates:
        low = c.lower().replace("-", "_")
        if not low or low == "c":
            continue
        _ACTIVE_LANG = "es" if low.startswith("es") else "en"
        return _ACTIVE_LANG

    _ACTIVE_LANG = "en"
    return _ACTIVE_LANG


_STRINGS = {
    "es": {
        "doll_f_init": "Muñeco F #1",
        "doll_f_label": "Muñeco F #{0}",
        "doll_m_label": "Muñeco M #{0}",
        "doll_glb_label": "Muñeco Base GLB #{0}",
        "btn_base_glb_short": "+ Base",
        "btn_base_glb_long": "+ Muñeco GLB",
        "tip_base_glb": "Añade el maniquí base incluido con controles de forma (Shape Keys)",
        "lbl_glb_morphs": "Shape Keys del modelo (.GLB)",
        "lbl_no_morphs": "Este objeto no tiene controles de forma (Shape Keys). Selecciona un maniquí o un .GLB exportado con Shape Keys.",
        "btn_reset_morphs": "Restablecer forma",
        "warn_default_glb_missing": "No se encontró el archivo base en krita_3d_studio/assets/base_character.glb.",
        "default_obj": "Objeto",
        "cube": "Cubo",
        "sphere": "Esfera",
        "cone": "Cono",
        "cylinder": "Cilindro",
        "hud_bone": "🦴 {0} | Anillos: Rotar • Flechas: Mover",
        "hud_obj": "📦 {0} | Anillos: Rotar • Flechas: Mover",
        "hud_default": "Clic izq: Orbitar | Shift+Clic: Mover vista | Rueda: Zoom",
        "hud_locked": "🔒 Objeto bloqueado",
        "act_rotate": "Rotar",
        "act_move": "Mover",
        "tgt_bone": "Hueso",
        "tgt_obj": "Objeto",
        "modal_axis": " [Eje {0}]",
        "modal_free": " [Libre - X/Y/Z]",
        "hud_modal": "⚡ {0} {1}{2} | Clic: OK  Esc: Cancelar",
        "hud_rot_bone": "🔄 Rotar Hueso Eje {0}: {1:.1f}°",
        "hud_rot_obj": "🔄 Rotar Objeto Eje {0}: {1:.1f}°",
        "hud_mov_bone": "↔️ Mover Hueso Eje {0}: {1:.2f}",
        "hud_mov_obj": "↔️ Mover Objeto Eje {0}: {1:.2f}",
        "hud_select_joint": "🦴 Clic para seleccionar esta articulación",
        "col_x": "Rojo",
        "col_y": "Verde",
        "col_z": "Azul",
        "hud_gizmo_hover": "🎯 {0} Eje {1} ({2}) | Arrastra",
        "btn_doll_f_short": "+ Muñeco F",
        "btn_doll_f_long": "+ Muñeco (F)",
        "btn_doll_m_short": "+ Muñeco M",
        "btn_doll_m_long": "+ Muñeco (M)",
        "btn_expand": "⤢ Ampliar",
        "tip_expand": "Abrir Ventana Grande",
        "btn_cube": "+ Cubo",
        "btn_sphere": "+ Esfera",
        "btn_cone": "+ Cono",
        "btn_cyl_short": "+ Cil.",
        "btn_cyl_long": "+ Cilindro",
        "cam1_short": "C1",
        "cam1_long": "Cám 1",
        "cam2_short": "C2",
        "cam2_long": "Cám 2",
        "cam3_short": "POV",
        "cam3_long": "Cám 3 (POV)",
        "btn_add_menu": "+ Añadir",
        "menu_sec_chars": "Personajes",
        "menu_sec_prims": "Primitivas",
        "btn_doll_f_menu": "Muñeco Femenino",
        "btn_doll_m_menu": "Muñeco Masculino",
        "btn_base_glb_menu": "Muñeco Base (.GLB)",
        "btn_import_menu": "Importar .OBJ / .GLB...",
        "btn_save_icon": "💾 Escena",
        "btn_load_icon": "📂 Cargar",
        "hud_bar_init": "Anillos: Rotar • Flechas: Mover",
        "tip_gizmo": "Mostrar/Ocultar manipulador 3D",
        "pause_msg": "Visor en pausa mientras 'Ventana Grande' está abierta.\nCierra la ventana grande para reanudar aquí.",
        "chk_frame": "Encuadre",
        "btn_save_sc_short": "💾 Escena",
        "btn_save_sc_long": "💾 Guardar Escena",
        "tip_save_sc": "Guardar Escena 3D",
        "btn_load_sc_short": "📂 Escena",
        "btn_load_sc_long": "📂 Cargar Escena",
        "tip_load_sc": "Cargar Escena 3D",
        "lbl_objects": "Objetos:",
        "btn_lock_long": "🔒 Bloquear",
        "tip_lock": "Bloquear / Desbloquear objeto",
        "btn_dup_long": "📋 Duplicar",
        "tip_dup": "Duplicar objeto seleccionado (Ctrl+D / Ctrl+C y Ctrl+V)",
        "act_copy": "📋 Copiar (Ctrl+C)",
        "act_paste": "📌 Pegar (Ctrl+V)",
        "btn_vis_long": "👁 Ocultar",
        "tip_vis": "Ocultar / Mostrar objeto",
        "btn_del_long": "Borrar",
        "tip_del": "Borrar objeto seleccionado",
        "tag_hidden": "[Oculto] ",
        "lbl_pos": "Posición (X, Y, Z):",
        "lbl_rot": "Rotación (X, Y, Z):",
        "chk_prop_short": "Proporcional",
        "chk_prop_long": "Escala proporcional (desmarcar para ancho/alto/grosor)",
        "btn_reset_all": "Reset Todo",
        "scl_x": "Ancho X:",
        "scl_y": "Alto Y:",
        "scl_z": "Grosor Z:",
        "tab_obj_short": "Objeto",
        "tab_obj_long": "Objeto/Escala",
        "btn_base_f": "Base Femenina",
        "btn_base_m": "Base Masculina",
        "sl_height": "Altura:",
        "sl_shoulders": "Hombros:",
        "sl_hips": "Caderas:",
        "sl_chest": "Pecho:",
        "sl_bulk": "Grosor:",
        "sl_thighs": "Muslos:",
        "sl_shins": "Piernas:",
        "tab_body": "Cuerpo",
        "btn_reset_bone_long": "Reset Hueso",
        "btn_all": "Todo",
        "chk_extra_bones_short": "Huesos extra (Dedos/Cara)",
        "chk_extra_bones_long": "Huesos extra (Dedos/Cara/Ropa)",
        "sl_points": "Puntos:",
        "lbl_bone_rot": "Rotación Hueso (X, Y, Z):",
        "lbl_bone_pos": "Desplazamiento Hueso (X, Y, Z):",
        "btn_save_pose": "💾 Guardar Pose",
        "btn_load_pose": "📂 Cargar Pose",
        "tab_pose": "Pose",
        "btn_tab_c1_short": "Cámara 1",
        "btn_tab_c1_long": "Cámara 1 (Encuadre)",
        "btn_tab_c2_short": "Cámara 2",
        "btn_tab_c2_long": "Cámara 2 (Libre)",
        "btn_tab_c3_short": "Cám 3 (POV)",
        "btn_tab_c3_long": "Cámara 3 (POV)",
        "lbl_pov_section": "Cámara 3 — POV de Cabeza",
        "chk_pov_hide_head": "Ocultar cabeza en POV",
        "lbl_pov_joint": "Hueso POV:",
        "sl_pov_fwd": "POV Adelante",
        "sl_pov_up": "POV Altura",
        "btn_pov_use_active": "Usar personaje activo",
        "btn_pov_reset_look": "Centrar mirada",
        "hud_pov_active": "Cám 3 POV: {0} ({1}) | Arrastra: Mirar • Rueda: FOV",
        "warn_pov_no_char": "Añade o selecciona un maniquí o un .GLB con esqueleto para la Cámara 3 (POV).",
        "sl_light_yaw": "Giro Luz:",
        "sl_light_pitch": "Altura Luz:",
        "sl_light_int": "Intensidad:",
        "sl_ambient": "Ambiente:",
        "sl_fov": "Lente FOV:",
        "lbl_cam_fx": "Óptica y Efectos de Cámara:",
        "preset_cam_std": "35mm",
        "preset_cam_bokeh": "Bokeh",
        "preset_cam_8mm": "8mm Pez",
        "preset_cam_16mm": "16mm",
        "sl_fisheye": "Ojo de Pez:",
        "sl_circle_frame": "Marco 8mm:",
        "sl_bokeh": "Desenfoque:",
        "sl_focus_dist": "Enfoque:",
        "sl_chrom_ab": "Aberr. Crom.:",
        "chk_autofocus": "Auto-Enfoque (Hueso/Objeto)",
        "chk_textures": "Mostrar texturas (.GLB)",
        "tab_cam_short": "Luz/Cám",
        "tab_cam_long": "Luz/Cámara",
        "chk_fit_short": "Ajustar al lienzo",
        "chk_fit_long": "Reescalar al tamaño del lienzo",
        "btn_render_short": "Enviar al lienzo (HD)",
        "btn_render_long": "Enviar al lienzo (Capa sin fondo)",
        "tip_reset_val": "Reiniciar a {0}",
        "dlg_save_sc_title": "Guardar Escena 3D (Personajes, Poses, Cámaras y Luz)",
        "dlg_sc_filter": "Escena Krita 3D (*.k3d *.json)",
        "err_save_sc": "Error al guardar escena",
        "dlg_load_sc_title": "Cargar Escena 3D Guardada",
        "warn_missing_title": "Archivos externos no encontrados",
        "warn_missing_msg": "La escena y sus poses se cargaron, pero no se encontraron estos .OBJ/.GLB:\n",
        "err_load_sc": "Error al cargar escena",
        "dlg_save_pose_title": "Guardar Pose",
        "msg_select_rig": "Selecciona primero un maniquí o personaje GLB riggeado.",
        "dlg_save_pose_file": "Guardar Pose del Personaje",
        "dlg_pose_filter": "Pose Krita 3D (*.pose.json *.json)",
        "err_save_pose": "Error al guardar pose",
        "dlg_load_pose_title": "Cargar Pose",
        "msg_locked_title": "Personaje bloqueado",
        "msg_locked_body": "Desbloquea el objeto antes de aplicarle una pose.",
        "dlg_load_pose_file": "Cargar Pose de Personaje",
        "msg_scene_file_title": "Archivo de escena",
        "msg_scene_file_body": "Este archivo es una escena completa. Usa '📂 Cargar Escena'.",
        "err_load_pose": "Error al cargar pose",
        "dlg_import_title": "Cargar Escenario/Personaje (.OBJ o .GLB)",
        "dlg_import_filter": "Modelos 3D (*.obj *.glb);;Modelos OBJ (*.obj);;Modelos glTF Binario (*.glb)",
        "warn_glb_title": "Aviso al importar GLB",
        "layer_ref_3d": "Referencia 3D",
        "win_title": "Krita 3D Studio - Escenario y Poses",
    },
    "en": {
        "doll_f_init": "Mannequin F #1",
        "doll_f_label": "Mannequin F #{0}",
        "doll_m_label": "Mannequin M #{0}",
        "doll_glb_label": "Base GLB Mannequin #{0}",
        "btn_base_glb_short": "+ Base",
        "btn_base_glb_long": "+ GLB Base",
        "tip_base_glb": "Add the bundled base mannequin with Shape Key controls",
        "lbl_glb_morphs": "Model Shape Keys (.GLB)",
        "lbl_no_morphs": "This object has no shape controls (Shape Keys). Select a mannequin or a .GLB exported with Shape Keys.",
        "btn_reset_morphs": "Reset shape",
        "warn_default_glb_missing": "Bundled base model not found at krita_3d_studio/assets/base_character.glb.",
        "default_obj": "Object",
        "cube": "Cube",
        "sphere": "Sphere",
        "cone": "Cone",
        "cylinder": "Cylinder",
        "hud_bone": "🦴 {0} | Rings: Rotate • Arrows: Move",
        "hud_obj": "📦 {0} | Rings: Rotate • Arrows: Move",
        "hud_default": "Left-click: Orbit | Shift+Click: Pan | Wheel: Zoom",
        "hud_locked": "🔒 Object locked",
        "act_rotate": "Rotate",
        "act_move": "Move",
        "tgt_bone": "Bone",
        "tgt_obj": "Object",
        "modal_axis": " [{0} Axis]",
        "modal_free": " [Free - X/Y/Z]",
        "hud_modal": "⚡ {0} {1}{2} | Click: OK  Esc: Cancel",
        "hud_rot_bone": "🔄 Rotate Bone {0} Axis: {1:.1f}°",
        "hud_rot_obj": "🔄 Rotate Object {0} Axis: {1:.1f}°",
        "hud_mov_bone": "↔️ Move Bone {0} Axis: {1:.2f}",
        "hud_mov_obj": "↔️ Move Object {0} Axis: {1:.2f}",
        "hud_select_joint": "🦴 Click to select this joint",
        "col_x": "Red",
        "col_y": "Green",
        "col_z": "Blue",
        "hud_gizmo_hover": "🎯 {0} {1} Axis ({2}) | Drag",
        "btn_doll_f_short": "+ Doll F",
        "btn_doll_f_long": "+ Mannequin (F)",
        "btn_doll_m_short": "+ Doll M",
        "btn_doll_m_long": "+ Mannequin (M)",
        "btn_expand": "⤢ Expand",
        "tip_expand": "Open Large Window",
        "btn_cube": "+ Cube",
        "btn_sphere": "+ Sphere",
        "btn_cone": "+ Cone",
        "btn_cyl_short": "+ Cyl.",
        "btn_cyl_long": "+ Cylinder",
        "cam1_short": "C1",
        "cam1_long": "Cam 1",
        "cam2_short": "C2",
        "cam2_long": "Cam 2",
        "cam3_short": "POV",
        "cam3_long": "Cam 3 (POV)",
        "btn_add_menu": "+ Add",
        "menu_sec_chars": "Characters",
        "menu_sec_prims": "Primitives",
        "btn_doll_f_menu": "Female Mannequin",
        "btn_doll_m_menu": "Male Mannequin",
        "btn_base_glb_menu": "Base Mannequin (.GLB)",
        "btn_import_menu": "Import .OBJ / .GLB...",
        "btn_save_icon": "💾 Scene",
        "btn_load_icon": "📂 Load",
        "hud_bar_init": "Rings: Rotate • Arrows: Move",
        "tip_gizmo": "Show/Hide 3D manipulator",
        "pause_msg": "Viewport paused while 'Large Window' is open.\nClose the large window to resume here.",
        "chk_frame": "Frame",
        "btn_save_sc_short": "💾 Scene",
        "btn_save_sc_long": "💾 Save Scene",
        "tip_save_sc": "Save 3D Scene",
        "btn_load_sc_short": "📂 Scene",
        "btn_load_sc_long": "📂 Load Scene",
        "tip_load_sc": "Load 3D Scene",
        "lbl_objects": "Objects:",
        "btn_lock_long": "🔒 Lock",
        "tip_lock": "Lock / Unlock object",
        "btn_dup_long": "📋 Duplicate",
        "tip_dup": "Duplicate selected object (Ctrl+D / Ctrl+C & Ctrl+V)",
        "act_copy": "📋 Copy (Ctrl+C)",
        "act_paste": "📌 Paste (Ctrl+V)",
        "btn_vis_long": "👁 Hide",
        "tip_vis": "Hide / Show object",
        "btn_del_long": "Delete",
        "tip_del": "Delete selected object",
        "tag_hidden": "[Hidden] ",
        "lbl_pos": "Position (X, Y, Z):",
        "lbl_rot": "Rotation (X, Y, Z):",
        "chk_prop_short": "Proportional",
        "chk_prop_long": "Proportional scale (uncheck for width/height/depth)",
        "btn_reset_all": "Reset All",
        "scl_x": "Width X:",
        "scl_y": "Height Y:",
        "scl_z": "Depth Z:",
        "tab_obj_short": "Object",
        "tab_obj_long": "Object/Scale",
        "btn_base_f": "Female Base",
        "btn_base_m": "Male Base",
        "sl_height": "Height:",
        "sl_shoulders": "Shoulders:",
        "sl_hips": "Hips:",
        "sl_chest": "Chest:",
        "sl_bulk": "Bulk:",
        "sl_thighs": "Thighs:",
        "sl_shins": "Shins:",
        "tab_body": "Body",
        "btn_reset_bone_long": "Reset Bone",
        "btn_all": "All",
        "chk_extra_bones_short": "Extra bones (Fingers/Face)",
        "chk_extra_bones_long": "Extra bones (Fingers/Face/Cloth)",
        "sl_points": "Points:",
        "lbl_bone_rot": "Bone Rotation (X, Y, Z):",
        "lbl_bone_pos": "Bone Offset (X, Y, Z):",
        "btn_save_pose": "💾 Save Pose",
        "btn_load_pose": "📂 Load Pose",
        "tab_pose": "Pose",
        "btn_tab_c1_short": "Camera 1",
        "btn_tab_c1_long": "Camera 1 (Frame)",
        "btn_tab_c2_short": "Camera 2",
        "btn_tab_c2_long": "Camera 2 (Free)",
        "btn_tab_c3_short": "Cam 3 (POV)",
        "btn_tab_c3_long": "Camera 3 (POV)",
        "lbl_pov_section": "Camera 3 — Head POV",
        "chk_pov_hide_head": "Hide head in POV",
        "lbl_pov_joint": "POV Bone:",
        "sl_pov_fwd": "POV Forward",
        "sl_pov_up": "POV Height",
        "btn_pov_use_active": "Use active character",
        "btn_pov_reset_look": "Center look",
        "hud_pov_active": "Cam 3 POV: {0} ({1}) | Drag: Look • Wheel: FOV",
        "warn_pov_no_char": "Add or select a mannequin or rigged .GLB for Camera 3 (POV).",
        "sl_light_yaw": "Light Yaw:",
        "sl_light_pitch": "Light Pitch:",
        "sl_light_int": "Intensity:",
        "sl_ambient": "Ambient:",
        "sl_fov": "Lens FOV:",
        "lbl_cam_fx": "Camera Optics & Effects:",
        "preset_cam_std": "35mm",
        "preset_cam_bokeh": "Bokeh",
        "preset_cam_8mm": "8mm Fish",
        "preset_cam_16mm": "16mm",
        "sl_fisheye": "Fisheye:",
        "sl_circle_frame": "8mm Barrel:",
        "sl_bokeh": "Depth Blur:",
        "sl_focus_dist": "Focus Dist:",
        "sl_chrom_ab": "Chrom. Aberr.:",
        "chk_autofocus": "Auto-Focus (Bone/Object)",
        "chk_textures": "Show textures (.GLB)",
        "tab_cam_short": "Light/Cam",
        "tab_cam_long": "Light/Camera",
        "chk_fit_short": "Fit to canvas",
        "chk_fit_long": "Resize to canvas size",
        "btn_render_short": "Send to canvas (HD)",
        "btn_render_long": "Send to canvas (Transparent layer)",
        "tip_reset_val": "Reset to {0}",
        "dlg_save_sc_title": "Save 3D Scene (Characters, Poses, Cameras & Light)",
        "dlg_sc_filter": "Krita 3D Scene (*.k3d *.json)",
        "err_save_sc": "Error saving scene",
        "dlg_load_sc_title": "Load Saved 3D Scene",
        "warn_missing_title": "External files not found",
        "warn_missing_msg": "The scene and its poses were loaded, but these .OBJ/.GLB files were not found:\n",
        "err_load_sc": "Error loading scene",
        "dlg_save_pose_title": "Save Pose",
        "msg_select_rig": "Select a mannequin or rigged GLB character first.",
        "dlg_save_pose_file": "Save Character Pose",
        "dlg_pose_filter": "Krita 3D Pose (*.pose.json *.json)",
        "err_save_pose": "Error saving pose",
        "dlg_load_pose_title": "Load Pose",
        "msg_locked_title": "Character locked",
        "msg_locked_body": "Unlock the object before applying a pose.",
        "dlg_load_pose_file": "Load Character Pose",
        "msg_scene_file_title": "Scene file",
        "msg_scene_file_body": "This file is a full scene. Use '📂 Load Scene'.",
        "err_load_pose": "Error loading pose",
        "dlg_import_title": "Load Stage/Character (.OBJ or .GLB)",
        "dlg_import_filter": "3D Models (*.obj *.glb);;OBJ Models (*.obj);;Binary glTF Models (*.glb)",
        "warn_glb_title": "GLB Import Warning",
        "layer_ref_3d": "3D Reference",
        "win_title": "Krita 3D Studio - Stage & Poses",
    },
}

_JOINT_EN_NAMES = {
    "pelvis": "Pelvis",
    "spine": "Spine",
    "chest": "Chest",
    "neck": "Neck",
    "head": "Head",
    "shoulder_l": "L. Shoulder",
    "elbow_l": "L. Elbow",
    "wrist_l": "L. Wrist",
    "shoulder_r": "R. Shoulder",
    "elbow_r": "R. Elbow",
    "wrist_r": "R. Wrist",
    "hip_l": "L. Hip",
    "knee_l": "L. Knee",
    "ankle_l": "L. Ankle",
    "hip_r": "R. Hip",
    "knee_r": "R. Knee",
    "ankle_r": "R. Ankle",
}


def tr(key, *args):
    lang = _detect_krita_lang()
    txt = _STRINGS.get(lang, _STRINGS["en"]).get(key, _STRINGS["en"].get(key, key))
    if args:
        return txt.format(*args)
    return txt


def tr_joint(j_id, fallback_label):
    if _detect_krita_lang() == "en":
        return _JOINT_EN_NAMES.get(j_id, fallback_label)
    return fallback_label


libgl = ctypes.CDLL("libGL.so.1")
libgl.glClearColor.argtypes = [ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float]
libgl.glClear.argtypes = [ctypes.c_uint]
libgl.glEnable.argtypes = [ctypes.c_uint]
libgl.glDisable.argtypes = [ctypes.c_uint]
libgl.glBlendFunc.argtypes = [ctypes.c_uint, ctypes.c_uint]
libgl.glLineWidth.argtypes = [ctypes.c_float]
libgl.glViewport.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
libgl.glBindFramebuffer.argtypes = [ctypes.c_uint, ctypes.c_uint]
libgl.glDrawArrays.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_int]
libgl.glDrawElements.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
libgl.glGenTextures.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint)]
libgl.glDeleteTextures.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint)]
libgl.glBindTexture.argtypes = [ctypes.c_uint, ctypes.c_uint]
libgl.glActiveTexture.argtypes = [ctypes.c_uint]
libgl.glTexParameteri.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_int]
libgl.glPixelStorei.argtypes = [ctypes.c_uint, ctypes.c_int]
libgl.glTexImage2D.argtypes = [
    ctypes.c_uint, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p
]

VERTEX_SHADER = """
#version 120
attribute vec3 a_pos;
attribute vec3 a_normal;
attribute vec2 a_uv;
uniform mat4 u_mvp;
uniform mat4 u_model;
varying vec3 v_normal;
varying vec2 v_uv;
void main() {
    gl_Position = u_mvp * vec4(a_pos, 1.0);
    v_normal = mat3(u_model) * a_normal;
    v_uv = a_uv;
}
"""

FRAGMENT_SHADER = """
#version 120
varying vec3 v_normal;
varying vec2 v_uv;
uniform vec3 u_light_dir;
uniform vec3 u_color;
uniform float u_alpha;
uniform float u_ambient;
uniform float u_diffuse_str;
uniform int u_unlit;
uniform int u_use_tex;
uniform sampler2D u_tex;
void main() {
    if (u_unlit == 1) {
        gl_FragColor = vec4(u_color, u_alpha);
        return;
    }
    vec3 base = u_color;
    float alpha = u_alpha;
    if (u_use_tex == 1) {
        vec4 texel = texture2D(u_tex, v_uv);
        base = base * texel.rgb;
        alpha = alpha * texel.a;
        if (alpha < 0.1) discard;
    }
    vec3 n = normalize(v_normal);
    float diff = max(dot(n, normalize(u_light_dir)), 0.0);
    vec3 final_col = base * (u_ambient + diff * u_diffuse_str);
    gl_FragColor = vec4(final_col, alpha);
}
"""


def _default_scenes_dir():
    d = os.path.expanduser("~/Documentos/Krita_3D_Scenes")
    if not os.path.isdir(os.path.dirname(d)):
        d = os.path.expanduser("~/Documents/Krita_3D_Scenes")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        d = os.path.expanduser("~")
    return d


def _dist_point_to_seg_2d(px, py, ax, ay, bx, by):
    vx = bx - ax
    vy = by - ay
    wx = px - ax
    wy = py - ay
    c1 = vx * wx + vy * wy
    if c1 <= 0.0:
        return math.hypot(px - ax, py - ay), 0.0
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - bx, py - by), 1.0
    t = c1 / c2
    proj_x = ax + t * vx
    proj_y = ay + t * vy
    return math.hypot(px - proj_x, py - proj_y), t


def build_box_mesh():
    hx = hy = hz = 0.5
    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, -hy, hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, -hy, -hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    data = []
    for n, verts in faces:
        for v in verts:
            data.extend([v[0], v[1], v[2], n[0], n[1], n[2]])
    return data


def build_sphere_mesh(stacks=10, slices=14):
    data = []
    for i in range(stacks):
        phi0 = math.pi * (i / float(stacks) - 0.5)
        phi1 = math.pi * ((i + 1) / float(stacks) - 0.5)
        for j in range(slices):
            th0 = 2.0 * math.pi * (j / float(slices))
            th1 = 2.0 * math.pi * ((j + 1) / float(slices))
            p00 = (math.cos(phi0) * math.cos(th0), math.sin(phi0), math.cos(phi0) * math.sin(th0))
            p10 = (math.cos(phi1) * math.cos(th0), math.sin(phi1), math.cos(phi1) * math.sin(th0))
            p11 = (math.cos(phi1) * math.cos(th1), math.sin(phi1), math.cos(phi1) * math.sin(th1))
            p01 = (math.cos(phi0) * math.cos(th1), math.sin(phi0), math.cos(phi0) * math.sin(th1))
            for v in (p00, p10, p11, p00, p11, p01):
                data.extend([v[0], v[1], v[2], v[0], v[1], v[2]])
    return data


def build_taper_mesh(r_top, r_bot, slices=18):
    data = []
    hy = 0.5
    slope = (r_bot - r_top)
    ny = slope / math.hypot(1.0, slope)
    nr = 1.0 / math.hypot(1.0, slope)

    for j in range(slices):
        th0 = 2.0 * math.pi * (j / float(slices))
        th1 = 2.0 * math.pi * ((j + 1) / float(slices))
        c0, s0 = math.cos(th0), math.sin(th0)
        c1, s1 = math.cos(th1), math.sin(th1)

        p_t0 = (r_top * c0, hy, r_top * s0)
        p_t1 = (r_top * c1, hy, r_top * s1)
        p_b0 = (r_bot * c0, -hy, r_bot * s0)
        p_b1 = (r_bot * c1, -hy, r_bot * s1)

        n0 = (c0 * nr, ny, s0 * nr)
        n1 = (c1 * nr, ny, s1 * nr)

        for v, n in ((p_t0, n0), (p_b0, n0), (p_b1, n1), (p_t0, n0), (p_b1, n1), (p_t1, n1)):
            data.extend([v[0], v[1], v[2], n[0], n[1], n[2]])

        if r_top > 0.001:
            for v in ((0.0, hy, 0.0), p_t1, p_t0):
                data.extend([v[0], v[1], v[2], 0.0, 1.0, 0.0])
        if r_bot > 0.001:
            for v in ((0.0, -hy, 0.0), p_b0, p_b1):
                data.extend([v[0], v[1], v[2], 0.0, -1.0, 0.0])
    return data


def build_grid_mesh():
    data = []
    for i in range(-4, 5):
        for p in [(i, -1.35, -4), (i, -1.35, 4), (-4, -1.35, i), (4, -1.35, i)]:
            data.extend([p[0], p[1], p[2], 0.0, 1.0, 0.0])
    return data


POST_VERTEX_SHADER = """
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
    v_uv = a_pos * 0.5 + 0.5;
    gl_Position = vec4(a_pos, 0.0, 1.0);
}
"""

POST_FRAGMENT_SHADER = """
varying vec2 v_uv;
uniform sampler2D u_color_tex;
uniform sampler2D u_depth_tex;
uniform vec2 u_resolution;
uniform float u_aspect;
uniform float u_near;
uniform float u_far;
uniform float u_fisheye;
uniform float u_circle_frame;
uniform float u_bokeh;
uniform float u_focus_dist;
uniform float u_ca;
uniform int u_transparent;

float linearizeDepth(float d) {
    float z = d * 2.0 - 1.0;
    return (2.0 * u_near * u_far) / max(0.0001, (u_far + u_near - z * (u_far - u_near)));
}

float computeCoc(float linD) {
    float safeD = clamp(linD, 0.30, 22.0);
    float diff = abs(safeD - u_focus_dist);
    float denom = max(0.55, u_focus_dist * 0.70 + safeD * 0.30);
    float rawCoc = diff / denom;
    return smoothstep(0.07, 1.35, rawCoc);
}

vec2 mapFisheye(vec2 uv) {
    if (u_fisheye <= 0.001) return uv;
    vec2 p = (uv - 0.5) * 2.0;
    p.x *= u_aspect;
    float r = length(p);
    if (r < 0.0001) return uv;
    float thetaMax = mix(0.45, 1.24, clamp(u_fisheye / 1.5, 0.0, 1.0));
    float theta = r * thetaMax;
    float rRect = tan(min(theta, 1.44)) / tan(thetaMax);
    vec2 mapped = (p / r) * rRect;
    mapped.x /= u_aspect;
    return mapped * 0.5 + 0.5;
}

vec4 sampleScene(vec2 uv, vec2 caOffset) {
    vec2 uvc = clamp(uv, 0.001, 0.999);
    if (u_ca <= 0.001) {
        return texture2D(u_color_tex, uvc);
    }
    vec4 cR = texture2D(u_color_tex, clamp(uv + caOffset, 0.001, 0.999));
    vec4 cG = texture2D(u_color_tex, uvc);
    vec4 cB = texture2D(u_color_tex, clamp(uv - caOffset, 0.001, 0.999));
    float a = max(cG.a, max(cR.a, cB.a));
    return vec4(cR.r, cG.g, cB.b, a);
}

void main() {
    vec2 centered = (v_uv - 0.5) * 2.0;
    centered.x *= u_aspect;
    float radial = length(centered);

    vec2 baseUv = mapFisheye(v_uv);

    float barrelMask = 1.0;
    if (u_circle_frame > 0.01 && u_fisheye > 0.1) {
        float edge = mix(1.65, 1.02, u_circle_frame);
        barrelMask = 1.0 - smoothstep(edge - 0.10, edge + 0.03, radial);
    }

    if (baseUv.x < 0.0 || baseUv.x > 1.0 || baseUv.y < 0.0 || baseUv.y > 1.0 || barrelMask <= 0.001) {
        if (u_transparent == 1) {
            gl_FragColor = vec4(0.0, 0.0, 0.0, 0.0);
        } else {
            gl_FragColor = vec4(0.03, 0.04, 0.06, 1.0);
        }
        return;
    }

    vec2 texel = 1.0 / max(vec2(1.0), u_resolution);
    vec2 caOffset = (v_uv - 0.5) * u_ca * 0.016 * pow(radial, 1.35);

    vec4 centerCol = sampleScene(baseUv, caOffset);

    if (u_bokeh <= 0.001) {
        float outA = (u_transparent == 1) ? clamp(centerCol.a * barrelMask, 0.0, 1.0) : 1.0;
        vec3 outRgb = centerCol.rgb;
        if (u_transparent == 0) {
            float vig = 1.0 - smoothstep(0.65, 1.55, radial) * (0.26 + 0.24 * u_fisheye);
            outRgb = mix(vec3(0.03, 0.04, 0.06), outRgb * clamp(vig, 0.25, 1.0), barrelMask);
        }
        gl_FragColor = vec4(outRgb, outA);
        return;
    }

    float centerLin = linearizeDepth(texture2D(u_depth_tex, baseUv).r);
    float centerCoc = computeCoc(centerLin);

    float resScale = clamp(min(u_resolution.x, u_resolution.y) / 720.0, 0.55, 1.55);
    float bokehCurve = u_bokeh * (0.38 + 0.62 * u_bokeh);
    float maxRadiusPx = bokehCurve * 20.0 * resScale;

    float frontCoc = 0.0;
    float preR = maxRadiusPx * 0.65;
    mat2 pRot = mat2(0.70710678, 0.70710678, -0.70710678, 0.70710678);
    vec2 pDir = vec2(1.0, 0.0);
    for (int j = 0; j < 8; j++) {
        vec2 nUv = clamp(baseUv + pDir * preR * texel, 0.001, 0.999);
        float nLin = linearizeDepth(texture2D(u_depth_tex, nUv).r);
        if (nLin < centerLin - 0.12) {
            frontCoc = max(frontCoc, computeCoc(nLin));
        }
        pDir = pRot * pDir;
    }

    float gatherCoc = max(centerCoc, frontCoc);
    float gatherRadiusPx = gatherCoc * maxRadiusPx;

    if (gatherRadiusPx < 0.65) {
        float outA = (u_transparent == 1) ? clamp(centerCol.a * barrelMask, 0.0, 1.0) : 1.0;
        vec3 outRgb = centerCol.rgb;
        if (u_transparent == 0) {
            float vig = 1.0 - smoothstep(0.65, 1.55, radial) * (0.26 + 0.24 * u_fisheye);
            outRgb = mix(vec3(0.03, 0.04, 0.06), outRgb * clamp(vig, 0.25, 1.0), barrelMask);
        }
        gl_FragColor = vec4(outRgb, outA);
        return;
    }

    float baseW = 1.0;
    vec3 accPremul = (u_transparent == 1) ? (centerCol.rgb * centerCol.a * baseW) : (centerCol.rgb * baseW);
    float accAlpha = (u_transparent == 1) ? (centerCol.a * baseW) : baseW;
    float totalW = baseW;

    mat2 rot = mat2(-0.73736888, 0.67549029, -0.67549029, -0.73736888);
    vec2 dir = vec2(1.0, 0.0);

    for (int i = 0; i < 48; i++) {
        float fi = (float(i) + 0.5) / 48.0;
        float rNorm = sqrt(fi);
        float sampleDistPx = rNorm * gatherRadiusPx;
        vec2 off = dir * sampleDistPx * texel;
        dir = rot * dir;

        vec2 sUv = clamp(baseUv + off, 0.001, 0.999);
        float sLin = linearizeDepth(texture2D(u_depth_tex, sUv).r);
        float sCoc = computeCoc(sLin);

        float isFront = step(sLin, centerLin - 0.10);
        float effCoc = mix(min(centerCoc, sCoc), sCoc, isFront);
        float effR = effCoc * maxRadiusPx;

        float cover = 1.0 - smoothstep(max(0.0, effR - 2.2), effR + 2.2, sampleDistPx);
        float gauss = exp(-2.4 * fi);
        float w = cover * mix(gauss, 1.0, 0.22);

        if (w > 0.001) {
            vec4 sCol = sampleScene(sUv, caOffset);
            if (u_transparent == 1) {
                accPremul += sCol.rgb * sCol.a * w;
                accAlpha += sCol.a * w;
            } else {
                accPremul += sCol.rgb * w;
                accAlpha += w;
            }
            totalW += w;
        }
    }

    float outAlpha = (u_transparent == 1)
        ? clamp((accAlpha / max(totalW, 0.0001)) * barrelMask, 0.0, 1.0)
        : 1.0;
    vec3 finalRgb = (u_transparent == 1)
        ? (accPremul / max(accAlpha, 0.0001))
        : (accPremul / max(totalW, 0.0001));

    if (u_transparent == 0) {
        float vig = 1.0 - smoothstep(0.65, 1.55, radial) * (0.26 + 0.24 * u_fisheye);
        finalRgb = mix(vec3(0.03, 0.04, 0.06), finalRgb * clamp(vig, 0.25, 1.0), barrelMask);
    }

    gl_FragColor = vec4(finalRgb, outAlpha);
}
"""


PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(PLUGIN_DIR, "assets")
DEFAULT_GLB_PATH = os.path.join(ASSETS_DIR, "base_character.glb")


def _list_asset_glbs():
    if not os.path.isdir(ASSETS_DIR):
        return []
    items = []
    try:
        for fname in sorted(os.listdir(ASSETS_DIR), key=lambda s: s.lower()):
            fpath = os.path.join(ASSETS_DIR, fname)
            if os.path.isfile(fpath) and fname.lower().endswith((".glb", ".gltf")):
                items.append((fname, fpath))
    except Exception:
        pass
    items.sort(key=lambda x: (0 if x[0].lower() == "base_character.glb" else 1, x[0].lower()))
    return items


def _resolve_default_glb_path():
    if os.path.isfile(DEFAULT_GLB_PATH):
        return DEFAULT_GLB_PATH
    glbs = _list_asset_glbs()
    if glbs:
        return glbs[0][1]
    return DEFAULT_GLB_PATH

_MORPH_LABELS_ES = {
    "pecho": "Pecho",
    "muslos": "Muslos",
    "gluteos": "Glúteos",
    "caderas": "Caderas",
    "cintura": "Cintura",
    "brazos": "Brazos",
    "hombros": "Hombros",
    "piernas": "Piernas",
    "chest": "Pecho",
    "thighs": "Muslos",
    "glutes": "Glúteos",
}
_MORPH_LABELS_EN = {
    "pecho": "Chest",
    "muslos": "Thighs",
    "gluteos": "Glutes",
    "caderas": "Hips",
    "cintura": "Waist",
    "brazos": "Arms",
    "hombros": "Shoulders",
    "piernas": "Legs",
    "chest": "Chest",
    "thighs": "Thighs",
    "glutes": "Glutes",
}


def _to_portable_path(p):
    if not p:
        return p
    try:
        ap = os.path.abspath(p)
        aa = os.path.abspath(ASSETS_DIR)
        if os.path.commonpath([ap, aa]) == aa:
            return "asset://" + os.path.relpath(ap, aa).replace("\\", "/")
    except Exception:
        pass
    return p


def _resolve_portable_path(p):
    if isinstance(p, str) and p.startswith("asset://"):
        rel = p[len("asset://"):].replace("/", os.sep)
        return os.path.join(ASSETS_DIR, rel)
    return p


def _clear_qt_layout(lay):
    while lay.count():
        item = lay.takeAt(0)
        w = item.widget()
        sub = item.layout()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif sub is not None:
            _clear_qt_layout(sub)


class SceneObject:
    def __init__(self, name, obj_type, prim_shape="box", interleaved_data=None, mannequin=None, color=(0.82, 0.85, 0.90), source_path=None, glb_model=None):
        self.name = name
        self.obj_type = obj_type
        self.prim_shape = prim_shape
        self.mannequin = mannequin
        self.color = color
        self.pending_data = interleaved_data
        self.glb_model = glb_model
        self.source_path = source_path
        self.locked = False
        self.visible = True

        if mannequin is not None:
            self.pos = mannequin.pos
            self.rot = mannequin.rot
            self.scale_xyz = list(getattr(mannequin, "scale_xyz", [mannequin.scale, mannequin.scale, mannequin.scale]))
            mannequin.scale_xyz = self.scale_xyz
        else:
            self.pos = [0.0, -0.85, 0.0] if obj_type == "primitive" else [0.0, 0.0, 0.0]
            self.rot = [0.0, 0.0, 0.0]
            self.scale_xyz = [1.0, 1.0, 1.0]

    def sync_mannequin_transform(self):
        if self.mannequin is not None:
            self.mannequin.pos = self.pos
            self.mannequin.rot = self.rot
            self.mannequin.scale = sum(self.scale_xyz) / 3.0
            self.mannequin.scale_xyz = self.scale_xyz

    def clone(self, offset=(0.0, 0.0, 0.0)):
        import copy
        base_name = self.name.replace(" (Copia)", "").replace(" (Copy)", "")
        new_name = f"{base_name} (Copia)"

        new_mann = None
        new_glb = None
        new_data = list(self.pending_data) if self.pending_data is not None else None

        if self.obj_type == "mannequin" and self.mannequin is not None:
            new_mann = WoodenMannequin(preset=self.mannequin.preset)
            new_mann.from_dict(self.mannequin.to_dict(), apply_morph=True)
        elif self.obj_type == "glb" and self.glb_model is not None:
            if self.source_path and os.path.isfile(self.source_path):
                new_glb = load_glb_model(self.source_path)
                if new_glb is not None and new_glb.is_rigged and self.glb_model.is_rigged:
                    new_glb.pose_from_dict(self.glb_model.pose_to_dict())
                if new_glb is not None and getattr(new_glb, "has_morphs", False) and getattr(self.glb_model, "has_morphs", False):
                    new_glb.morphs_from_dict(self.glb_model.morphs_to_dict())
            if new_glb is None:
                new_glb = copy.deepcopy(self.glb_model)

        cloned = SceneObject(
            name=new_name,
            obj_type=self.obj_type,
            prim_shape=self.prim_shape,
            interleaved_data=new_data,
            mannequin=new_mann,
            color=tuple(self.color),
            source_path=self.source_path,
            glb_model=new_glb,
        )
        cloned.pos = [
            float(self.pos[0]) + float(offset[0]),
            float(self.pos[1]) + float(offset[1]),
            float(self.pos[2]) + float(offset[2]),
        ]
        cloned.rot = [float(v) for v in self.rot]
        cloned.scale_xyz = [float(v) for v in self.scale_xyz]
        cloned.visible = bool(self.visible)
        cloned.locked = False
        cloned.sync_mannequin_transform()
        return cloned

    def get_model_matrix(self):
        m = QMatrix4x4()
        m.translate(self.pos[0], self.pos[1], self.pos[2])
        m.rotate(self.rot[0], 1.0, 0.0, 0.0)
        m.rotate(self.rot[1], 0.0, 1.0, 0.0)
        m.rotate(self.rot[2], 0.0, 0.0, 1.0)
        m.scale(self.scale_xyz[0], self.scale_xyz[1], self.scale_xyz[2])
        return m

    def to_dict(self):
        d = {
            "name": self.name,
            "obj_type": self.obj_type,
            "prim_shape": self.prim_shape,
            "color": [float(c) for c in self.color],
            "source_path": _to_portable_path(self.source_path),
            "locked": bool(self.locked),
            "visible": bool(self.visible),
            "pos": [float(v) for v in self.pos],
            "rot": [float(v) for v in self.rot],
            "scale_xyz": [float(v) for v in self.scale_xyz],
        }
        if self.obj_type == "mannequin" and self.mannequin is not None:
            d["mannequin"] = self.mannequin.to_dict()
        elif self.obj_type == "glb" and self.glb_model is not None:
            if self.glb_model.is_rigged:
                d["glb_pose"] = self.glb_model.pose_to_dict()
            if getattr(self.glb_model, "has_morphs", False):
                d["glb_morphs"] = self.glb_model.morphs_to_dict()
        return d


_POV_HEAD_KEYS = ("head", "cabeza", "skull", "craneo", "cráneo")
_POV_LIMB_SKIP = (
    "hand", "mano", "wrist", "muñeca", "muneca", "finger", "dedo",
    "thumb", "pulgar", "arm", "brazo", "forearm", "antebrazo",
    "elbow", "codo", "shoulder", "hombro", "clavic", "leg", "pierna",
    "foot", "pie", "toe", "knee", "rodilla", "thigh", "muslo",
    "hip", "cadera", "shin", "espinilla", "ankle", "tobillo",
    "pelvis", "root", "_end", ".end",
)


def _is_pov_capable(obj):
    if obj is None:
        return False
    if obj.obj_type == "mannequin" and obj.mannequin is not None:
        return True
    if obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
        return True
    return False


def _detect_pov_head_joint(obj):
    if obj is None:
        return None
    if obj.obj_type == "mannequin" and obj.mannequin is not None:
        return "head"
    if obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
        model = obj.glb_model
        for _, j_name in model.joint_list:
            low = j_name.lower()
            if any(k in low for k in _POV_HEAD_KEYS) and not low.endswith(("_end", ".end")):
                return j_name
        jpos = model.get_joint_positions(include_detail=True)
        cands = [
            (pos[1], -abs(pos[0]), j_name)
            for _, j_name, pos, _ in jpos
            if not any(sk in j_name.lower() for sk in _POV_LIMB_SKIP)
        ]
        if cands:
            cands.sort(reverse=True)
            return cands[0][2]
        if jpos:
            jpos_sorted = sorted(jpos, key=lambda x: x[2][1], reverse=True)
            return jpos_sorted[0][1]
        return model.joint_list[0][1]
    return None


def _find_glb_joint_idx_by_name(model, j_name):
    if model is None or not model.is_rigged:
        return None
    for j_idx, nm in model.joint_list:
        if nm == j_name:
            return j_idx
    return None


def _resolve_pov_target(st, cam, require_cam3=True):
    if require_cam3 and st.active_cam_idx != 2:
        return None, None
    want_name = str(cam.get("pov_obj_name", "") or "")
    target_idx = None
    if want_name:
        for i, o in enumerate(st.objects):
            if o.name == want_name and _is_pov_capable(o):
                target_idx = i
                break
    if target_idx is None and 0 <= st.active_idx < len(st.objects):
        if _is_pov_capable(st.objects[st.active_idx]):
            target_idx = st.active_idx
    if target_idx is None:
        for i, o in enumerate(st.objects):
            if _is_pov_capable(o):
                target_idx = i
                break
    if target_idx is None:
        return None, None
    return target_idx, st.objects[target_idx]


def _build_pov_data(st, cam):
    obj_idx, obj = _resolve_pov_target(st, cam, require_cam3=True)
    if obj is None:
        return None

    want_joint = str(cam.get("pov_joint", "") or "")
    pov_fwd = float(cam.get("pov_fwd", 0.12))
    pov_up = float(cam.get("pov_up", 0.10))
    pov_yaw = float(cam.get("pov_yaw", 0.0))
    pov_pitch = float(cam.get("pov_pitch", 0.0))
    hide_head = bool(cam.get("pov_hide_head", True))

    avg_sc = max(
        0.05,
        (abs(obj.scale_xyz[0]) + abs(obj.scale_xyz[1]) + abs(obj.scale_xyz[2])) / 3.0,
    )

    if obj.obj_type == "mannequin" and obj.mannequin is not None:
        obj.sync_mannequin_transform()
        jmats, _ = obj.mannequin.evaluate_skeleton()
        j_key = want_joint if want_joint in jmats else "head"
        if j_key not in jmats:
            return None
        hm = jmats[j_key]
        c1, c2, c3 = hm.column(1), hm.column(2), hm.column(3)
        eye_base = QVector3D(c3.x(), c3.y(), c3.z())
        h_up = QVector3D(c1.x(), c1.y(), c1.z())
        h_fwd = QVector3D(c2.x(), c2.y(), c2.z())
        joint_ref = j_key
        joint_lbl = j_key
    elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
        model = obj.glb_model
        j_name = want_joint
        j_idx = _find_glb_joint_idx_by_name(model, j_name)
        if j_idx is None:
            j_name = _detect_pov_head_joint(obj)
            j_idx = _find_glb_joint_idx_by_name(model, j_name)
        if j_idx is None:
            return None
        jpos_n, r_axes_n, _ = model.get_joint_norm_basis(j_idx)
        m_mat = obj.get_model_matrix()
        eye_base = m_mat.map(QVector3D(*jpos_n))
        h_up = m_mat.mapVector(QVector3D(*r_axes_n[1]))
        h_fwd = m_mat.mapVector(QVector3D(*r_axes_n[2]))
        joint_ref = j_idx
        joint_lbl = j_name
    else:
        return None

    if h_up.length() < 1e-6:
        h_up = QVector3D(0.0, 1.0, 0.0)
    h_up.normalize()
    if h_fwd.length() < 1e-6:
        h_fwd = QVector3D(0.0, 0.0, 1.0)
    h_fwd.normalize()
    if abs(QVector3D.dotProduct(h_fwd, h_up)) > 0.98:
        alt = QVector3D(0.0, 0.0, 1.0) if abs(h_up.z()) < 0.9 else QVector3D(1.0, 0.0, 0.0)
        h_fwd = (alt - h_up * QVector3D.dotProduct(alt, h_up)).normalized()

    eye = eye_base + h_up * (pov_up * avg_sc) + h_fwd * (pov_fwd * avg_sc)

    right0 = QVector3D.crossProduct(h_fwd, h_up)
    if right0.length() < 1e-6:
        right0 = QVector3D(-1.0, 0.0, 0.0)
    right0.normalize()

    q_yaw = QQuaternion.fromAxisAndAngle(h_up, -pov_yaw)
    fwd1 = q_yaw.rotatedVector(h_fwd).normalized()
    right1 = q_yaw.rotatedVector(right0).normalized()

    q_pitch = QQuaternion.fromAxisAndAngle(right1, -pov_pitch)
    look_dir = q_pitch.rotatedVector(fwd1).normalized()
    look_up = q_pitch.rotatedVector(h_up).normalized()

    view = QMatrix4x4()
    view.lookAt(eye, eye + look_dir, look_up)
    return {
        "obj_idx": obj_idx,
        "obj": obj,
        "joint_ref": joint_ref,
        "joint_lbl": joint_lbl,
        "eye": eye,
        "view": view,
        "hide_head": hide_head,
    }


def _build_camera_view(st, cam):
    pov_data = _build_pov_data(st, cam)
    if pov_data is not None:
        return pov_data["view"], 0.03, pov_data
    view = QMatrix4x4()
    view.translate(cam["pan_x"], cam["pan_y"], cam["zoom"])
    view.rotate(cam["rot_x"], 1.0, 0.0, 0.0)
    view.rotate(cam["rot_y"], 0.0, 1.0, 0.0)
    return view, 0.1, None


class SharedSceneState(QObject):
    scene_changed = pyqtSignal()
    dialog_state_changed = pyqtSignal(bool)
    hud_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.objects = []
        self.active_idx = 0
        self.selected_joint_id = "shoulder_l"
        self.dialog_open = False

        self.canvas_w = 1920
        self.canvas_h = 1080
        self.match_canvas = True
        self.fit_on_export = True
        self.show_textures = True
        self.show_detail_bones = False
        self.bone_visual_scale = 1.0
        self.show_gizmo = True

        self.cameras = [
            {
                "rot_x": 15.0, "rot_y": -25.0, "pan_x": 0.0, "pan_y": -0.15, "zoom": -4.6, "fov": 40.0,
                "fisheye": 0.0, "circle_frame": 0.0, "bokeh": 0.0, "focus_dist": 4.2,
                "chromatic_aberration": 0.0, "auto_focus": True
            },
            {
                "rot_x": 12.0, "rot_y": 42.0,  "pan_x": 0.0, "pan_y": -0.10, "zoom": -3.4, "fov": 36.0,
                "fisheye": 0.0, "circle_frame": 0.0, "bokeh": 0.0, "focus_dist": 3.2,
                "chromatic_aberration": 0.0, "auto_focus": True
            },
            {
                "rot_x": 15.0, "rot_y": 0.0, "pan_x": 0.0, "pan_y": -0.15, "zoom": -3.8, "fov": 55.0,
                "fisheye": 0.0, "circle_frame": 0.0, "bokeh": 0.0, "focus_dist": 3.2,
                "chromatic_aberration": 0.0, "auto_focus": True,
                "pov_obj_name": "", "pov_joint": "",
                "pov_yaw": 0.0, "pov_pitch": 0.0, "pov_fwd": 0.12, "pov_up": 0.10,
                "pov_hide_head": True,
            },
        ]
        self.active_cam_idx = 0

        self.light_yaw = 45.0
        self.light_pitch = 42.0
        self.light_intensity = 0.85
        self.ambient_light = 0.25

        init_name = tr("doll_f_init")
        m = WoodenMannequin(name=init_name, preset="female")
        self.objects.append(SceneObject(init_name, "mannequin", mannequin=m))
        self.refresh_canvas_info(emit=False)

    def cam(self):
        return self.cameras[self.active_cam_idx]

    def canvas_aspect(self):
        return max(1, self.canvas_w) / float(max(1, self.canvas_h))

    def refresh_canvas_info(self, emit=True):
        try:
            app = Krita.instance()
            doc = app.activeDocument() if app else None
            if doc is not None and doc.width() > 0 and doc.height() > 0:
                self.canvas_w = int(doc.width())
                self.canvas_h = int(doc.height())
        except Exception:
            pass
        if emit:
            self.scene_changed.emit()

    def serialize_scene(self):
        return {
            "version": 1,
            "active_idx": int(self.active_idx),
            "selected_joint_id": str(self.selected_joint_id),
            "match_canvas": bool(self.match_canvas),
            "fit_on_export": bool(self.fit_on_export),
            "show_textures": bool(self.show_textures),
            "show_detail_bones": bool(self.show_detail_bones),
            "bone_visual_scale": float(self.bone_visual_scale),
            "show_gizmo": bool(self.show_gizmo),
            "active_cam_idx": int(self.active_cam_idx),
            "cameras": [dict(c) for c in self.cameras],
            "lighting": {
                "yaw": float(self.light_yaw),
                "pitch": float(self.light_pitch),
                "intensity": float(self.light_intensity),
                "ambient": float(self.ambient_light),
            },
            "objects": [obj.to_dict() for obj in self.objects],
        }

    def deserialize_scene(self, data):
        missing_files = []
        new_objects = []
        for item in data.get("objects", []):
            otype = item.get("obj_type", "primitive")
            name = item.get("name", tr("default_obj"))
            col = tuple(item.get("color", [0.82, 0.85, 0.90]))
            pos = [float(v) for v in item.get("pos", [0.0, 0.0, 0.0])]
            rot = [float(v) for v in item.get("rot", [0.0, 0.0, 0.0])]
            sc = [float(v) for v in item.get("scale_xyz", [1.0, 1.0, 1.0])]
            locked = bool(item.get("locked", False))
            visible = bool(item.get("visible", True))

            if otype == "mannequin":
                m = WoodenMannequin(name=name, preset="female")
                m.from_dict(item.get("mannequin", {}), apply_morph=True)
                obj = SceneObject(name, "mannequin", mannequin=m, color=col)
                obj.pos = pos
                obj.rot = rot
                obj.scale_xyz = sc
                obj.sync_mannequin_transform()
                obj.locked = locked
                obj.visible = visible
                new_objects.append(obj)

            elif otype == "primitive":
                shape = item.get("prim_shape", "box")
                obj = SceneObject(name, "primitive", prim_shape=shape, color=col)
                obj.pos = pos
                obj.rot = rot
                obj.scale_xyz = sc
                obj.locked = locked
                obj.visible = visible
                new_objects.append(obj)

            elif otype == "glb":
                spath = _resolve_portable_path(item.get("source_path"))
                if not spath or not os.path.exists(spath):
                    missing_files.append(spath or name)
                    continue
                model = load_glb_model(spath)
                if model and model.batches:
                    if model.is_rigged and "glb_pose" in item:
                        model.pose_from_dict(item["glb_pose"])
                    if getattr(model, "has_morphs", False) and "glb_morphs" in item:
                        model.morphs_from_dict(item["glb_morphs"])
                    obj = SceneObject(name, "glb", glb_model=model, color=col, source_path=spath)
                    obj.pos = pos
                    obj.rot = rot
                    obj.scale_xyz = sc
                    obj.locked = locked
                    obj.visible = visible
                    new_objects.append(obj)

            elif otype == "obj":
                spath = item.get("source_path")
                if not spath or not os.path.exists(spath):
                    missing_files.append(spath or name)
                    continue
                mesh_data = load_obj_mesh(spath, auto_normalize=True)
                if mesh_data:
                    obj = SceneObject(name, "obj", interleaved_data=mesh_data, color=col, source_path=spath)
                    obj.pos = pos
                    obj.rot = rot
                    obj.scale_xyz = sc
                    obj.locked = locked
                    obj.visible = visible
                    new_objects.append(obj)

        self.objects = new_objects
        self.active_idx = min(max(0, int(data.get("active_idx", 0))), max(0, len(self.objects) - 1))
        self.selected_joint_id = str(data.get("selected_joint_id", "shoulder_l"))
        self.match_canvas = bool(data.get("match_canvas", self.match_canvas))
        self.fit_on_export = bool(data.get("fit_on_export", self.fit_on_export))
        self.show_textures = bool(data.get("show_textures", self.show_textures))
        self.show_detail_bones = bool(data.get("show_detail_bones", self.show_detail_bones))
        self.bone_visual_scale = float(data.get("bone_visual_scale", self.bone_visual_scale))
        self.show_gizmo = bool(data.get("show_gizmo", self.show_gizmo))

        cams = data.get("cameras", [])
        if len(cams) >= 2:
            for i in range(min(3, len(cams))):
                for k in ("rot_x", "rot_y", "pan_x", "pan_y", "zoom", "fov",
                          "fisheye", "circle_frame", "bokeh", "focus_dist",
                          "chromatic_aberration"):
                    if k in cams[i]:
                        self.cameras[i][k] = float(cams[i][k])
                if "auto_focus" in cams[i]:
                    self.cameras[i]["auto_focus"] = bool(cams[i]["auto_focus"])
                if i == 2:
                    for k in ("pov_yaw", "pov_pitch", "pov_fwd", "pov_up"):
                        if k in cams[i]:
                            self.cameras[i][k] = float(cams[i][k])
                    if "pov_hide_head" in cams[i]:
                        self.cameras[i]["pov_hide_head"] = bool(cams[i]["pov_hide_head"])
                    for k in ("pov_obj_name", "pov_joint"):
                        if k in cams[i]:
                            self.cameras[i][k] = str(cams[i][k] or "")
        _raw_cam_idx = int(data.get("active_cam_idx", 0))
        self.active_cam_idx = _raw_cam_idx if _raw_cam_idx in (0, 1, 2) else 0

        lg = data.get("lighting", {})
        self.light_yaw = float(lg.get("yaw", self.light_yaw))
        self.light_pitch = float(lg.get("pitch", self.light_pitch))
        self.light_intensity = float(lg.get("intensity", self.light_intensity))
        self.ambient_light = float(lg.get("ambient", self.ambient_light))

        self.scene_changed.emit()
        return missing_files


_GLOBAL_SCENE = SharedSceneState()


class AspectViewportHost(QWidget):
    def __init__(self, viewport, pause_banner, parent=None):
        super().__init__(parent)
        self.viewport = viewport
        self.pause_banner = pause_banner
        self.viewport.setParent(self)
        self.pause_banner.setParent(self)
        self.pause_banner.hide()
        self.is_paused = False
        self.match_canvas = True
        self.aspect_ratio = _GLOBAL_SCENE.canvas_aspect()
        self.setStyleSheet("background-color: #111317; border: 1px solid #2c313a;")

    def set_paused(self, paused):
        self.is_paused = paused
        self.update_layout()

    def set_aspect(self, ratio, match_canvas=True):
        self.aspect_ratio = ratio if ratio > 0.01 else 1.0
        self.match_canvas = match_canvas
        self.update_layout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_layout()

    def update_layout(self):
        cw = max(1, self.width())
        ch = max(1, self.height())
        if self.is_paused:
            self.viewport.hide()
            self.pause_banner.setGeometry(0, 0, cw, ch)
            self.pause_banner.show()
            return
        self.pause_banner.hide()
        self.viewport.show()
        if not self.match_canvas or self.aspect_ratio <= 0.01:
            self.viewport.setGeometry(0, 0, cw, ch)
            return

        target_w = cw
        target_h = int(round(cw / self.aspect_ratio))
        if target_h > ch:
            target_h = ch
            target_w = int(round(ch * self.aspect_ratio))
        target_w = max(32, target_w)
        target_h = max(32, target_h)
        x = (cw - target_w) // 2
        y = (ch - target_h) // 2
        self.viewport.setGeometry(x, y, target_w, target_h)


class Viewport3D(QOpenGLWidget):
    joint_selected = pyqtSignal(object)
    joint_dragged = pyqtSignal()
    transform_updated = pyqtSignal()

    def __init__(self, parent=None, is_docker=False):
        super().__init__(parent)
        fmt = QSurfaceFormat()
        fmt.setSamples(4)
        self.setFormat(fmt)
        self.setMinimumSize(32, 32)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

        self.is_docker = is_docker
        self.paused = False
        self.last_pos = None
        self.program = None
        self.meshes = {}
        self.obj_vbos = {}
        self.glb_gpu_cache = {}
        self.mannequin_vbos = {}
        self.vbo_grid = None
        self.grid_vert_count = 0

        self.dragging_joint = False
        self.screen_joints = []
        self.transparent_bg = False

        self.gizmo_handles = []
        self.hovered_gizmo = None
        self.active_gizmo = None

        self.modal_mode = None
        self.modal_axis = None
        self.modal_target = None
        self.modal_backup = None

        _GLOBAL_SCENE.scene_changed.connect(self.on_scene_updated)

    def on_scene_updated(self):
        if self.paused:
            return
        self.update()

    def set_paused(self, paused):
        self.paused = paused
        if not paused:
            self.update()

    def _default_hud_text(self):
        st = _GLOBAL_SCENE
        if 0 <= st.active_idx < len(st.objects):
            obj = st.objects[st.active_idx]
            if obj.obj_type == "glb" and obj.glb_model and obj.glb_model.is_rigged:
                j_idx = obj.glb_model.selected_joint
                j_name = dict(obj.glb_model.joint_list).get(j_idx, str(j_idx))
                return tr("hud_bone", j_name)
            elif obj.obj_type == "mannequin":
                j_lbl = tr_joint(st.selected_joint_id, st.selected_joint_id)
                return tr("hud_bone", j_lbl)
            return tr("hud_obj", obj.name)
        return tr("hud_default")

    def _is_currently_selected_joint(self, obj_idx, j_id):
        st = _GLOBAL_SCENE
        if obj_idx != st.active_idx or not (0 <= obj_idx < len(st.objects)):
            return False
        obj = st.objects[obj_idx]
        if obj.obj_type == "mannequin":
            return j_id == st.selected_joint_id
        elif obj.obj_type == "glb" and obj.glb_model is not None:
            return j_id == obj.glb_model.selected_joint
        return False

    def _begin_modal(self, mode):
        st = _GLOBAL_SCENE
        if not (0 <= st.active_idx < len(st.objects)):
            return
        obj = st.objects[st.active_idx]
        if obj.locked:
            st.hud_changed.emit(tr("hud_locked"))
            return

        if obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            j_idx = obj.glb_model.selected_joint
            if j_idx in obj.glb_model.joint_rot:
                self.modal_mode = mode
                self.modal_axis = None
                self.modal_target = "glb_bone"
                self.modal_backup = (
                    list(obj.glb_model.joint_rot[j_idx]),
                    list(obj.glb_model.joint_pos_offset[j_idx]),
                )
                self._emit_modal_hud()
                return

        if obj.obj_type == "mannequin" and obj.mannequin is not None and mode == "rotate":
            j_id = st.selected_joint_id
            self.modal_mode = mode
            self.modal_axis = None
            self.modal_target = "mannequin_bone"
            self.modal_backup = list(obj.mannequin.joint_rot[j_id])
            self._emit_modal_hud()
            return

        self.modal_mode = mode
        self.modal_axis = None
        self.modal_target = "object"
        self.modal_backup = (list(obj.pos), list(obj.rot))
        self._emit_modal_hud()

    def _emit_modal_hud(self):
        if not self.modal_mode:
            _GLOBAL_SCENE.hud_changed.emit(self._default_hud_text())
            return
        act = tr("act_rotate") if self.modal_mode == "rotate" else tr("act_move")
        tgt = tr("tgt_bone") if self.modal_target in ("glb_bone", "mannequin_bone") else tr("tgt_obj")
        ax = tr("modal_axis", self.modal_axis.upper()) if self.modal_axis else tr("modal_free")
        _GLOBAL_SCENE.hud_changed.emit(tr("hud_modal", act, tgt, ax))

    def _cancel_modal(self):
        if not self.modal_mode:
            return
        st = _GLOBAL_SCENE
        if 0 <= st.active_idx < len(st.objects):
            obj = st.objects[st.active_idx]
            if self.modal_target == "glb_bone" and obj.glb_model is not None:
                j_idx = obj.glb_model.selected_joint
                obj.glb_model.joint_rot[j_idx] = list(self.modal_backup[0])
                obj.glb_model.joint_pos_offset[j_idx] = list(self.modal_backup[1])
                obj.glb_model.mark_pose_dirty()
            elif self.modal_target == "mannequin_bone" and obj.mannequin is not None:
                obj.mannequin.joint_rot[st.selected_joint_id] = list(self.modal_backup)
            elif self.modal_target == "object":
                obj.pos[:] = self.modal_backup[0]
                obj.rot[:] = self.modal_backup[1]
                obj.sync_mannequin_transform()
        self.modal_mode = None
        self.modal_axis = None
        self.modal_target = None
        self.modal_backup = None
        self.joint_dragged.emit()
        self.transform_updated.emit()
        st.scene_changed.emit()
        _GLOBAL_SCENE.hud_changed.emit(self._default_hud_text())

    def _confirm_modal(self):
        self.modal_mode = None
        self.modal_axis = None
        self.modal_target = None
        self.modal_backup = None
        _GLOBAL_SCENE.hud_changed.emit(self._default_hud_text())

    def _apply_modal_delta(self, dx, dy):
        st = _GLOBAL_SCENE
        if not self.modal_mode or not (0 <= st.active_idx < len(st.objects)):
            return
        obj = st.objects[st.active_idx]
        ax_idx = {"x": 0, "y": 1, "z": 2}.get(self.modal_axis, None)

        if self.modal_mode == "rotate":
            step = (dx - dy) * 0.75
            if self.modal_target == "glb_bone" and obj.glb_model is not None:
                j_idx = obj.glb_model.selected_joint
                rot = obj.glb_model.joint_rot[j_idx]
                if ax_idx is not None:
                    obj.glb_model.rotate_joint_local(j_idx, ax_idx, step)
                else:
                    rot[0] = max(-360.0, min(360.0, rot[0] + dy * 0.75))
                    rot[1] = max(-360.0, min(360.0, rot[1] + dx * 0.75))
                    obj.glb_model.mark_pose_dirty()
                self.joint_dragged.emit()
            elif self.modal_target == "mannequin_bone" and obj.mannequin is not None:
                rot = obj.mannequin.joint_rot[st.selected_joint_id]
                if ax_idx is not None:
                    rot[ax_idx] = max(-360.0, min(360.0, rot[ax_idx] + step))
                else:
                    rot[0] = max(-360.0, min(360.0, rot[0] + dy * 0.75))
                    rot[1] = max(-360.0, min(360.0, rot[1] + dx * 0.75))
                self.joint_dragged.emit()
            elif self.modal_target == "object":
                if ax_idx is not None:
                    obj.rot[ax_idx] = max(-360.0, min(360.0, obj.rot[ax_idx] + step))
                else:
                    obj.rot[0] = max(-360.0, min(360.0, obj.rot[0] + dy * 0.75))
                    obj.rot[1] = max(-360.0, min(360.0, obj.rot[1] + dx * 0.75))
                obj.sync_mannequin_transform()
                self.transform_updated.emit()

        elif self.modal_mode == "grab":
            cam = st.cam()
            view = QMatrix4x4()
            view.rotate(cam["rot_x"], 1.0, 0.0, 0.0)
            view.rotate(cam["rot_y"], 0.0, 1.0, 0.0)
            cam_right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
            cam_up = QVector3D(view.row(1).x(), view.row(1).y(), view.row(1).z()).normalized()
            cam_fwd = QVector3D(-view.row(2).x(), -view.row(2).y(), -view.row(2).z()).normalized()

            def _axis_drag_step(ax_vec):
                sx = QVector3D.dotProduct(ax_vec, cam_right)
                sy = -QVector3D.dotProduct(ax_vec, cam_up)
                sl = math.hypot(sx, sy)
                if sl < 0.35:
                    dot_fwd = QVector3D.dotProduct(ax_vec, cam_fwd)
                    sign_y = -1.0 if dot_fwd >= 0.0 else 1.0
                    return (dy * sign_y) * 0.008
                return (dx * (sx / sl) + dy * (sy / sl)) * 0.008

            if self.modal_target == "glb_bone" and obj.glb_model is not None:
                j_idx = obj.glb_model.selected_joint
                poff = obj.glb_model.joint_pos_offset[j_idx]
                if ax_idx is not None:
                    _, _, m_axes_n = obj.glb_model.get_joint_norm_basis(j_idx)
                    raw_vec = obj.get_model_matrix().mapVector(QVector3D(*m_axes_n[ax_idx]))
                    sc_axis = max(0.05, raw_vec.length())
                    ax_vec = raw_vec.normalized() if raw_vec.length() > 1e-6 else QVector3D(0.0, 0.0, 1.0)
                    obj.glb_model.translate_joint_along_local_axis(j_idx, ax_idx, _axis_drag_step(ax_vec) / sc_axis)
                else:
                    poff[0] = max(-2.0, min(2.0, poff[0] + dx * 0.008))
                    poff[1] = max(-2.0, min(2.0, poff[1] - dy * 0.008))
                obj.glb_model.mark_pose_dirty()
                self.joint_dragged.emit()
            elif self.modal_target == "object":
                if ax_idx is not None:
                    world_axes = (
                        QVector3D(1.0, 0.0, 0.0),
                        QVector3D(0.0, 1.0, 0.0),
                        QVector3D(0.0, 0.0, 1.0),
                    )
                    obj.pos[ax_idx] = max(-5.0, min(5.0, obj.pos[ax_idx] + _axis_drag_step(world_axes[ax_idx])))
                else:
                    obj.pos[0] = max(-5.0, min(5.0, obj.pos[0] + dx * 0.008))
                    obj.pos[1] = max(-5.0, min(5.0, obj.pos[1] - dy * 0.008))
                obj.sync_mannequin_transform()
                self.transform_updated.emit()

        st.scene_changed.emit()

    def keyPressEvent(self, event):
        if self.paused:
            return
        k = event.key()
        if event.modifiers() & Qt.ControlModifier:
            st = _GLOBAL_SCENE
            if k == Qt.Key_D and (0 <= st.active_idx < len(st.objects)):
                cloned = st.objects[st.active_idx].clone()
                st.objects.append(cloned)
                st.active_idx = len(st.objects) - 1
                st.scene_changed.emit()
                return
            elif k == Qt.Key_C and (0 <= st.active_idx < len(st.objects)):
                st._clipboard_obj = st.objects[st.active_idx].clone(offset=(0.0, 0.0, 0.0))
                return
            elif k == Qt.Key_V and getattr(st, "_clipboard_obj", None) is not None:
                pasted = st._clipboard_obj.clone(offset=(0.0, 0.0, 0.0))
                st.objects.append(pasted)
                st.active_idx = len(st.objects) - 1
                st.scene_changed.emit()
                return
        if k == Qt.Key_R:
            self._begin_modal("rotate")
            return
        elif k == Qt.Key_G:
            self._begin_modal("grab")
            return
        elif self.modal_mode is not None:
            if k == Qt.Key_X:
                self.modal_axis = None if self.modal_axis == "x" else "x"
                self._emit_modal_hud()
                return
            elif k == Qt.Key_Y:
                self.modal_axis = None if self.modal_axis == "y" else "y"
                self._emit_modal_hud()
                return
            elif k == Qt.Key_Z:
                self.modal_axis = None if self.modal_axis == "z" else "z"
                self._emit_modal_hud()
                return
            elif k in (Qt.Key_Return, Qt.Key_Enter):
                self._confirm_modal()
                return
            elif k == Qt.Key_Escape:
                self._cancel_modal()
                return
        super().keyPressEvent(event)

    def _upload_raw_vbo(self, data, floats_per_vert=6):
        vcount = len(data) // floats_per_vert
        raw = (ctypes.c_float * len(data))(*data)
        vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        vbo.create()
        vbo.bind()
        vbo.allocate(bytes(raw), ctypes.sizeof(raw))
        vbo.release()
        return vbo, vcount

    def _upload_index_vbo(self, indices):
        icount = len(indices)
        raw = (ctypes.c_uint * icount)(*indices)
        ebo = QOpenGLBuffer(QOpenGLBuffer.IndexBuffer)
        ebo.create()
        ebo.bind()
        ebo.allocate(bytes(raw), ctypes.sizeof(raw))
        ebo.release()
        return ebo, icount

    def _upload_mesh(self, name, data):
        self.meshes[name] = self._upload_raw_vbo(data, 6)

    def _create_gl_texture(self, raw_bytes):
        if not raw_bytes:
            return 0
        img = QImage.fromData(QByteArray(raw_bytes))
        if img.isNull():
            return 0
        max_dim = 1024
        if img.width() > max_dim or img.height() > max_dim:
            img = img.scaled(max_dim, max_dim, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        img = img.convertToFormat(QImage.Format_RGBA8888)
        w, h = img.width(), img.height()
        ptr = img.bits()
        ptr.setsize(img.byteCount())
        buf = (ctypes.c_ubyte * img.byteCount()).from_buffer_copy(ptr.asstring())

        tex_id = ctypes.c_uint(0)
        libgl.glGenTextures(1, ctypes.byref(tex_id))
        tid = int(tex_id.value)
        if tid == 0:
            return 0
        libgl.glBindTexture(0x0DE1, tid)
        libgl.glPixelStorei(0x0CF5, 1)
        libgl.glTexParameteri(0x0DE1, 0x2801, 0x2601)
        libgl.glTexParameteri(0x0DE1, 0x2800, 0x2601)
        libgl.glTexParameteri(0x0DE1, 0x2802, 0x2901)
        libgl.glTexParameteri(0x0DE1, 0x2803, 0x2901)
        libgl.glTexImage2D(0x0DE1, 0, 0x1908, w, h, 0, 0x1908, 0x1401, buf)
        libgl.glBindTexture(0x0DE1, 0)
        return tid

    def _prune_stale_gpu_resources(self):
        live_ids = {id(o) for o in _GLOBAL_SCENE.objects}
        for oid in list(self.obj_vbos.keys()):
            if oid not in live_ids:
                vbo, _ = self.obj_vbos.pop(oid)
                vbo.destroy()
        for oid in list(self.glb_gpu_cache.keys()):
            if oid not in live_ids:
                entry = self.glb_gpu_cache.pop(oid)
                for b in entry["batches"]:
                    b["vbo"].destroy()
                    b["ebo"].destroy()
                tex_ids = [tid for tid in entry["textures"].values() if tid > 0]
                if tex_ids:
                    arr = (ctypes.c_uint * len(tex_ids))(*tex_ids)
                    libgl.glDeleteTextures(len(tex_ids), arr)

    def initializeGL(self):
        libgl.glEnable(0x0B71)
        self.program = QOpenGLShaderProgram(self)
        self.program.addShaderFromSourceCode(QOpenGLShader.Vertex, VERTEX_SHADER)
        self.program.addShaderFromSourceCode(QOpenGLShader.Fragment, FRAGMENT_SHADER)
        self.program.link()

        self._upload_mesh("box", build_box_mesh())
        self._upload_mesh("sphere", build_sphere_mesh(8, 12))
        self._upload_mesh("cone", build_taper_mesh(0.0, 0.5, 18))
        self._upload_mesh("cylinder", build_taper_mesh(0.5, 0.5, 18))

        grid_data = build_grid_mesh()
        self.vbo_grid, self.grid_vert_count = self._upload_raw_vbo(grid_data, 6)

        self.post_program = QOpenGLShaderProgram(self)
        self.post_program.addShaderFromSourceCode(QOpenGLShader.Vertex, POST_VERTEX_SHADER)
        self.post_program.addShaderFromSourceCode(QOpenGLShader.Fragment, POST_FRAGMENT_SHADER)
        self.post_program.link()

        quad_verts = [
            -1.0, -1.0,  1.0, -1.0,  1.0,  1.0,
            -1.0, -1.0,  1.0,  1.0, -1.0,  1.0,
        ]
        self.vbo_quad, _ = self._upload_raw_vbo(quad_verts, 2)
        self._post_fbo = 0
        self._post_color_tex = 0
        self._post_depth_tex = 0
        self._post_fbo_size = (0, 0)

    def resizeGL(self, w, h):
        libgl.glViewport(0, 0, w, max(1, h))

    def _draw_vbo(self, vbo, vcount, vp, model_mat, color, pos_loc, norm_loc, stride, alpha=1.0):
        self.program.setUniformValue("u_mvp", vp * model_mat)
        self.program.setUniformValue("u_model", model_mat)
        self.program.setUniformValue("u_color", QVector3D(*color))
        self.program.setUniformValue("u_alpha", float(alpha))
        vbo.bind()
        if pos_loc >= 0:
            self.program.enableAttributeArray(pos_loc)
            self.program.setAttributeBuffer(pos_loc, 0x1406, 0, 3, stride)
        if norm_loc >= 0:
            self.program.enableAttributeArray(norm_loc)
            self.program.setAttributeBuffer(norm_loc, 0x1406, 12, 3, stride)
        libgl.glDrawArrays(0x0004, 0, vcount)
        vbo.release()

    def _draw_line_segments(self, line_floats, vp, model_mat, color, pos_loc, norm_loc, alpha=1.0):
        if not line_floats:
            return
        vcount = len(line_floats) // 6
        raw = (ctypes.c_float * len(line_floats))(*line_floats)
        vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        vbo.create()
        vbo.bind()
        vbo.allocate(bytes(raw), ctypes.sizeof(raw))
        self.program.setUniformValue("u_mvp", vp * model_mat)
        self.program.setUniformValue("u_model", model_mat)
        self.program.setUniformValue("u_color", QVector3D(*color))
        self.program.setUniformValue("u_alpha", float(alpha))
        self.program.setAttributeBuffer(pos_loc, 0x1406, 0, 3, 24)
        self.program.setAttributeBuffer(norm_loc, 0x1406, 12, 3, 24)
        libgl.glDrawArrays(0x0001, 0, vcount)
        vbo.release()
        vbo.destroy()

    def _get_mannequin_seg_vbos(self, mannequin):
        mid = id(mannequin)
        cached = self.mannequin_vbos.get(mid)
        if cached is not None and cached[0] == mannequin.morph_version:
            return cached[1]
        if cached is not None:
            for vbo, _ in cached[1].values():
                vbo.destroy()
        seg_map = {}
        for seg_name, (_, vert_data, _) in mannequin.cached_segments.items():
            seg_map[seg_name] = self._upload_raw_vbo(vert_data, 6)
        self.mannequin_vbos[mid] = (mannequin.morph_version, seg_map)
        return seg_map

    def _get_obj_vbo(self, obj):
        oid = id(obj)
        if oid not in self.obj_vbos and obj.pending_data is not None:
            self.obj_vbos[oid] = self._upload_raw_vbo(obj.pending_data, 6)
        return self.obj_vbos.get(oid, (None, 0))

    def _get_glb_gpu(self, obj):
        oid = id(obj)
        model = obj.glb_model
        if model is None:
            return None

        entry = self.glb_gpu_cache.get(oid)
        if entry is None:
            tex_map = {}
            for img_idx, raw_bytes in model.images.items():
                tex_map[img_idx] = self._create_gl_texture(raw_bytes)
            gpu_batches = []
            for b in model.batches:
                vbo, _ = self._upload_raw_vbo(b["vertices"], 8)
                ebo, icount = self._upload_index_vbo(b["indices"])
                img_idx = b["image_idx"]
                tex_id = tex_map.get(img_idx, 0) if img_idx is not None else 0
                gpu_batches.append({
                    "vbo": vbo,
                    "ebo": ebo,
                    "icount": icount,
                    "base_color": b["base_color"],
                    "tex_id": tex_id,
                })
            entry = {
                "textures": tex_map,
                "batches": gpu_batches,
                "pose_ver": model.pose_version,
                "hidden_joint": getattr(model, "_hidden_joint", None),
            }
            self.glb_gpu_cache[oid] = entry
        elif entry["pose_ver"] != model.pose_version:
            cur_hj = getattr(model, "_hidden_joint", None)
            ebo_dirty = (entry.get("hidden_joint", None) != cur_hj)
            batches = model.batches
            for idx, b in enumerate(batches):
                if idx >= len(entry["batches"]):
                    break
                verts = b["vertices"]
                raw = (ctypes.c_float * len(verts))(*verts)
                vbo = entry["batches"][idx]["vbo"]
                vbo.bind()
                vbo.write(0, bytes(raw), ctypes.sizeof(raw))
                vbo.release()
                if ebo_dirty:
                    new_inds = b["indices"]
                    if new_inds:
                        new_ebo, new_icount = self._upload_index_vbo(new_inds)
                        entry["batches"][idx]["ebo"].destroy()
                        entry["batches"][idx]["ebo"] = new_ebo
                        entry["batches"][idx]["icount"] = new_icount
                    else:
                        entry["batches"][idx]["icount"] = 0
            entry["pose_ver"] = model.pose_version
            entry["hidden_joint"] = cur_hj

        return entry

    def _project_world_to_screen(self, wp, vp, w, h):
        clip = vp * QVector4D(wp.x(), wp.y(), wp.z(), 1.0)
        if clip.w() <= 0.001:
            return None
        sx = ((clip.x() / clip.w()) * 0.5 + 0.5) * w
        sy = (1.0 - ((clip.y() / clip.w()) * 0.5 + 0.5)) * h
        return (sx, sy)

    def _unmap_fisheye_cursor(self, mx, my):
        cam = _GLOBAL_SCENE.cam()
        fisheye = float(cam.get("fisheye", 0.0))
        if fisheye <= 0.001:
            return float(mx), float(my)
        w = float(max(1, self.width()))
        h = float(max(1, self.height()))
        aspect = w / h
        u = float(mx) / w
        v = 1.0 - (float(my) / h)
        px = (u - 0.5) * 2.0 * aspect
        py = (v - 0.5) * 2.0
        r = math.hypot(px, py)
        if r < 1e-5:
            return float(mx), float(my)
        t_norm = max(0.0, min(1.0, fisheye / 1.5))
        theta_max = 0.45 + (1.24 - 0.45) * t_norm
        theta = min(r * theta_max, 1.44)
        r_rect = math.tan(theta) / math.tan(theta_max)
        scale = r_rect / r
        map_x = (px * scale) / aspect
        map_y = py * scale
        base_u = map_x * 0.5 + 0.5
        base_v = map_y * 0.5 + 0.5
        return base_u * w, (1.0 - base_v) * h

    def _map_fisheye_screen_pt(self, rx, ry, w, h):
        cam = _GLOBAL_SCENE.cam()
        fisheye = float(cam.get("fisheye", 0.0))
        if fisheye <= 0.001:
            return (float(rx), float(ry))
        w = float(max(1, w))
        h = float(max(1, h))
        aspect = w / h
        base_u = float(rx) / w
        base_v = 1.0 - (float(ry) / h)
        mx = (base_u - 0.5) * 2.0 * aspect
        my = (base_v - 0.5) * 2.0
        r_rect = math.hypot(mx, my)
        if r_rect < 1e-5:
            return (float(rx), float(ry))
        t_norm = max(0.0, min(1.0, fisheye / 1.5))
        theta_max = 0.45 + (1.24 - 0.45) * t_norm
        theta = math.atan(r_rect * math.tan(theta_max))
        r = theta / theta_max
        scale = r / r_rect
        px = (mx * scale) / aspect
        py = my * scale
        u = px * 0.5 + 0.5
        v = py * 0.5 + 0.5
        return (u * w, (1.0 - v) * h)

    def _draw_3d_gizmo(self, gizmo_spec, vp, view, w, h, fov_deg, pos_loc, norm_loc, stride):
        self.gizmo_handles.clear()
        if not gizmo_spec:
            return

        center = gizmo_spec["center"]
        rot_axes = gizmo_spec["rot_axes"]
        move_axes = gizmo_spec["move_axes"]
        rot_target = gizmo_spec["rot_target"]
        move_target = gizmo_spec["move_target"]
        base_world_r = gizmo_spec.get("base_world_r", 0.21)

        c_screen = self._project_world_to_screen(center, vp, w, h)
        if c_screen is None:
            return

        cam_space = view * QVector4D(center.x(), center.y(), center.z(), 1.0)
        depth = max(0.35, -cam_space.z())
        tan_half = math.tan(math.radians(fov_deg * 0.5))
        px_per_unit = h / max(1e-4, 2.0 * depth * tan_half)

        raw_px = base_world_r * px_per_unit
        min_px = max(22.0, min(w, h) * 0.04)
        max_px = max(44.0, min(w, h) * 0.095)
        clamped_px = max(min_px, min(max_px, raw_px))
        R = clamped_px / px_per_unit
        arrow_len = R * 1.12

        sph_vbo, sph_vcount = self.meshes["sphere"]
        cone_vbo, cone_vcount = self.meshes["cone"]
        ident_mat = QMatrix4x4()

        axis_meta = [
            (0, "x", "X", (0.96, 0.26, 0.28)),
            (1, "y", "Y", (0.24, 0.88, 0.40)),
            (2, "z", "Z", (0.24, 0.60, 1.00)),
        ]
        highlight_col = (1.0, 0.92, 0.25)

        active_hid = self.active_gizmo["id"] if self.active_gizmo else self.hovered_gizmo

        cam_right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
        cam_up = QVector3D(view.row(1).x(), view.row(1).y(), view.row(1).z()).normalized()
        outer_r = R * 1.14
        outer_lines = []
        n_seg = 48
        for i in range(n_seg):
            a0 = 2.0 * math.pi * (i / float(n_seg))
            a1 = 2.0 * math.pi * ((i + 1) / float(n_seg))
            p0 = center + cam_right * (outer_r * math.cos(a0)) + cam_up * (outer_r * math.sin(a0))
            p1 = center + cam_right * (outer_r * math.cos(a1)) + cam_up * (outer_r * math.sin(a1))
            outer_lines.extend([p0.x(), p0.y(), p0.z(), 0.0, 1.0, 0.0, p1.x(), p1.y(), p1.z(), 0.0, 1.0, 0.0])
        libgl.glLineWidth(1.2)
        self._draw_line_segments(outer_lines, vp, ident_mat, (0.76, 0.82, 0.90), pos_loc, norm_loc, alpha=0.28)

        for ax_idx, ax_key, ax_lbl, base_col in axis_meta:
            hid = f"rot_{ax_key}"
            is_hi = (active_hid == hid)
            col = highlight_col if is_hi else base_col
            ring_alpha = 0.92 if is_hi else 0.48
            libgl.glLineWidth(3.2 if is_hi else 1.8)

            n_vec = rot_axes[ax_idx].normalized()
            ref = QVector3D(0.0, 1.0, 0.0) if abs(n_vec.y()) < 0.9 else QVector3D(1.0, 0.0, 0.0)
            u_vec = QVector3D.crossProduct(n_vec, ref).normalized()
            v_vec = QVector3D.crossProduct(n_vec, u_vec).normalized()

            ring_lines = []
            screen_pts = []
            world_pts = []
            for i in range(n_seg + 1):
                ang = 2.0 * math.pi * (i / float(n_seg))
                pt = center + u_vec * (R * math.cos(ang)) + v_vec * (R * math.sin(ang))
                world_pts.append(pt)
                sp = self._project_world_to_screen(pt, vp, w, h)
                screen_pts.append(sp)
                if i > 0:
                    prev = world_pts[i - 1]
                    ring_lines.extend([
                        prev.x(), prev.y(), prev.z(), 0.0, 1.0, 0.0,
                        pt.x(), pt.y(), pt.z(), 0.0, 1.0, 0.0
                    ])

            self._draw_line_segments(ring_lines, vp, ident_mat, col, pos_loc, norm_loc, alpha=ring_alpha)

            self.gizmo_handles.append({
                "id": hid,
                "kind": "rotate",
                "target": rot_target,
                "axis_idx": ax_idx,
                "axis_lbl": ax_lbl,
                "center": center,
                "axis_vec": n_vec,
                "ring_radius": R,
                "screen_pts": screen_pts,
                "world_pts": world_pts,
            })

        for ax_idx, ax_key, ax_lbl, base_col in axis_meta:
            hid = f"move_{ax_key}"
            is_hi = (active_hid == hid)
            col = highlight_col if is_hi else base_col
            arr_alpha = 0.94 if is_hi else 0.54
            libgl.glLineWidth(3.4 if is_hi else 2.0)

            d_vec = move_axes[ax_idx].normalized()
            tip = center + d_vec * arrow_len

            shaft = [
                center.x(), center.y(), center.z(), 0.0, 1.0, 0.0,
                tip.x(), tip.y(), tip.z(), 0.0, 1.0, 0.0
            ]
            self._draw_line_segments(shaft, vp, ident_mat, col, pos_loc, norm_loc, alpha=arr_alpha)

            cone_h = R * 0.28 * (1.22 if is_hi else 1.0)
            cone_r = R * 0.13 * (1.22 if is_hi else 1.0)
            cm = QMatrix4x4()
            cm.translate(tip.x(), tip.y(), tip.z())
            cm.rotate(QQuaternion.rotationTo(QVector3D(0.0, 1.0, 0.0), d_vec))
            cm.scale(cone_r, cone_h, cone_r)
            self._draw_vbo(cone_vbo, cone_vcount, vp, cm, col, pos_loc, norm_loc, stride, alpha=arr_alpha)

            sp0 = self._project_world_to_screen(center, vp, w, h)
            sp1 = self._project_world_to_screen(tip + d_vec * (cone_h * 0.5), vp, w, h)
            if sp0 is not None and sp1 is not None:
                self.gizmo_handles.append({
                    "id": hid,
                    "kind": "move",
                    "target": move_target,
                    "axis_idx": ax_idx,
                    "axis_lbl": ax_lbl,
                    "center": center,
                    "axis_vec": d_vec,
                    "arrow_len": arrow_len,
                    "p0_2d": sp0,
                    "p1_2d": sp1,
                })

        libgl.glLineWidth(1.0)
        dot_r = R * 0.085
        dm = QMatrix4x4()
        dm.translate(center.x(), center.y(), center.z())
        dm.scale(dot_r, dot_r, dot_r)
        self._draw_vbo(sph_vbo, sph_vcount, vp, dm, (0.96, 0.97, 1.0), pos_loc, norm_loc, stride, alpha=0.65)

    def _hit_test_gizmo(self, mx, my):
        best_handle = None
        best_dist = 7.5
        best_world_pt = None

        for h in self.gizmo_handles:
            if h["kind"] != "move":
                continue
            ax, ay = h["p0_2d"]
            bx, by = h["p1_2d"]
            d, t = _dist_point_to_seg_2d(mx, my, ax, ay, bx, by)
            if t < 0.22:
                continue
            if d < best_dist:
                best_dist = d
                best_handle = h
                best_world_pt = h["center"]

        if best_handle is not None:
            return best_handle, best_world_pt

        for h in self.gizmo_handles:
            if h["kind"] != "rotate":
                continue
            spts = h["screen_pts"]
            wpts = h["world_pts"]
            for i in range(len(spts) - 1):
                p0 = spts[i]
                p1 = spts[i + 1]
                if p0 is None or p1 is None:
                    continue
                d, t = _dist_point_to_seg_2d(mx, my, p0[0], p0[1], p1[0], p1[1])
                if d < best_dist:
                    best_dist = d
                    best_handle = h
                    best_world_pt = wpts[i] * (1.0 - t) + wpts[i + 1] * t

        return best_handle, best_world_pt

    def _apply_gizmo_drag(self, dx, dy):
        if not self.active_gizmo:
            return
        st = _GLOBAL_SCENE
        if not (0 <= st.active_idx < len(st.objects)):
            return
        obj = st.objects[st.active_idx]
        if obj.locked:
            return

        h = self.active_gizmo["handle"]
        kind = h["kind"]
        target = h["target"]
        ax_idx = h["axis_idx"]
        ax_lbl = h["axis_lbl"]

        if kind == "rotate":
            t2d = self.active_gizmo["tangent_2d"]
            deg_per_px = self.active_gizmo["deg_per_px"]
            proj_px = dx * t2d[0] + dy * t2d[1]
            delta_deg = proj_px * deg_per_px

            if target == "glb_bone" and obj.glb_model is not None:
                j_idx = obj.glb_model.selected_joint
                if j_idx in obj.glb_model.joint_rot:
                    obj.glb_model.rotate_joint_local(j_idx, ax_idx, delta_deg)
                    self.joint_dragged.emit()
                    st.hud_changed.emit(tr("hud_rot_bone", ax_lbl, obj.glb_model.joint_rot[j_idx][ax_idx]))
            elif target == "mannequin_bone" and obj.mannequin is not None:
                j_id = st.selected_joint_id
                rot = obj.mannequin.joint_rot[j_id]
                rot[ax_idx] = max(-360.0, min(360.0, rot[ax_idx] + delta_deg))
                self.joint_dragged.emit()
                st.hud_changed.emit(tr("hud_rot_bone", ax_lbl, rot[ax_idx]))
            elif target == "object":
                obj.rot[ax_idx] = max(-360.0, min(360.0, obj.rot[ax_idx] + delta_deg))
                obj.sync_mannequin_transform()
                self.transform_updated.emit()
                st.hud_changed.emit(tr("hud_rot_obj", ax_lbl, obj.rot[ax_idx]))

        elif kind == "move":
            dir_2d = self.active_gizmo["dir_2d"]
            units_per_px = self.active_gizmo["units_per_px"]
            proj_px = dx * dir_2d[0] + dy * dir_2d[1]
            delta_world = proj_px * units_per_px

            if target == "glb_bone" and obj.glb_model is not None:
                j_idx = obj.glb_model.selected_joint
                if j_idx in obj.glb_model.joint_pos_offset:
                    _, _, m_axes_n = obj.glb_model.get_joint_norm_basis(j_idx)
                    sc_axis = max(0.05, obj.get_model_matrix().mapVector(QVector3D(*m_axes_n[ax_idx])).length())
                    obj.glb_model.translate_joint_along_local_axis(j_idx, ax_idx, delta_world / sc_axis)
                    self.joint_dragged.emit()
                    st.hud_changed.emit(tr("hud_mov_bone", ax_lbl, obj.glb_model.joint_pos_offset[j_idx][ax_idx]))
            elif target == "object":
                obj.pos[ax_idx] = max(-5.0, min(5.0, obj.pos[ax_idx] + delta_world))
                obj.sync_mannequin_transform()
                self.transform_updated.emit()
                st.hud_changed.emit(tr("hud_mov_obj", ax_lbl, obj.pos[ax_idx]))

        st.scene_changed.emit()

    def _render_scene(self, w, h):
        st = _GLOBAL_SCENE
        cam = st.cam()

        if self.program is None:
            return

        w = max(1, int(w))
        h = max(1, int(h))
        fisheye_amt = float(cam.get("fisheye", 0.0))
        bokeh_amt = float(cam.get("bokeh", 0.0))
        ca_amt = float(cam.get("chromatic_aberration", 0.0))
        use_post_fx = (
            getattr(self, "post_program", None) is not None
            and (fisheye_amt > 0.001 or bokeh_amt > 0.001 or ca_amt > 0.001)
        )

        prev_fbo = ctypes.c_int(0)
        libgl.glGetIntegerv(0x8CA6, ctypes.byref(prev_fbo))
        render_w, render_h = w, h

        if use_post_fx:
            ss_scale = 1.4
            ss_w = min(4096, max(2, int(round(w * ss_scale))))
            ss_h = min(4096, max(2, int(round(h * ss_scale))))
            if self._ensure_post_fbo(ss_w, ss_h):
                libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(self._post_fbo))
                libgl.glViewport(0, 0, ctypes.c_int(ss_w), ctypes.c_int(ss_h))
                render_w, render_h = ss_w, ss_h
            else:
                libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(prev_fbo.value))
                libgl.glViewport(0, 0, ctypes.c_int(w), ctypes.c_int(h))
                use_post_fx = False

        if self.transparent_bg:
            libgl.glClearColor(0.0, 0.0, 0.0, 0.0)
        else:
            libgl.glClearColor(0.16, 0.18, 0.22, 1.0)
        libgl.glClear(0x00004000 | 0x00000100)

        self._prune_stale_gpu_resources()
        libgl.glEnable(0x0B71)
        libgl.glDisable(0x0BE2)

        w = max(1, int(w))
        h = max(1, int(h))
        proj = QMatrix4x4()
        view, near_clip, pov_data = _build_camera_view(st, cam)
        proj.perspective(cam["fov"], w / float(h), near_clip, 150.0)
        for _oi, _oo in enumerate(st.objects):
            if _oo.obj_type == "glb" and _oo.glb_model is not None and _oo.glb_model.is_rigged:
                _hj = pov_data["joint_ref"] if (pov_data is not None and pov_data["hide_head"] and _oi == pov_data["obj_idx"]) else None
                _oo.glb_model.set_hidden_joint(_hj)
        vp = proj * view

        yaw = math.radians(st.light_yaw)
        pitch = math.radians(st.light_pitch)
        light_dir = QVector3D(
            math.cos(pitch) * math.cos(yaw),
            math.sin(pitch),
            math.cos(pitch) * math.sin(yaw),
        )

        self.program.bind()
        self.program.setUniformValue("u_light_dir", light_dir)
        self.program.setUniformValue("u_ambient", float(st.ambient_light))
        self.program.setUniformValue("u_diffuse_str", float(st.light_intensity))
        self.program.setUniformValue("u_alpha", 1.0)
        self.program.setUniformValue("u_use_tex", 0)
        self.program.setUniformValue("u_tex", 0)

        pos_loc = self.program.attributeLocation("a_pos")
        norm_loc = self.program.attributeLocation("a_normal")
        uv_loc = self.program.attributeLocation("a_uv")
        if uv_loc >= 0:
            self.program.disableAttributeArray(uv_loc)
        stride = 6 * 4
        if pos_loc >= 0:
            self.program.enableAttributeArray(pos_loc)
        if norm_loc >= 0:
            self.program.enableAttributeArray(norm_loc)

        if not self.transparent_bg:
            libgl.glLineWidth(1.0)
            self.program.setUniformValue("u_unlit", 1)
            self.program.setUniformValue("u_mvp", vp)
            self.program.setUniformValue("u_model", QMatrix4x4())
            self.program.setUniformValue("u_color", QVector3D(0.30, 0.33, 0.40))
            self.vbo_grid.bind()
            self.program.enableAttributeArray(pos_loc)
            self.program.setAttributeBuffer(pos_loc, 0x1406, 0, 3, stride)
            self.program.enableAttributeArray(norm_loc)
            self.program.setAttributeBuffer(norm_loc, 0x1406, 12, 3, stride)
            libgl.glDrawArrays(0x0001, 0, self.grid_vert_count)
            self.vbo_grid.release()

        self.program.setUniformValue("u_unlit", 0)
        if not self.transparent_bg:
            self.screen_joints.clear()

        sph_vbo, sph_vcount = self.meshes["sphere"]
        xray_mannequins = []
        xray_glbs = []
        gizmo_spec = None

        for obj_idx, obj in enumerate(st.objects):
            if not obj.visible:
                continue

            is_active_obj = (obj_idx == st.active_idx)
            avg_sc = max(0.3, min(2.5, (abs(obj.scale_xyz[0]) + abs(obj.scale_xyz[1]) + abs(obj.scale_xyz[2])) / 3.0))

            if obj.obj_type == "mannequin" and obj.mannequin is not None:
                obj.sync_mannequin_transform()
                jmats, joints_vis = obj.mannequin.evaluate_skeleton()
                seg_vbos = self._get_mannequin_seg_vbos(obj.mannequin)

                for seg_name, (j_id, _, col) in obj.mannequin.cached_segments.items():
                    if pov_data is not None and pov_data["hide_head"] and obj_idx == pov_data["obj_idx"] and j_id == pov_data["joint_ref"]:
                        continue
                    vbo, vcount = seg_vbos[seg_name]
                    self._draw_vbo(vbo, vcount, vp, jmats[j_id], col, pos_loc, norm_loc, stride, alpha=1.0)

                if not obj.locked and not self.transparent_bg:
                    xray_mannequins.append((obj_idx, joints_vis))
                    if is_active_obj and st.show_gizmo:
                        sel_j = st.selected_joint_id
                        jm = jmats.get(sel_j)
                        if jm is not None:
                            center = QVector3D(jm.column(3).x(), jm.column(3).y(), jm.column(3).z())
                            rx_a = QVector3D(jm.column(0).x(), jm.column(0).y(), jm.column(0).z()).normalized()
                            ry_a = QVector3D(jm.column(1).x(), jm.column(1).y(), jm.column(1).z()).normalized()
                            rz_a = QVector3D(jm.column(2).x(), jm.column(2).y(), jm.column(2).z()).normalized()
                            gizmo_spec = {
                                "center": center,
                                "rot_axes": (rx_a, ry_a, rz_a),
                                "move_axes": (QVector3D(1.0, 0.0, 0.0), QVector3D(0.0, 1.0, 0.0), QVector3D(0.0, 0.0, 1.0)),
                                "rot_target": "mannequin_bone",
                                "move_target": "object",
                                "base_world_r": 0.21 * avg_sc,
                            }

            elif obj.obj_type == "primitive":
                m_mat = obj.get_model_matrix()
                col = (0.76, 0.84, 0.94) if (is_active_obj and not self.transparent_bg) else obj.color
                pvbo, pvcount = self.meshes[obj.prim_shape]
                self._draw_vbo(pvbo, pvcount, vp, m_mat, col, pos_loc, norm_loc, stride, alpha=1.0)

                if is_active_obj and not obj.locked and not self.transparent_bg and st.show_gizmo:
                    center = QVector3D(obj.pos[0], obj.pos[1], obj.pos[2])
                    rx_a = QVector3D(m_mat.column(0).x(), m_mat.column(0).y(), m_mat.column(0).z()).normalized()
                    ry_a = QVector3D(m_mat.column(1).x(), m_mat.column(1).y(), m_mat.column(1).z()).normalized()
                    rz_a = QVector3D(m_mat.column(2).x(), m_mat.column(2).y(), m_mat.column(2).z()).normalized()
                    gizmo_spec = {
                        "center": center,
                        "rot_axes": (rx_a, ry_a, rz_a),
                        "move_axes": (QVector3D(1.0, 0.0, 0.0), QVector3D(0.0, 1.0, 0.0), QVector3D(0.0, 0.0, 1.0)),
                        "rot_target": "object",
                        "move_target": "object",
                        "base_world_r": 0.26 * avg_sc,
                    }

            elif obj.obj_type == "glb" and obj.glb_model is not None:
                gpu = self._get_glb_gpu(obj)
                if gpu is None:
                    continue
                m_mat = obj.get_model_matrix()
                mvp_mat = vp * m_mat
                self.program.setUniformValue("u_mvp", mvp_mat)
                self.program.setUniformValue("u_model", m_mat)
                self.program.setUniformValue("u_alpha", 1.0)
                glb_stride = 8 * 4
                libgl.glActiveTexture(0x84C0)

                for b in gpu["batches"]:
                    vbo = b["vbo"]
                    ebo = b["ebo"]
                    icount = b["icount"]
                    if icount == 0:
                        continue
                    vbo.bind()
                    ebo.bind()
                    self.program.setAttributeBuffer(pos_loc, 0x1406, 0, 3, glb_stride)
                    self.program.setAttributeBuffer(norm_loc, 0x1406, 12, 3, glb_stride)

                    if st.show_textures:
                        self.program.setUniformValue("u_color", QVector3D(*b["base_color"]))
                        if b["tex_id"] > 0 and uv_loc >= 0:
                            libgl.glBindTexture(0x0DE1, b["tex_id"])
                            self.program.enableAttributeArray(uv_loc)
                            self.program.setAttributeBuffer(uv_loc, 0x1406, 24, 2, glb_stride)
                            self.program.setUniformValue("u_use_tex", 1)
                        else:
                            if uv_loc >= 0:
                                self.program.disableAttributeArray(uv_loc)
                            self.program.setUniformValue("u_use_tex", 0)
                    else:
                        if uv_loc >= 0:
                            self.program.disableAttributeArray(uv_loc)
                        self.program.setUniformValue("u_use_tex", 0)
                        self.program.setUniformValue("u_color", QVector3D(*obj.color))

                    libgl.glDrawElements(0x0004, icount, 0x1405, None)
                    ebo.release()
                    vbo.release()

                libgl.glBindTexture(0x0DE1, 0)
                if uv_loc >= 0:
                    self.program.disableAttributeArray(uv_loc)
                self.program.setUniformValue("u_use_tex", 0)

                if not obj.locked and not self.transparent_bg:
                    if obj.glb_model.is_rigged:
                        xray_glbs.append((obj_idx, obj, m_mat))
                        if is_active_obj and st.show_gizmo:
                            j_idx = obj.glb_model.selected_joint
                            jpos_n, r_axes_n, m_axes_n = obj.glb_model.get_joint_norm_basis(j_idx)
                            wp4 = m_mat * QVector4D(jpos_n[0], jpos_n[1], jpos_n[2], 1.0)
                            center = QVector3D(wp4.x(), wp4.y(), wp4.z())
                            rx_a = m_mat.mapVector(QVector3D(*r_axes_n[0])).normalized()
                            ry_a = m_mat.mapVector(QVector3D(*r_axes_n[1])).normalized()
                            rz_a = m_mat.mapVector(QVector3D(*r_axes_n[2])).normalized()
                            mx_a = m_mat.mapVector(QVector3D(*m_axes_n[0])).normalized()
                            my_a = m_mat.mapVector(QVector3D(*m_axes_n[1])).normalized()
                            mz_a = m_mat.mapVector(QVector3D(*m_axes_n[2])).normalized()
                            gizmo_spec = {
                                "center": center,
                                "rot_axes": (rx_a, ry_a, rz_a),
                                "move_axes": (mx_a, my_a, mz_a),
                                "rot_target": "glb_bone",
                                "move_target": "glb_bone",
                                "base_world_r": 0.21 * avg_sc,
                            }
                    elif is_active_obj and st.show_gizmo:
                        center = QVector3D(obj.pos[0], obj.pos[1] + 1.0, obj.pos[2])
                        rx_a = QVector3D(m_mat.column(0).x(), m_mat.column(0).y(), m_mat.column(0).z()).normalized()
                        ry_a = QVector3D(m_mat.column(1).x(), m_mat.column(1).y(), m_mat.column(1).z()).normalized()
                        rz_a = QVector3D(m_mat.column(2).x(), m_mat.column(2).y(), m_mat.column(2).z()).normalized()
                        gizmo_spec = {
                            "center": center,
                            "rot_axes": (rx_a, ry_a, rz_a),
                            "move_axes": (QVector3D(1.0, 0.0, 0.0), QVector3D(0.0, 1.0, 0.0), QVector3D(0.0, 0.0, 1.0)),
                            "rot_target": "object",
                            "move_target": "object",
                            "base_world_r": 0.26 * avg_sc,
                        }

            else:
                vbo, vcount = self._get_obj_vbo(obj)
                if vbo is None or vcount == 0:
                    continue
                m_mat = obj.get_model_matrix()
                self._draw_vbo(vbo, vcount, vp, m_mat, obj.color, pos_loc, norm_loc, stride, alpha=1.0)
                if is_active_obj and not obj.locked and not self.transparent_bg and st.show_gizmo:
                    center = QVector3D(obj.pos[0], obj.pos[1], obj.pos[2])
                    rx_a = QVector3D(m_mat.column(0).x(), m_mat.column(0).y(), m_mat.column(0).z()).normalized()
                    ry_a = QVector3D(m_mat.column(1).x(), m_mat.column(1).y(), m_mat.column(1).z()).normalized()
                    rz_a = QVector3D(m_mat.column(2).x(), m_mat.column(2).y(), m_mat.column(2).z()).normalized()
                    gizmo_spec = {
                        "center": center,
                        "rot_axes": (rx_a, ry_a, rz_a),
                        "move_axes": (QVector3D(1.0, 0.0, 0.0), QVector3D(0.0, 1.0, 0.0), QVector3D(0.0, 0.0, 1.0)),
                        "rot_target": "object",
                        "move_target": "object",
                        "base_world_r": 0.26 * avg_sc,
                    }

        if not self.transparent_bg and (xray_mannequins or xray_glbs or gizmo_spec):
            libgl.glDisable(0x0B71)
            libgl.glEnable(0x0BE2)
            libgl.glBlendFunc(0x0302, 0x0303)
            self.program.setUniformValue("u_unlit", 1)
            libgl.glLineWidth(1.5)
            vscale = max(0.25, min(2.5, float(st.bone_visual_scale)))

            for obj_idx, joints_vis in xray_mannequins:
                is_active_obj = (obj_idx == st.active_idx)
                for j_id, wp, radius in joints_vis:
                    if pov_data is not None and pov_data["hide_head"] and obj_idx == pov_data["obj_idx"] and j_id == pov_data["joint_ref"]:
                        continue
                    is_sel = is_active_obj and (j_id == st.selected_joint_id)
                    col = (1.0, 0.72, 0.12) if is_sel else (0.18, 0.80, 1.0)
                    r = radius * 0.34 * vscale * (1.28 if is_sel else 1.0)
                    m = QMatrix4x4()
                    m.translate(wp.x(), wp.y(), wp.z())
                    m.scale(r, r, r)
                    self._draw_vbo(sph_vbo, sph_vcount, vp, m, col, pos_loc, norm_loc, stride, alpha=0.82)

                    sp = self._project_world_to_screen(wp, vp, w, h)
                    if sp is not None:
                        self.screen_joints.append((sp[0], sp[1], obj_idx, j_id))

            for obj_idx, obj, m_mat in xray_glbs:
                is_active_obj = (obj_idx == st.active_idx)
                inc_det = bool(st.show_detail_bones)
                bone_segs = obj.glb_model.get_bone_segments(include_detail=inc_det)
                j_positions = obj.glb_model.get_joint_positions(include_detail=inc_det)

                normal_lines = []
                active_lines = []
                for p0, p1, pid, cid, is_det in bone_segs:
                    target_buf = active_lines if (is_active_obj and cid == obj.glb_model.selected_joint) else normal_lines
                    target_buf.extend([p0[0], p0[1], p0[2], 0.0, 1.0, 0.0, p1[0], p1[1], p1[2], 0.0, 1.0, 0.0])

                if normal_lines:
                    line_col = (0.18, 0.82, 1.0) if is_active_obj else (0.45, 0.58, 0.70)
                    self._draw_line_segments(normal_lines, vp, m_mat, line_col, pos_loc, norm_loc, alpha=0.68)
                if active_lines:
                    self._draw_line_segments(active_lines, vp, m_mat, (1.0, 0.72, 0.12), pos_loc, norm_loc, alpha=0.85)

                base_r = obj.glb_model.joint_radius * vscale
                for j_idx, _, (jx, jy, jz), is_det in j_positions:
                    if pov_data is not None and pov_data["hide_head"] and obj_idx == pov_data["obj_idx"] and j_idx == pov_data["joint_ref"]:
                        continue
                    wp4 = m_mat * QVector4D(jx, jy, jz, 1.0)
                    wp = QVector3D(wp4.x(), wp4.y(), wp4.z())
                    is_sel = is_active_obj and (j_idx == obj.glb_model.selected_joint)
                    if is_sel:
                        col = (1.0, 0.74, 0.14)
                        r = base_r * 1.35
                    elif is_det:
                        col = (0.58, 0.76, 0.98)
                        r = base_r * 0.62
                    else:
                        col = (0.14, 0.86, 1.0) if is_active_obj else (0.45, 0.65, 0.82)
                        r = base_r

                    jm = QMatrix4x4()
                    jm.translate(wp.x(), wp.y(), wp.z())
                    jm.scale(r, r, r)
                    self._draw_vbo(sph_vbo, sph_vcount, vp, jm, col, pos_loc, norm_loc, stride, alpha=0.82)

                    sp = self._project_world_to_screen(wp, vp, w, h)
                    if sp is not None:
                        self.screen_joints.append((sp[0], sp[1], obj_idx, j_idx))

            self._draw_3d_gizmo(gizmo_spec, vp, view, w, h, cam["fov"], pos_loc, norm_loc, stride)
            libgl.glLineWidth(1.0)
            libgl.glDisable(0x0BE2)
            libgl.glEnable(0x0B71)

        self.program.release()

        if use_post_fx:
            libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(prev_fbo.value))
            libgl.glViewport(0, 0, ctypes.c_int(w), ctypes.c_int(h))
            focus_dist = self._compute_autofocus_dist(st, view) if cam.get("auto_focus", True) else float(cam.get("focus_dist", 3.2))
            if cam.get("auto_focus", True):
                cam["focus_dist"] = focus_dist
            self._run_camera_post_fx(w, h, render_w, render_h, cam, focus_dist)

    def _ensure_post_fbo(self, w, h):
        if getattr(self, "_post_fbo", 0) != 0 and getattr(self, "_post_fbo_size", (0, 0)) == (w, h):
            return True

        if getattr(self, "_post_fbo", 0) != 0:
            arr_fbo = (ctypes.c_uint * 1)(self._post_fbo)
            libgl.glDeleteFramebuffers(1, arr_fbo)
            self._post_fbo = 0
        old_texs = [t for t in (getattr(self, "_post_color_tex", 0), getattr(self, "_post_depth_tex", 0)) if t > 0]
        if old_texs:
            arr_tex = (ctypes.c_uint * len(old_texs))(*old_texs)
            libgl.glDeleteTextures(len(old_texs), arr_tex)
        self._post_color_tex = 0
        self._post_depth_tex = 0

        fbo_id = ctypes.c_uint(0)
        libgl.glGenFramebuffers(1, ctypes.byref(fbo_id))
        if int(fbo_id.value) == 0:
            return False

        tex_ids = (ctypes.c_uint * 2)()
        libgl.glGenTextures(2, tex_ids)
        ctex, dtex = int(tex_ids[0]), int(tex_ids[1])
        if ctex == 0 or dtex == 0:
            return False

        # Textura de color RGBA8 con filtrado lineal
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(ctex))
        libgl.glTexParameteri(0x0DE1, 0x2801, 0x2601)
        libgl.glTexParameteri(0x0DE1, 0x2800, 0x2601)
        libgl.glTexParameteri(0x0DE1, 0x2802, 0x812F)
        libgl.glTexParameteri(0x0DE1, 0x2803, 0x812F)
        libgl.glTexImage2D(0x0DE1, 0, 0x1908, ctypes.c_int(w), ctypes.c_int(h), 0, 0x1908, 0x1401, None)

        # Textura de profundidad real 24-bit con NearestFilter
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(dtex))
        libgl.glTexParameteri(0x0DE1, 0x2801, 0x2600)
        libgl.glTexParameteri(0x0DE1, 0x2800, 0x2600)
        libgl.glTexParameteri(0x0DE1, 0x2802, 0x812F)
        libgl.glTexParameteri(0x0DE1, 0x2803, 0x812F)
        libgl.glTexImage2D(0x0DE1, 0, 0x81A6, ctypes.c_int(w), ctypes.c_int(h), 0, 0x1902, 0x1405, None)
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(0))

        libgl.glBindFramebuffer(0x8D40, fbo_id)
        libgl.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, ctypes.c_uint(ctex), 0)
        libgl.glFramebufferTexture2D(0x8D40, 0x8D00, 0x0DE1, ctypes.c_uint(dtex), 0)
        status = libgl.glCheckFramebufferStatus(0x8D40)
        libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(self.defaultFramebufferObject()))

        if status != 0x8CD5:
            return False

        self._post_fbo = int(fbo_id.value)
        self._post_color_tex = ctex
        self._post_depth_tex = dtex
        self._post_fbo_size = (w, h)
        return True

    def _compute_autofocus_dist(self, st, view_mat):
        cam = st.cam()
        if st.active_cam_idx == 2:
            pov_d = _build_pov_data(st, cam)
            if pov_d is not None and st.active_idx == pov_d["obj_idx"]:
                return max(0.25, min(12.0, float(cam.get("focus_dist", 3.2))))
        target_world = QVector3D(0.0, 0.85, 0.0)
        if 0 <= st.active_idx < len(st.objects):
            obj = st.objects[st.active_idx]
            target_world = QVector3D(obj.pos[0], obj.pos[1], obj.pos[2])
            if obj.obj_type == "mannequin" and obj.mannequin is not None:
                jmats, _ = obj.mannequin.evaluate_skeleton()
                j_id = st.selected_joint_id
                if j_id in jmats:
                    col = jmats[j_id].column(3)
                    target_world = QVector3D(col.x(), col.y(), col.z())
            elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
                j_idx = obj.glb_model.selected_joint
                if hasattr(obj.glb_model, "get_joint_world_pos"):
                    jp = obj.glb_model.get_joint_world_pos(j_idx)
                    if jp is not None:
                        target_world = obj.get_model_matrix().map(jp)
        v_pos = view_mat.map(target_world)
        return max(0.25, min(12.0, float(v_pos.length())))

    def _run_camera_post_fx(self, out_w, out_h, tex_w, tex_h, cam, focus_dist):
        libgl.glDisable(0x0B71)
        libgl.glDisable(0x0BE2)
        if self.transparent_bg:
            libgl.glClearColor(0.0, 0.0, 0.0, 0.0)
        else:
            libgl.glClearColor(0.03, 0.04, 0.06, 1.0)
        libgl.glClear(0x00004000)

        self.post_program.bind()
        self.post_program.setUniformValue("u_resolution", float(tex_w), float(tex_h))
        self.post_program.setUniformValue("u_aspect", float(out_w) / float(max(1, out_h)))
        self.post_program.setUniformValue("u_near", 0.1)
        self.post_program.setUniformValue("u_far", 150.0)
        self.post_program.setUniformValue("u_fisheye", float(cam.get("fisheye", 0.0)))
        self.post_program.setUniformValue("u_circle_frame", float(cam.get("circle_frame", 0.0)))
        self.post_program.setUniformValue("u_bokeh", float(cam.get("bokeh", 0.0)))
        self.post_program.setUniformValue("u_focus_dist", float(focus_dist))
        self.post_program.setUniformValue("u_ca", float(cam.get("chromatic_aberration", 0.0)))
        self.post_program.setUniformValue("u_transparent", 1 if self.transparent_bg else 0)

        libgl.glActiveTexture(0x84C0)
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(self._post_color_tex))
        self.post_program.setUniformValue("u_color_tex", 0)

        libgl.glActiveTexture(0x84C1)
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(self._post_depth_tex))
        self.post_program.setUniformValue("u_depth_tex", 1)

        pos_loc = self.post_program.attributeLocation("a_pos")
        self.vbo_quad.bind()
        self.post_program.enableAttributeArray(pos_loc)
        self.post_program.setAttributeBuffer(pos_loc, 0x1406, 0, 2, 8)
        libgl.glDrawArrays(0x0004, 0, 6)
        self.post_program.disableAttributeArray(pos_loc)
        self.vbo_quad.release()

        libgl.glActiveTexture(0x84C1)
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(0))
        libgl.glActiveTexture(0x84C0)
        libgl.glBindTexture(0x0DE1, ctypes.c_uint(0))
        self.post_program.release()
        libgl.glEnable(0x0B71)

    def paintGL(self):
        if self.paused:
            return
        w = max(1, self.width())
        h = max(1, self.height())
        libgl.glViewport(0, 0, w, h)
        self._render_scene(w, h)

    def render_to_image(self, target_w, target_h):
        target_w = max(32, int(target_w))
        target_h = max(32, int(target_h))
        self.makeCurrent()
        if self.program is None:
            self.initializeGL()

        def _sample_grid_max(w_px, h_px):
            px = (ctypes.c_ubyte * 4)()
            mr = mg = mb = ma = 0
            for fx in (0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9):
                for fy in (0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9):
                    sx = int(max(0, min(w_px - 1, w_px * fx)))
                    sy = int(max(0, min(h_px - 1, h_px * fy)))
                    libgl.glReadPixels(
                        ctypes.c_int(sx), ctypes.c_int(sy),
                        ctypes.c_int(1), ctypes.c_int(1),
                        0x1908, 0x1401, px,
                    )
                    if int(px[0]) > mr: mr = int(px[0])
                    if int(px[1]) > mg: mg = int(px[1])
                    if int(px[2]) > mb: mb = int(px[2])
                    if int(px[3]) > ma: ma = int(px[3])
            return (mr, mg, mb, ma)

        def _write_debug_log(text):
            try:
                cache_dir = os.path.expanduser("~/.cache")
                os.makedirs(cache_dir, exist_ok=True)
                with open(os.path.join(cache_dir, "k3d_export_debug.txt"), "w", encoding="utf-8") as df:
                    df.write(text + "\n")
            except Exception:
                pass

        prev_trans = self.transparent_bg
        self.transparent_bg = True
        cam = _GLOBAL_SCENE.cam()
        will_post_fx = (
            getattr(self, "post_program", None) is not None
            and (
                float(cam.get("fisheye", 0.0)) > 0.001
                or float(cam.get("bokeh", 0.0)) > 0.001
                or float(cam.get("chromatic_aberration", 0.0)) > 0.001
            )
        )

        try:
            if will_post_fx:
                out_fbo = ctypes.c_uint(0)
                out_tex = ctypes.c_uint(0)
                libgl.glGenFramebuffers(1, ctypes.byref(out_fbo))
                libgl.glGenTextures(1, ctypes.byref(out_tex))
                out_fbo_id = int(out_fbo.value)
                out_tex_id = int(out_tex.value)
                try:
                    libgl.glActiveTexture(0x84C0)
                    libgl.glBindTexture(0x0DE1, out_tex)
                    libgl.glTexParameteri(0x0DE1, 0x2801, 0x2601)
                    libgl.glTexParameteri(0x0DE1, 0x2800, 0x2601)
                    libgl.glTexParameteri(0x0DE1, 0x2802, 0x812F)
                    libgl.glTexParameteri(0x0DE1, 0x2803, 0x812F)
                    libgl.glTexImage2D(
                        0x0DE1, 0, 0x1908,
                        ctypes.c_int(target_w), ctypes.c_int(target_h),
                        0, 0x1908, 0x1401, None,
                    )
                    libgl.glBindTexture(0x0DE1, ctypes.c_uint(0))

                    libgl.glBindFramebuffer(0x8D40, out_fbo)
                    libgl.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, out_tex, 0)
                    for fn_name in ("glDrawBuffer", "glReadBuffer"):
                        if hasattr(libgl, fn_name):
                            try:
                                getattr(libgl, fn_name)(0x8CE0)
                            except Exception:
                                pass
                    out_st = int(libgl.glCheckFramebufferStatus(0x8D40))
                    if out_st == 0x8CD5:
                        libgl.glDisable(0x0C11)
                        libgl.glDisable(0x0B90)
                        libgl.glDisable(0x0B44)
                        libgl.glDisable(0x0B71)
                        libgl.glDisable(0x0BE2)
                        libgl.glColorMask(1, 1, 1, 1)
                        libgl.glDepthMask(1)
                        libgl.glViewport(0, 0, ctypes.c_int(target_w), ctypes.c_int(target_h))
                        # Limpiar errores previos antes del render
                        for _ in range(8):
                            if int(libgl.glGetError()) == 0:
                                break

                        self._render_scene(target_w, target_h)
                        libgl.glFinish()
                        err_after = int(libgl.glGetError())

                        libgl.glBindFramebuffer(0x8D40, out_fbo)
                        if hasattr(libgl, "glReadBuffer"):
                            try:
                                libgl.glReadBuffer(0x8CE0)
                            except Exception:
                                pass
                        out_rgba = _sample_grid_max(target_w, target_h)

                        libgl.glPixelStorei(0x0D05, 1)
                        buf = (ctypes.c_ubyte * (target_w * target_h * 4))()
                        libgl.glReadPixels(
                            0, 0, ctypes.c_int(target_w), ctypes.c_int(target_h),
                            0x1908, 0x1401, buf,
                        )
                        raw_b = bytes(buf)
                        raw_max_a = max(raw_b[3::4]) if len(raw_b) >= 4 else 0
                        raw_max_r = max(raw_b[0::4]) if len(raw_b) >= 4 else 0

                        post_id = int(getattr(self, "_post_fbo", 0) or 0)
                        post_sz = getattr(self, "_post_fbo_size", (0, 0))
                        post_st = -1
                        post_rgba = (-1, -1, -1, -1)
                        if post_id:
                            libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(post_id))
                            post_st = int(libgl.glCheckFramebufferStatus(0x8D40))
                            pw, ph = int(post_sz[0] or 0), int(post_sz[1] or 0)
                            if pw > 0 and ph > 0:
                                post_rgba = _sample_grid_max(pw, ph)
                            libgl.glBindFramebuffer(0x8D40, out_fbo)

                        cm = (ctypes.c_ubyte * 4)()
                        libgl.glGetBooleanv(0x0C23, cm)
                        vp_cur = (ctypes.c_int * 4)()
                        libgl.glGetIntegerv(0x0BA2, vp_cur)
                        pp_linked = self.post_program.isLinked() if self.post_program else False
                        pp_log = self.post_program.log() if self.post_program else ""

                        dbg_short = (
                            f"raw_out out={out_fbo_id} st={hex(out_st)} err={hex(err_after)} "
                            f"post={post_id} pst={hex(post_st) if post_st >= 0 else post_st} "
                            f"psz={post_sz[0]}x{post_sz[1]} prgba={post_rgba} "
                            f"orgba={out_rgba} rawA={raw_max_a} rawR={raw_max_r}"
                        )
                        dbg_full = (
                            dbg_short
                            + f"\ncam_fx=({cam.get('fisheye',0)}, {cam.get('bokeh',0)}, {cam.get('chromatic_aberration',0)})"
                            + f" cmask={[int(x) for x in cm]} vp={[int(x) for x in vp_cur]}"
                            + f" post_linked={pp_linked} post_log={pp_log!r}"
                        )
                        self._last_export_debug = dbg_short
                        if raw_max_a == 0:
                            _write_debug_log(dbg_full)

                        q_raw = QImage(raw_b, target_w, target_h, target_w * 4, QImage.Format_RGBA8888)
                        img = q_raw.mirrored(False, True).copy()
                        return img
                finally:
                    libgl.glBindTexture(0x0DE1, ctypes.c_uint(0))
                    libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(self.defaultFramebufferObject()))
                    if out_fbo_id:
                        libgl.glDeleteFramebuffers(1, (ctypes.c_uint * 1)(out_fbo_id))
                    if out_tex_id:
                        libgl.glDeleteTextures(1, (ctypes.c_uint * 1)(out_tex_id))
                    libgl.glViewport(0, 0, ctypes.c_int(max(1, self.width())), ctypes.c_int(max(1, self.height())))

            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setAttachment(QOpenGLFramebufferObject.CombinedDepthStencil)
            if not will_post_fx:
                fmt.setSamples(4)
            fbo = QOpenGLFramebufferObject(target_w, target_h, fmt)
            if not fbo.isValid():
                fmt_plain = QOpenGLFramebufferObjectFormat()
                fmt_plain.setAttachment(QOpenGLFramebufferObject.CombinedDepthStencil)
                fbo = QOpenGLFramebufferObject(target_w, target_h, fmt_plain)

            if fbo.isValid() and fbo.bind():
                libgl.glViewport(0, 0, ctypes.c_int(target_w), ctypes.c_int(target_h))
                self._render_scene(target_w, target_h)
                libgl.glFinish()
                img = fbo.toImage()
                fbo.release()
                del fbo
                libgl.glBindFramebuffer(0x8D40, ctypes.c_uint(self.defaultFramebufferObject()))
                libgl.glViewport(0, 0, ctypes.c_int(max(1, self.width())), ctypes.c_int(max(1, self.height())))
                return img
        finally:
            self.transparent_bg = prev_trans
            self.doneCurrent()
            self.update()

        self.transparent_bg = True
        self.repaint()
        img = self.grabFramebuffer()
        self.transparent_bg = False
        self.update()
        return img
    def mousePressEvent(self, event):
        if self.paused:
            return
        self.setFocus(Qt.MouseFocusReason)
        st = _GLOBAL_SCENE
        self.last_pos = event.pos()

        if self.modal_mode is not None:
            if event.button() == Qt.LeftButton:
                self._confirm_modal()
            elif event.button() == Qt.RightButton:
                self._cancel_modal()
            return

        self.dragging_joint = False
        self.active_gizmo = None

        if (event.buttons() & Qt.LeftButton) and not (event.modifiers() & Qt.ShiftModifier):
            mx, my = self._unmap_fisheye_cursor(event.x(), event.y())

            best = None
            best_d = 12.0
            for sx, sy, obj_idx, j_id in self.screen_joints:
                if self._is_currently_selected_joint(obj_idx, j_id):
                    continue
                d = math.hypot(mx - sx, my - sy)
                if d < best_d:
                    best_d = d
                    best = (obj_idx, j_id)

            if best is not None:
                obj_idx, j_id = best
                st.active_idx = obj_idx
                obj = st.objects[obj_idx]
                if obj.obj_type == "mannequin":
                    st.selected_joint_id = j_id
                elif obj.obj_type == "glb" and obj.glb_model is not None:
                    obj.glb_model.selected_joint = j_id
                self.dragging_joint = True
                self.hovered_gizmo = None
                self.joint_selected.emit(j_id)
                st.hud_changed.emit(self._default_hud_text())
                st.scene_changed.emit()
                return

            if st.show_gizmo and self.gizmo_handles:
                gh, grab_pt = self._hit_test_gizmo(mx, my)
                if gh is not None:
                    w = max(1, self.width())
                    h = max(1, self.height())
                    cam = st.cam()
                    proj = QMatrix4x4()
                    view, near_clip, _ = _build_camera_view(st, cam)
                    proj.perspective(cam["fov"], w / float(h), near_clip, 150.0)
                    vp = proj * view

                    if gh["kind"] == "rotate":
                        r_vec = grab_pt - gh["center"]
                        tang_3d = QVector3D.crossProduct(gh["axis_vec"], r_vec)
                        if tang_3d.length() < 1e-6:
                            tang_3d = QVector3D(1.0, 0.0, 0.0)
                        tang_3d.normalize()
                        sp0 = self._project_world_to_screen(grab_pt, vp, w, h)
                        sp1 = self._project_world_to_screen(grab_pt + tang_3d * (gh["ring_radius"] * 0.25), vp, w, h)
                        if sp0 and sp1:
                            sp0 = self._map_fisheye_screen_pt(sp0[0], sp0[1], w, h)
                            sp1 = self._map_fisheye_screen_pt(sp1[0], sp1[1], w, h)
                            tx, ty = sp1[0] - sp0[0], sp1[1] - sp0[1]
                            tl = math.hypot(tx, ty)
                            t2d = (tx / tl, ty / tl) if tl > 1e-4 else (1.0, 0.0)
                        else:
                            t2d = (1.0, 0.0)

                        c_sp = self._project_world_to_screen(gh["center"], vp, w, h)
                        g_sp = self._project_world_to_screen(grab_pt, vp, w, h)
                        r_px = math.hypot(g_sp[0] - c_sp[0], g_sp[1] - c_sp[1]) if (c_sp and g_sp) else 45.0
                        deg_per_px = 180.0 / max(36.0, math.pi * max(20.0, r_px))

                        self.active_gizmo = {
                            "id": gh["id"],
                            "handle": gh,
                            "tangent_2d": t2d,
                            "deg_per_px": deg_per_px,
                        }
                    else:
                        d_vec = gh["axis_vec"].normalized()
                        step_w = max(0.05, gh["arrow_len"])
                        p0_3d = gh["center"]
                        p1_3d = p0_3d + d_vec * step_w
                        sp0 = self._project_world_to_screen(p0_3d, vp, w, h)
                        sp1 = self._project_world_to_screen(p1_3d, vp, w, h)
                        if sp0 is not None and sp1 is not None:
                            vx, vy = sp1[0] - sp0[0], sp1[1] - sp0[1]
                            vl = math.hypot(vx, vy)
                        else:
                            vx, vy, vl = 0.0, 0.0, 0.0

                        cam_space = view * QVector4D(p0_3d.x(), p0_3d.y(), p0_3d.z(), 1.0)
                        depth = max(0.35, -cam_space.z())
                        tan_half = math.tan(math.radians(cam["fov"] * 0.5))
                        px_per_unit = h / max(1e-4, 2.0 * depth * tan_half)
                        cam_right = QVector3D(view.row(0).x(), view.row(0).y(), view.row(0).z()).normalized()
                        cam_up = QVector3D(view.row(1).x(), view.row(1).y(), view.row(1).z()).normalized()
                        cam_fwd = QVector3D(-view.row(2).x(), -view.row(2).y(), -view.row(2).z()).normalized()
                        dot_fwd = QVector3D.dotProduct(d_vec, cam_fwd)

                        if abs(dot_fwd) > 0.88:
                            sign_y = -1.0 if dot_fwd >= 0.0 else 1.0
                            dir_2d = (0.0, sign_y)
                            units_per_px = 1.0 / max(20.0, px_per_unit * 0.65)
                        elif vl >= 4.0:
                            dir_2d = (vx / vl, vy / vl)
                            max_upp = 2.5 / max(10.0, px_per_unit)
                            units_per_px = min(step_w / vl, max_upp)
                        else:
                            sx = QVector3D.dotProduct(d_vec, cam_right)
                            sy = -QVector3D.dotProduct(d_vec, cam_up)
                            sl = math.hypot(sx, sy)
                            dir_2d = (sx / sl, sy / sl) if sl > 1e-4 else (0.0, -1.0)
                            units_per_px = 1.0 / max(20.0, px_per_unit)

                        self.active_gizmo = {
                            "id": gh["id"],
                            "handle": gh,
                            "dir_2d": dir_2d,
                            "units_per_px": units_per_px,
                        }
                    self.update()
                    return

            for sx, sy, obj_idx, j_id in self.screen_joints:
                if math.hypot(mx - sx, my - sy) < 12.0:
                    self.dragging_joint = True
                    self.joint_selected.emit(j_id)
                    return

    def mouseReleaseEvent(self, event):
        self.dragging_joint = False
        if self.active_gizmo is not None:
            self.active_gizmo = None
            _GLOBAL_SCENE.hud_changed.emit(self._default_hud_text())
            self.update()

    def mouseMoveEvent(self, event):
        if self.paused:
            return
        if self.last_pos is None:
            self.last_pos = event.pos()
            return

        st = _GLOBAL_SCENE
        cam = st.cam()
        dx = event.x() - self.last_pos.x()
        dy = event.y() - self.last_pos.y()

        if event.buttons() == Qt.NoButton and self.modal_mode is None:
            mx, my = self._unmap_fisheye_cursor(event.x(), event.y())
            over_other_joint = False
            for sx, sy, obj_idx, j_id in self.screen_joints:
                if not self._is_currently_selected_joint(obj_idx, j_id) and math.hypot(mx - sx, my - sy) < 12.0:
                    over_other_joint = True
                    break

            if over_other_joint:
                if self.hovered_gizmo is not None:
                    self.hovered_gizmo = None
                    st.hud_changed.emit(tr("hud_select_joint"))
                    self.update()
            elif st.show_gizmo and self.gizmo_handles:
                gh, _ = self._hit_test_gizmo(mx, my)
                new_hov = gh["id"] if gh is not None else None
                if new_hov != self.hovered_gizmo:
                    self.hovered_gizmo = new_hov
                    if gh is not None:
                        act = tr("act_rotate") if gh["kind"] == "rotate" else tr("act_move")
                        c_name = {"X": tr("col_x"), "Y": tr("col_y"), "Z": tr("col_z")}.get(gh["axis_lbl"], "")
                        st.hud_changed.emit(tr("hud_gizmo_hover", act, gh["axis_lbl"], c_name))
                    else:
                        st.hud_changed.emit(self._default_hud_text())
                    self.update()
            self.last_pos = event.pos()
            return

        if self.active_gizmo is not None:
            self._apply_gizmo_drag(dx, dy)
            self.last_pos = event.pos()
            return

        if self.modal_mode is not None:
            self._apply_modal_delta(dx, dy)
            self.last_pos = event.pos()
            return

        if self.dragging_joint and 0 <= st.active_idx < len(st.objects):
            obj = st.objects[st.active_idx]
            if not obj.locked:
                yaw_rad = math.radians(cam["rot_y"] + obj.rot[1])
                cos_y = math.cos(yaw_rad)
                sin_y = math.sin(yaw_rad)

                if obj.obj_type == "mannequin" and obj.mannequin is not None:
                    rot = obj.mannequin.joint_rot[st.selected_joint_id]
                    if event.buttons() & Qt.RightButton:
                        rot[1] = max(-360.0, min(360.0, rot[1] + dx * 0.9))
                    else:
                        delta_x = (dy * cos_y + dx * sin_y) * 0.85
                        delta_z = (dx * cos_y - dy * sin_y) * 0.85
                        rot[0] = max(-360.0, min(360.0, rot[0] + delta_x))
                        rot[2] = max(-360.0, min(360.0, rot[2] + delta_z))
                    self.joint_dragged.emit()
                    st.scene_changed.emit()
                    self.last_pos = event.pos()
                    return

                elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
                    j_idx = obj.glb_model.selected_joint
                    if j_idx in obj.glb_model.joint_rot:
                        rot = obj.glb_model.joint_rot[j_idx]
                        if event.buttons() & Qt.RightButton:
                            rot[1] = max(-360.0, min(360.0, rot[1] + dx * 0.9))
                        else:
                            delta_x = (dy * cos_y + dx * sin_y) * 0.85
                            delta_z = (dx * cos_y - dy * sin_y) * 0.85
                            rot[0] = max(-360.0, min(360.0, rot[0] + delta_x))
                            rot[2] = max(-360.0, min(360.0, rot[2] + delta_z))
                        obj.glb_model.mark_pose_dirty()
                        self.joint_dragged.emit()
                        st.scene_changed.emit()
                        self.last_pos = event.pos()
                        return

        is_pan = (event.buttons() & Qt.MiddleButton) or (
            (event.buttons() & Qt.LeftButton) and (event.modifiers() & Qt.ShiftModifier)
        )
        pov_d = _build_pov_data(st, cam) if st.active_cam_idx == 2 else None
        if pov_d is not None:
            if (event.buttons() & Qt.LeftButton) and not is_pan:
                cam["pov_yaw"] = max(-180.0, min(180.0, float(cam.get("pov_yaw", 0.0)) + dx * 0.35))
                cam["pov_pitch"] = max(-85.0, min(85.0, float(cam.get("pov_pitch", 0.0)) + dy * 0.35))
                st.hud_changed.emit(tr("hud_pov_active", pov_d["obj"].name, pov_d["joint_lbl"]))
                st.scene_changed.emit()
        elif is_pan:
            cam["pan_x"] += dx * 0.012
            cam["pan_y"] -= dy * 0.012
            st.scene_changed.emit()
        elif event.buttons() & Qt.LeftButton:
            cam["rot_y"] += dx * 0.6
            cam["rot_x"] += dy * 0.6
            st.scene_changed.emit()
        self.last_pos = event.pos()

    def wheelEvent(self, event):
        if self.paused:
            return
        st = _GLOBAL_SCENE
        cam = st.cam()
        delta = event.angleDelta().y() / 120.0
        if st.active_cam_idx == 2 and _build_pov_data(st, cam) is not None:
            cam["fov"] = max(15.0, min(115.0, float(cam.get("fov", 55.0)) - delta * 2.5))
        else:
            cam["zoom"] = max(-40.0, min(-0.6, cam["zoom"] + delta * 0.45))
        st.scene_changed.emit()


STUDIO_THEME = {
    "bg": "#17181c",
    "panel": "#212227",
    "surface": "#2b2d33",
    "surface_hover": "#363942",
    "surface_dark": "#15161a",
    "border": "#343740",
    "accent": "#c97318",
    "accent_hover": "#df8424",
    "accent_pressed": "#a85d10",
    "text": "#e8ecf2",
    "text_muted": "#969eab",
    "danger_hover": "#6b2b2b",
}

_STUDIO_WORKSPACES = []


def build_studio_stylesheet(theme=None, compact=True):
    t = dict(STUDIO_THEME)
    if theme:
        t.update(theme)
    fs = "11px" if compact else "12px"
    pad_btn = "4px 8px" if compact else "5px 11px"
    pad_tab = "4px 7px" if compact else "5px 11px"
    return f"""
        Studio3DWorkspace, QDialog#Studio3DDialog {{
            background-color: {t["bg"]};
            color: {t["text"]};
            font-size: {fs};
        }}
        QWidget {{
            color: {t["text"]};
            font-size: {fs};
        }}
        QFrame#StudioCard {{
            background-color: {t["panel"]};
            border: 1px solid {t["border"]};
            border-radius: 10px;
        }}
        QFrame#StudioPillTrack {{
            background-color: {t["surface_dark"]};
            border: 1px solid {t["border"]};
            border-radius: 9px;
        }}
        QFrame#ViewportFrame {{
            background-color: {t["surface_dark"]};
            border: 1px solid {t["border"]};
            border-radius: 10px;
        }}
        QLabel {{
            background: transparent;
            color: {t["text"]};
            font-size: {fs};
        }}
        QLabel#SectionTitle {{
            color: {t["text"]};
            font-weight: 600;
        }}
        QLabel#MutedLabel {{
            color: {t["text_muted"]};
            font-size: 10px;
        }}
        QLabel#HudBar {{
            background: transparent;
            color: {t["text_muted"]};
            padding: 2px 6px;
            font-size: 10px;
        }}
        QLabel#PauseBanner {{
            background-color: {t["panel"]};
            color: {t["text_muted"]};
            border-radius: 10px;
            padding: 14px;
        }}
        QPushButton, QToolButton {{
            background-color: {t["surface"]};
            color: {t["text"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            padding: {pad_btn};
            min-width: 0px;
        }}
        QPushButton:hover, QToolButton:hover {{
            background-color: {t["surface_hover"]};
            border-color: #464b57;
        }}
        QPushButton:pressed, QToolButton:pressed {{
            background-color: {t["surface_dark"]};
        }}
        QPushButton:checked, QToolButton:checked {{
            background-color: {t["accent"]};
            border-color: {t["accent_hover"]};
            color: #ffffff;
            font-weight: 600;
        }}
        QPushButton:disabled, QToolButton:disabled {{
            color: #5c6270;
            background-color: {t["surface_dark"]};
            border-color: #282a31;
        }}
        QToolButton#AddMenuBtn {{
            background-color: {t["surface"]};
            border: 1px solid #444854;
            border-radius: 8px;
            font-weight: 600;
            padding: 4px 10px;
        }}
        QToolButton#AddMenuBtn::menu-indicator {{
            image: none;
            width: 0px;
        }}
        QPushButton#SegBtn {{
            background: transparent;
            border: none;
            border-radius: 7px;
            color: {t["text_muted"]};
            padding: 3px 8px;
            font-weight: 600;
        }}
        QPushButton#SegBtn:hover {{
            background-color: {t["surface"]};
            color: {t["text"]};
        }}
        QPushButton#SegBtn:checked {{
            background-color: {t["accent"]};
            color: #ffffff;
        }}
        QPushButton#IconPillBtn, QPushButton#DangerIconBtn {{
            background-color: {t["surface"]};
            border: 1px solid {t["border"]};
            border-radius: 7px;
            padding: 2px 6px;
        }}
        QPushButton#IconPillBtn:checked {{
            background-color: {t["accent"]};
            border-color: {t["accent_hover"]};
            color: #ffffff;
        }}
        QPushButton#DangerIconBtn:hover {{
            background-color: {t["danger_hover"]};
            border-color: #964141;
        }}
        QPushButton#PrimaryCTA {{
            background-color: {t["accent"]};
            border: 1px solid {t["accent_hover"]};
            color: #ffffff;
            font-weight: 700;
            border-radius: 9px;
            padding: 6px 12px;
        }}
        QPushButton#PrimaryCTA:hover {{
            background-color: {t["accent_hover"]};
        }}
        QPushButton#PrimaryCTA:pressed {{
            background-color: {t["accent_pressed"]};
        }}
        QTabWidget::pane {{
            background-color: {t["panel"]};
            border: 1px solid {t["border"]};
            border-radius: 10px;
            margin-top: 4px;
        }}
        QTabBar::tab {{
            background-color: {t["surface_dark"]};
            color: {t["text_muted"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            padding: {pad_tab};
            margin-right: 3px;
            font-size: {fs};
            font-weight: 600;
        }}
        QTabBar::tab:hover {{
            color: {t["text"]};
            background-color: {t["surface"]};
        }}
        QTabBar::tab:selected {{
            background-color: {t["accent"]};
            border-color: {t["accent_hover"]};
            color: #ffffff;
            font-weight: 600;
        }}
        QListWidget {{
            background-color: {t["surface_dark"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            padding: 3px;
            outline: none;
        }}
        QListWidget::item {{
            border-radius: 6px;
            padding: 3px 6px;
            margin: 1px 0px;
            color: {t["text"]};
        }}
        QListWidget::item:hover {{
            background-color: {t["surface"]};
        }}
        QListWidget::item:selected {{
            background-color: {t["accent"]};
            color: #ffffff;
            font-weight: 600;
        }}
        QComboBox, QDoubleSpinBox {{
            background-color: {t["surface_dark"]};
            color: {t["text"]};
            border: 1px solid {t["border"]};
            border-radius: 7px;
            padding: 2px 6px;
            font-size: {fs};
        }}
        QComboBox:hover, QDoubleSpinBox:hover {{
            border-color: #4a4f5c;
        }}
        QComboBox::drop-down {{
            border: none;
            width: 18px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {t["panel"]};
            color: {t["text"]};
            border: 1px solid {t["border"]};
            selection-background-color: {t["accent"]};
            selection-color: #ffffff;
            outline: none;
        }}
        QSlider::groove:horizontal {{
            height: 4px;
            background: {t["surface_dark"]};
            border-radius: 2px;
        }}
        QSlider::sub-page:horizontal {{
            background: {t["accent"]};
            border-radius: 2px;
        }}
        QSlider::handle:horizontal {{
            background: {t["text"]};
            border: 2px solid {t["accent"]};
            width: 12px;
            height: 12px;
            margin: -5px 0;
            border-radius: 7px;
        }}
        QSlider::handle:horizontal:hover {{
            background: #ffffff;
            border-color: {t["accent_hover"]};
        }}
        QCheckBox {{
            spacing: 6px;
            color: {t["text"]};
            font-size: {fs};
        }}
        QCheckBox::indicator {{
            width: 14px;
            height: 14px;
            border-radius: 4px;
            border: 1px solid #484d59;
            background-color: {t["surface_dark"]};
        }}
        QCheckBox::indicator:checked {{
            background-color: {t["accent"]};
            border-color: {t["accent_hover"]};
        }}
        QMenu {{
            background-color: {t["panel"]};
            color: {t["text"]};
            border: 1px solid #434754;
            border-radius: 10px;
            padding: 5px;
        }}
        QMenu::item {{
            padding: 5px 14px;
            border-radius: 6px;
        }}
        QMenu::item:selected {{
            background-color: {t["accent"]};
            color: #ffffff;
        }}
        QMenu::item:disabled {{
            color: #5d6370;
        }}
        QMenu::separator {{
            height: 1px;
            background: {t["border"]};
            margin: 4px 8px;
        }}
        QScrollArea {{
            background: transparent;
            border: none;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 6px;
            margin: 2px 0;
        }}
        QScrollBar::handle:vertical {{
            background: #3a3e48;
            border-radius: 3px;
            min-height: 20px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {t["accent"]};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QSplitter::handle {{
            background-color: {t["border"]};
            height: 3px;
            border-radius: 1px;
            margin: 2px 24px;
        }}
    """


def apply_studio_theme(theme_overrides=None):
    if theme_overrides:
        STUDIO_THEME.update(theme_overrides)
    alive = []
    for ws in _STUDIO_WORKSPACES:
        try:
            ws.apply_theme()
            alive.append(ws)
        except RuntimeError:
            pass
    _STUDIO_WORKSPACES[:] = alive
    if _studio_dialog is not None:
        try:
            _studio_dialog.setStyleSheet(
                f'QDialog#Studio3DDialog {{ background-color: {STUDIO_THEME["bg"]}; }}'
            )
        except RuntimeError:
            pass


def create_studio_workspace(parent=None, compact=True, theme=None):
    if theme:
        STUDIO_THEME.update(theme)
    return Studio3DWorkspace(parent=parent, compact=compact)


class Studio3DWorkspace(QWidget):
    def apply_theme(self, theme_overrides=None):
        if theme_overrides:
            STUDIO_THEME.update(theme_overrides)
        self.setStyleSheet(build_studio_stylesheet(STUDIO_THEME, compact=self.compact))

    def __init__(self, parent=None, compact=True):
        super().__init__(parent)
        self._updating_ui = False
        self._combo_mode_key = None
        self.compact = compact
        _STUDIO_WORKSPACES.append(self)

        st = _GLOBAL_SCENE
        st.refresh_canvas_info(emit=False)

        if compact:
            self.setMinimumWidth(220)
        self.apply_theme()

        main_layout = QHBoxLayout(self) if not compact else QVBoxLayout(self)
        main_layout.setContentsMargins(6 if compact else 8, 6 if compact else 8, 6 if compact else 8, 6 if compact else 8)
        main_layout.setSpacing(6 if compact else 8)

        left_box = QWidget()
        left_lay = QVBoxLayout(left_box)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(5 if compact else 6)

        # === Barra superior única: [+ Añadir ▾] + [C1 | C2 | POV] + [⛶] ===
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(6)

        self.btn_add_menu = QToolButton()
        self.btn_add_menu.setObjectName("AddMenuBtn")
        self.btn_add_menu.setText(tr("btn_add_menu") + " ▾")
        self.btn_add_menu.setPopupMode(QToolButton.InstantPopup)

        self._add_menu = QMenu(self.btn_add_menu)
        self._add_menu.aboutToShow.connect(self._rebuild_add_menu)
        self._rebuild_add_menu()
        self.btn_add_menu.setMenu(self._add_menu)
        header_row.addWidget(self.btn_add_menu)

        header_row.addStretch(1)

        cam_pill = QFrame()
        cam_pill.setObjectName("StudioPillTrack")
        cam_pill_lay = QHBoxLayout(cam_pill)
        cam_pill_lay.setContentsMargins(2, 2, 2, 2)
        cam_pill_lay.setSpacing(2)

        self.btn_cam1 = QPushButton(tr("cam1_short") if compact else tr("cam1_long"))
        self.btn_cam1.setObjectName("SegBtn")
        self.btn_cam1.setCheckable(True)
        self.btn_cam1.clicked.connect(lambda: self.switch_camera(0))
        cam_pill_lay.addWidget(self.btn_cam1)

        self.btn_cam2 = QPushButton(tr("cam2_short") if compact else tr("cam2_long"))
        self.btn_cam2.setObjectName("SegBtn")
        self.btn_cam2.setCheckable(True)
        self.btn_cam2.clicked.connect(lambda: self.switch_camera(1))
        cam_pill_lay.addWidget(self.btn_cam2)

        self.btn_cam3 = QPushButton(tr("cam3_short") if compact else tr("cam3_long"))
        self.btn_cam3.setObjectName("SegBtn")
        self.btn_cam3.setCheckable(True)
        self.btn_cam3.clicked.connect(lambda: self.switch_camera(2))
        cam_pill_lay.addWidget(self.btn_cam3)
        header_row.addWidget(cam_pill)

        if compact:
            btn_pop = QPushButton("⛶")
            btn_pop.setObjectName("IconPillBtn")
            btn_pop.setFixedWidth(28)
            btn_pop.setToolTip(tr("tip_expand"))
            btn_pop.clicked.connect(open_3d_studio_window)
            header_row.addWidget(btn_pop)

        left_lay.addLayout(header_row)

        # === Barra HUD + Gizmo ===
        hud_pill = QFrame()
        hud_pill.setObjectName("StudioPillTrack")
        hud_row = QHBoxLayout(hud_pill)
        hud_row.setContentsMargins(4, 2, 6, 2)
        hud_row.setSpacing(6)

        self.lbl_hud = QLabel(tr("hud_bar_init"))
        self.lbl_hud.setObjectName("HudBar")
        hud_row.addWidget(self.lbl_hud, 1)

        self.chk_gizmo = QCheckBox("Gizmo")
        self.chk_gizmo.setToolTip(tr("tip_gizmo"))
        self.chk_gizmo.setChecked(st.show_gizmo)
        self.chk_gizmo.toggled.connect(self.on_gizmo_toggled)
        hud_row.addWidget(self.chk_gizmo)
        left_lay.addWidget(hud_pill)

        self.viewport = Viewport3D(self, is_docker=compact)
        self.viewport.joint_selected.connect(self.on_viewport_joint_selected)
        self.viewport.joint_dragged.connect(self.sync_joint_sliders_from_model)
        self.viewport.transform_updated.connect(self.sync_object_controls_from_model)

        self.pause_banner = QLabel(tr("pause_msg"))
        self.pause_banner.setObjectName("PauseBanner")
        self.pause_banner.setAlignment(Qt.AlignCenter)
        self.pause_banner.setWordWrap(True)

        self.view_stack_host = AspectViewportHost(self.viewport, self.pause_banner, self)
        self.view_stack_host.setMinimumHeight(145 if compact else 480)
        self.view_stack_host.setMinimumWidth(160 if compact else 590)

        # === Barra inferior de encuadre y escena ===
        frame_row = QHBoxLayout()
        frame_row.setContentsMargins(0, 0, 0, 0)
        frame_row.setSpacing(4 if compact else 6)
        self.chk_match_canvas = QCheckBox(tr("chk_frame"))
        self.chk_match_canvas.setChecked(st.match_canvas)
        self.chk_match_canvas.toggled.connect(self.on_match_canvas_toggled)
        frame_row.addWidget(self.chk_match_canvas)

        self.btn_sync_canvas = QPushButton(f"↻ {st.canvas_w}×{st.canvas_h}")
        self.btn_sync_canvas.clicked.connect(lambda: _GLOBAL_SCENE.refresh_canvas_info(emit=True))
        frame_row.addWidget(self.btn_sync_canvas)

        frame_row.addStretch(1)

        btn_save_sc = QPushButton(tr("btn_save_icon") if not compact else "💾")
        if compact:
            btn_save_sc.setObjectName("IconPillBtn")
        btn_save_sc.setToolTip(tr("tip_save_sc"))
        btn_save_sc.clicked.connect(self.save_scene_dialog)
        frame_row.addWidget(btn_save_sc)

        btn_load_sc = QPushButton(tr("btn_load_icon") if not compact else "📂")
        if compact:
            btn_load_sc.setObjectName("IconPillBtn")
        btn_load_sc.setToolTip(tr("tip_load_sc"))
        btn_load_sc.clicked.connect(self.load_scene_dialog)
        frame_row.addWidget(btn_load_sc)

        right_box = QWidget()
        if not compact:
            right_box.setMaximumWidth(385)
        right_lay = QVBoxLayout(right_box)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(6)

        if compact:
            right_lay.addLayout(frame_row)
        else:
            vp_frame = QFrame()
            vp_frame.setObjectName("ViewportFrame")
            vp_lay = QVBoxLayout(vp_frame)
            vp_lay.setContentsMargins(3, 3, 3, 3)
            vp_lay.addWidget(self.view_stack_host, 1)
            left_lay.addWidget(vp_frame, 1)
            left_lay.addLayout(frame_row)

        # === Tarjeta de Objetos ===
        obj_card = QFrame()
        obj_card.setObjectName("StudioCard")
        obj_card_lay = QVBoxLayout(obj_card)
        obj_card_lay.setContentsMargins(7, 6, 7, 7)
        obj_card_lay.setSpacing(5)

        layer_hdr = QHBoxLayout()
        layer_hdr.setSpacing(4)
        lbl_objs = QLabel(tr("lbl_objects"))
        lbl_objs.setObjectName("SectionTitle")
        layer_hdr.addWidget(lbl_objs, 1)

        self.btn_lock = QPushButton("🔒")
        self.btn_lock.setObjectName("IconPillBtn")
        self.btn_lock.setFixedSize(26, 24)
        self.btn_lock.setToolTip(tr("tip_lock"))
        self.btn_lock.setCheckable(True)
        self.btn_lock.clicked.connect(self.toggle_lock_selected)
        layer_hdr.addWidget(self.btn_lock)

        self.btn_dup = QPushButton("⧉")
        self.btn_dup.setObjectName("IconPillBtn")
        self.btn_dup.setFixedSize(26, 24)
        self.btn_dup.setToolTip(tr("tip_dup"))
        self.btn_dup.clicked.connect(self.duplicate_selected_obj)
        layer_hdr.addWidget(self.btn_dup)

        self.btn_vis = QPushButton("👁")
        self.btn_vis.setObjectName("IconPillBtn")
        self.btn_vis.setFixedSize(26, 24)
        self.btn_vis.setToolTip(tr("tip_vis"))
        self.btn_vis.clicked.connect(self.toggle_vis_selected)
        layer_hdr.addWidget(self.btn_vis)

        self.btn_del = QPushButton("🗑")
        self.btn_del.setObjectName("DangerIconBtn")
        self.btn_del.setFixedSize(26, 24)
        self.btn_del.setToolTip(tr("tip_del"))
        self.btn_del.clicked.connect(self.delete_selected_obj)
        layer_hdr.addWidget(self.btn_del)
        obj_card_lay.addLayout(layer_hdr)

        self.layer_list = QListWidget()
        self.layer_list.setMaximumHeight(58 if compact else 118)
        self.layer_list.currentRowChanged.connect(self.on_layer_row_changed)
        self.layer_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.layer_list.customContextMenuRequested.connect(self._on_layer_context_menu)
        obj_card_lay.addWidget(self.layer_list)
        right_lay.addWidget(obj_card)

        self.tabs = QTabWidget()

        # TAB 1: OBJECT / TRANSFORM
        tab_tr = QWidget()
        tr_lay = QVBoxLayout(tab_tr)
        tr_lay.setContentsMargins(6, 6, 6, 6)
        tr_lay.setSpacing(3 if compact else 4)

        lbl_pos_sec = QLabel(tr("lbl_pos"))
        lbl_pos_sec.setObjectName("SectionTitle")
        tr_lay.addWidget(lbl_pos_sec)
        self.ctrl_px = self._make_coord_control(tr_lay, "Pos X:", -5.0, 5.0, 0.0, 0.05, 2, "", lambda v: self.on_pos_val(0, v))
        self.ctrl_py = self._make_coord_control(tr_lay, "Pos Y:", -5.0, 5.0, 0.0, 0.05, 2, "", lambda v: self.on_pos_val(1, v), reset_callback=self.reset_pos_y_to_floor)
        self.ctrl_pz = self._make_coord_control(tr_lay, "Pos Z:", -5.0, 5.0, 0.0, 0.05, 2, "", lambda v: self.on_pos_val(2, v))

        lbl_rot_sec = QLabel(tr("lbl_rot"))
        lbl_rot_sec.setObjectName("SectionTitle")
        lbl_rot_sec.setStyleSheet("margin-top: 4px;")
        tr_lay.addWidget(lbl_rot_sec)
        self.ctrl_rx = self._make_coord_control(tr_lay, "Rot X:", -180.0, 180.0, 0.0, 1.0, 1, "°", lambda v: self.on_rot_val(0, v))
        self.ctrl_ry = self._make_coord_control(tr_lay, "Rot Y:", -180.0, 180.0, 0.0, 1.0, 1, "°", lambda v: self.on_rot_val(1, v))
        self.ctrl_rz = self._make_coord_control(tr_lay, "Rot Z:", -180.0, 180.0, 0.0, 1.0, 1, "°", lambda v: self.on_rot_val(2, v))

        sc_hdr = QHBoxLayout()
        sc_hdr.setContentsMargins(0, 6, 0, 0)
        lbl_scl_sec = QLabel(tr("scl_x").split()[0] + " (X, Y, Z):" if " " in tr("scl_x") else "Escala:")
        lbl_scl_sec.setObjectName("SectionTitle")
        sc_hdr.addWidget(lbl_scl_sec, 1)
        btn_rst_tr = QPushButton(tr("btn_reset_all"))
        btn_rst_tr.clicked.connect(self.reset_object_transform)
        sc_hdr.addWidget(btn_rst_tr)
        tr_lay.addLayout(sc_hdr)

        self.chk_prop = QCheckBox(tr("chk_prop_short") if compact else tr("chk_prop_long"))
        self.chk_prop.setChecked(False)
        tr_lay.addWidget(self.chk_prop)

        self.ctrl_sx = self._make_coord_control(tr_lay, tr("scl_x"), 0.10, 4.0, 1.0, 0.05, 2, "x", lambda v: self.on_scale_val(0, v))
        self.ctrl_sy = self._make_coord_control(tr_lay, tr("scl_y"), 0.10, 4.0, 1.0, 0.05, 2, "x", lambda v: self.on_scale_val(1, v))
        self.ctrl_sz = self._make_coord_control(tr_lay, tr("scl_z"), 0.10, 4.0, 1.0, 0.05, 2, "x", lambda v: self.on_scale_val(2, v))
        tr_lay.addStretch(1)

        self.tabs.addTab(self._wrap_tab(tab_tr), tr("tab_obj_short") if compact else tr("tab_obj_long"))

        # TAB 2: BODY
        tab_body = QWidget()
        body_lay = QVBoxLayout(tab_body)
        body_lay.setContentsMargins(6, 6, 6, 6)
        body_lay.setSpacing(4)

        self.mannequin_body_box = QWidget()
        m_body_lay = QVBoxLayout(self.mannequin_body_box)
        m_body_lay.setContentsMargins(0, 0, 0, 0)
        m_body_lay.setSpacing(4)

        p_row = QHBoxLayout()
        p_row.setSpacing(5)
        b_pf = QPushButton(tr("btn_base_f"))
        b_pf.clicked.connect(lambda: self.apply_body_preset("female"))
        p_row.addWidget(b_pf)
        b_pm = QPushButton(tr("btn_base_m"))
        b_pm.clicked.connect(lambda: self.apply_body_preset("male"))
        p_row.addWidget(b_pm)
        m_body_lay.addLayout(p_row)

        self.sl_height = self._make_slider(m_body_lay, tr("sl_height"), 75, 125, 98, self.on_body_morph)
        self.sl_shoulders = self._make_slider(m_body_lay, tr("sl_shoulders"), 65, 145, 85, self.on_body_morph)
        self.sl_hips = self._make_slider(m_body_lay, tr("sl_hips"), 70, 145, 115, self.on_body_morph)
        self.sl_chest = self._make_slider(m_body_lay, tr("sl_chest"), 0, 120, 62, self.on_body_morph)
        self.sl_bulk = self._make_slider(m_body_lay, tr("sl_bulk"), 60, 135, 84, self.on_body_morph)
        self.sl_thighs = self._make_slider(m_body_lay, tr("sl_thighs"), 60, 165, 100, self.on_body_morph)
        self.sl_shins = self._make_slider(m_body_lay, tr("sl_shins"), 60, 165, 100, self.on_body_morph)
        body_lay.addWidget(self.mannequin_body_box)

        self.glb_morph_box = QWidget()
        self.glb_morph_lay = QVBoxLayout(self.glb_morph_box)
        self.glb_morph_lay.setContentsMargins(0, 0, 0, 0)
        self.glb_morph_lay.setSpacing(4)
        self.glb_morph_sliders = {}
        self._glb_morph_sig = None
        self.glb_morph_box.setVisible(False)
        body_lay.addWidget(self.glb_morph_box)

        self.lbl_no_morphs = QLabel(tr("lbl_no_morphs"))
        self.lbl_no_morphs.setObjectName("MutedLabel")
        self.lbl_no_morphs.setWordWrap(True)
        self.lbl_no_morphs.setVisible(False)
        body_lay.addWidget(self.lbl_no_morphs)

        body_lay.addStretch(1)
        self.tabs.addTab(self._wrap_tab(tab_body), tr("tab_body"))

        # TAB 3: POSE
        tab_pose = QWidget()
        pose_lay = QVBoxLayout(tab_pose)
        pose_lay.setContentsMargins(6, 6, 6, 6)
        pose_lay.setSpacing(4)

        pose_top = QHBoxLayout()
        pose_top.setSpacing(4)
        self.combo_joints = QComboBox()
        self._populate_joint_combo(force=True)
        self.combo_joints.currentIndexChanged.connect(self.on_combo_joint_changed)
        pose_top.addWidget(self.combo_joints, 1)

        btn_rst_bone = QPushButton("Reset" if compact else tr("btn_reset_bone_long"))
        btn_rst_bone.clicked.connect(self.reset_selected_bone)
        pose_top.addWidget(btn_rst_bone)

        btn_rst = QPushButton(tr("btn_all"))
        btn_rst.clicked.connect(self.reset_pose)
        pose_top.addWidget(btn_rst)
        pose_lay.addLayout(pose_top)

        bone_vis_row = QHBoxLayout()
        self.chk_detail_bones = QCheckBox(tr("chk_extra_bones_short") if compact else tr("chk_extra_bones_long"))
        self.chk_detail_bones.setChecked(st.show_detail_bones)
        self.chk_detail_bones.toggled.connect(self.on_detail_bones_toggled)
        bone_vis_row.addWidget(self.chk_detail_bones)
        pose_lay.addLayout(bone_vis_row)

        self.sl_bone_size = self._make_slider(pose_lay, tr("sl_points"), 30, 220, int(st.bone_visual_scale * 100), self.on_bone_size_changed)

        lbl_brot = QLabel(tr("lbl_bone_rot"))
        lbl_brot.setObjectName("SectionTitle")
        pose_lay.addWidget(lbl_brot)
        self.ctrl_jx = self._make_coord_control(pose_lay, "Rot X:", -360.0, 360.0, 0.0, 1.0, 1, "°", lambda v: self.on_bone_rot_val(0, v))
        self.ctrl_jy = self._make_coord_control(pose_lay, "Rot Y:", -360.0, 360.0, 0.0, 1.0, 1, "°", lambda v: self.on_bone_rot_val(1, v))
        self.ctrl_jz = self._make_coord_control(pose_lay, "Rot Z:", -360.0, 360.0, 0.0, 1.0, 1, "°", lambda v: self.on_bone_rot_val(2, v))

        self.lbl_bone_pos = QLabel(tr("lbl_bone_pos"))
        self.lbl_bone_pos.setObjectName("SectionTitle")
        self.lbl_bone_pos.setStyleSheet("margin-top: 4px;")
        pose_lay.addWidget(self.lbl_bone_pos)
        self.ctrl_jpx = self._make_coord_control(pose_lay, "Mov X:", -1.5, 1.5, 0.0, 0.02, 2, "", lambda v: self.on_bone_pos_val(0, v))
        self.ctrl_jpy = self._make_coord_control(pose_lay, "Mov Y:", -1.5, 1.5, 0.0, 0.02, 2, "", lambda v: self.on_bone_pos_val(1, v))
        self.ctrl_jpz = self._make_coord_control(pose_lay, "Mov Z:", -1.5, 1.5, 0.0, 0.02, 2, "", lambda v: self.on_bone_pos_val(2, v))

        pose_io_row = QHBoxLayout()
        pose_io_row.setContentsMargins(0, 4, 0, 0)
        pose_io_row.setSpacing(5)
        btn_spose = QPushButton(tr("btn_save_pose"))
        btn_spose.clicked.connect(self.save_pose_dialog)
        pose_io_row.addWidget(btn_spose)

        btn_lpose = QPushButton(tr("btn_load_pose"))
        btn_lpose.clicked.connect(self.load_pose_dialog)
        pose_io_row.addWidget(btn_lpose)
        pose_lay.addLayout(pose_io_row)
        pose_lay.addStretch(1)

        self.tabs.addTab(self._wrap_tab(tab_pose), tr("tab_pose"))

        # TAB 4: LIGHT & CAMERA
        tab_cam = QWidget()
        cam_lay = QVBoxLayout(tab_cam)
        cam_lay.setContentsMargins(6, 6, 6, 6)
        cam_lay.setSpacing(4)

        tab_cam_pill = QFrame()
        tab_cam_pill.setObjectName("StudioPillTrack")
        cam_btn_row = QHBoxLayout(tab_cam_pill)
        cam_btn_row.setContentsMargins(2, 2, 2, 2)
        cam_btn_row.setSpacing(2)

        self.btn_tab_c1 = QPushButton(tr("btn_tab_c1_short") if compact else tr("btn_tab_c1_long"))
        self.btn_tab_c1.setObjectName("SegBtn")
        self.btn_tab_c1.setCheckable(True)
        self.btn_tab_c1.clicked.connect(lambda: self.switch_camera(0))
        cam_btn_row.addWidget(self.btn_tab_c1)

        self.btn_tab_c2 = QPushButton(tr("btn_tab_c2_short") if compact else tr("btn_tab_c2_long"))
        self.btn_tab_c2.setObjectName("SegBtn")
        self.btn_tab_c2.setCheckable(True)
        self.btn_tab_c2.clicked.connect(lambda: self.switch_camera(1))
        cam_btn_row.addWidget(self.btn_tab_c2)

        self.btn_tab_c3 = QPushButton(tr("btn_tab_c3_short") if compact else tr("btn_tab_c3_long"))
        self.btn_tab_c3.setObjectName("SegBtn")
        self.btn_tab_c3.setCheckable(True)
        self.btn_tab_c3.clicked.connect(lambda: self.switch_camera(2))
        cam_btn_row.addWidget(self.btn_tab_c3)
        cam_lay.addWidget(tab_cam_pill)

        self.sl_light_yaw = self._make_slider(cam_lay, tr("sl_light_yaw"), 0, 360, int(st.light_yaw), self.on_light_change)
        self.sl_light_pitch = self._make_slider(cam_lay, tr("sl_light_pitch"), -70, 89, int(st.light_pitch), self.on_light_change)
        self.sl_light_int = self._make_slider(cam_lay, tr("sl_light_int"), 10, 160, int(st.light_intensity * 100), self.on_light_change)
        self.sl_ambient = self._make_slider(cam_lay, tr("sl_ambient"), 5, 85, int(st.ambient_light * 100), self.on_light_change)
        self.sl_fov = self._make_slider(cam_lay, tr("sl_fov"), 15, 115, int(st.cam()["fov"]), self.on_fov_change)

        lbl_fx_sec = QLabel(tr("lbl_cam_fx"))
        lbl_fx_sec.setObjectName("SectionTitle")
        lbl_fx_sec.setStyleSheet("margin-top: 4px;")
        cam_lay.addWidget(lbl_fx_sec)
        fx_preset_row = QHBoxLayout()
        fx_preset_row.setSpacing(4)
        for p_key, p_lbl in (
            ("standard", tr("preset_cam_std")),
            ("bokeh", tr("preset_cam_bokeh")),
            ("fisheye8", tr("preset_cam_8mm")),
            ("action16", tr("preset_cam_16mm")),
        ):
            b_fx = QPushButton(p_lbl)
            b_fx.clicked.connect(lambda _, k=p_key: self.apply_camera_fx_preset(k))
            fx_preset_row.addWidget(b_fx)
        cam_lay.addLayout(fx_preset_row)

        c0 = st.cam()
        self.sl_fisheye = self._make_slider(cam_lay, tr("sl_fisheye"), 0, 150, int(round(c0.get("fisheye", 0.0) * 100)), self.on_cam_fx_change)
        self.sl_circle_frame = self._make_slider(cam_lay, tr("sl_circle_frame"), 0, 100, int(round(c0.get("circle_frame", 0.0) * 100)), self.on_cam_fx_change)
        self.sl_bokeh = self._make_slider(cam_lay, tr("sl_bokeh"), 0, 100, int(round(c0.get("bokeh", 0.0) * 100)), self.on_cam_fx_change)
        self.sl_focus_dist = self._make_slider(cam_lay, tr("sl_focus_dist"), 25, 600, int(round(c0.get("focus_dist", 3.2) * 100)), self.on_focus_dist_change)
        self.sl_chrom_ab = self._make_slider(cam_lay, tr("sl_chrom_ab"), 0, 100, int(round(c0.get("chromatic_aberration", 0.0) * 100)), self.on_cam_fx_change)

        self.chk_autofocus = QCheckBox(tr("chk_autofocus"))
        self.chk_autofocus.setChecked(bool(c0.get("auto_focus", True)))
        self.chk_autofocus.toggled.connect(self.on_autofocus_toggled)
        cam_lay.addWidget(self.chk_autofocus)

        pov_card = QFrame()
        pov_card.setObjectName("StudioCard")
        pov_lay = QVBoxLayout(pov_card)
        pov_lay.setContentsMargins(7, 6, 7, 7)
        pov_lay.setSpacing(4)

        lbl_pov = QLabel(tr("lbl_pov_section"))
        lbl_pov.setObjectName("SectionTitle")
        pov_lay.addWidget(lbl_pov)

        pov_j_row = QHBoxLayout()
        pov_j_row.addWidget(QLabel(tr("lbl_pov_joint")))
        self.combo_pov_joint = QComboBox()
        self.combo_pov_joint.currentIndexChanged.connect(self.on_pov_joint_changed)
        pov_j_row.addWidget(self.combo_pov_joint, 1)
        pov_lay.addLayout(pov_j_row)

        c_pov = st.cameras[2]
        self.chk_pov_hide_head = QCheckBox(tr("chk_pov_hide_head"))
        self.chk_pov_hide_head.setChecked(bool(c_pov.get("pov_hide_head", True)))
        self.chk_pov_hide_head.toggled.connect(self.on_pov_hide_head_toggled)
        pov_lay.addWidget(self.chk_pov_hide_head)

        self.sl_pov_fwd = self._make_slider(
            pov_lay, tr("sl_pov_fwd"), -30, 60,
            int(round(c_pov.get("pov_fwd", 0.12) * 100)),
            self.on_pov_offset_change,
        )
        self.sl_pov_up = self._make_slider(
            pov_lay, tr("sl_pov_up"), -30, 50,
            int(round(c_pov.get("pov_up", 0.10) * 100)),
            self.on_pov_offset_change,
        )

        pov_btn_row = QHBoxLayout()
        pov_btn_row.setSpacing(4)
        btn_pov_use = QPushButton(tr("btn_pov_use_active"))
        btn_pov_use.clicked.connect(self.on_pov_use_active)
        pov_btn_row.addWidget(btn_pov_use)
        btn_pov_rst = QPushButton(tr("btn_pov_reset_look"))
        btn_pov_rst.clicked.connect(self.on_pov_reset_look)
        pov_btn_row.addWidget(btn_pov_rst)
        pov_lay.addLayout(pov_btn_row)
        cam_lay.addWidget(pov_card)

        self.chk_textures = QCheckBox(tr("chk_textures"))
        self.chk_textures.setChecked(st.show_textures)
        self.chk_textures.toggled.connect(self.on_show_textures_toggled)
        cam_lay.addWidget(self.chk_textures)
        cam_lay.addStretch(1)

        self.tabs.addTab(self._wrap_tab(tab_cam), tr("tab_cam_short") if compact else tr("tab_cam_long"))

        right_lay.addWidget(self.tabs, 1)

        fit_row = QHBoxLayout()
        fit_row.setContentsMargins(2, 0, 2, 0)
        fit_row.setSpacing(4)
        self.chk_fit_canvas = QCheckBox(tr("chk_fit_short") if compact else tr("chk_fit_long"))
        self.chk_fit_canvas.setChecked(st.fit_on_export)
        self.chk_fit_canvas.toggled.connect(self.on_fit_export_toggled)
        fit_row.addWidget(self.chk_fit_canvas, 1)

        lbl_sig = QLabel("by:tyisuscorp")
        lbl_sig.setObjectName("MutedLabel")
        lbl_sig.setStyleSheet("font-style: italic;")
        lbl_sig.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        fit_row.addWidget(lbl_sig)
        right_lay.addLayout(fit_row)

        self.btn_render = QPushButton(tr("btn_render_short") if compact else tr("btn_render_long"))
        self.btn_render.setObjectName("PrimaryCTA")
        self.btn_render.clicked.connect(self.send_to_canvas)
        right_lay.addWidget(self.btn_render)

        if compact:
            main_layout.addWidget(left_box)
            splitter = QSplitter(Qt.Vertical)
            splitter.setChildrenCollapsible(False)
            vp_frame = QFrame()
            vp_frame.setObjectName("ViewportFrame")
            vp_lay = QVBoxLayout(vp_frame)
            vp_lay.setContentsMargins(2, 2, 2, 2)
            vp_lay.addWidget(self.view_stack_host, 1)
            splitter.addWidget(vp_frame)
            splitter.addWidget(right_box)
            splitter.setSizes([215, 275])
            main_layout.addWidget(splitter, 1)
        else:
            main_layout.addWidget(left_box, 1)
            main_layout.addWidget(right_box)

        st.scene_changed.connect(self.sync_from_global_state)
        st.hud_changed.connect(self.lbl_hud.setText)
        if compact:
            st.dialog_state_changed.connect(self.on_dialog_state_changed)
        self.sync_from_global_state()

    def _wrap_tab(self, page_widget):
        if not self.compact:
            return page_widget
        sa = QScrollArea()
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sa.setWidget(page_widget)
        return sa

    def on_gizmo_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.show_gizmo = bool(checked)
        _GLOBAL_SCENE.scene_changed.emit()

    def reset_pos_y_to_floor(self):
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        floor_y = -1.35 if obj.obj_type == "glb" else (-0.85 if obj.obj_type == "primitive" else 0.0)
        self._set_coord_control(self.ctrl_py, floor_y)
        self.on_pos_val(1, floor_y)

    def _make_coord_control(self, parent_layout, label_text, min_v, max_v, default_v, step, decimals, suffix, callback, reset_callback=None):
        row = QHBoxLayout()
        row.setSpacing(3 if self.compact else 4)
        lbl = QLabel(label_text)
        lbl.setMinimumWidth(38 if self.compact else 46)
        row.addWidget(lbl)

        scale_mult = 100.0 if decimals >= 2 else 10.0
        sl = QSlider(Qt.Horizontal)
        sl.setMinimumWidth(40)
        sl.setRange(int(round(min_v * scale_mult)), int(round(max_v * scale_mult)))
        sl.setValue(int(round(default_v * scale_mult)))

        spin = QDoubleSpinBox()
        spin.setRange(min_v, max_v)
        spin.setSingleStep(step)
        spin.setDecimals(decimals)
        if suffix:
            spin.setSuffix(suffix)
        spin.setValue(default_v)
        spin.setMaximumWidth(56 if self.compact else 64)

        btn_rst = QPushButton("↺")
        btn_rst.setObjectName("IconPillBtn")
        btn_rst.setFixedSize(22, 20)
        btn_rst.setToolTip(tr("tip_reset_val", default_v))

        def on_sl(ival):
            val = ival / scale_mult
            spin.blockSignals(True)
            spin.setValue(val)
            spin.blockSignals(False)
            callback(val)

        def on_sp(fval):
            sl.blockSignals(True)
            sl.setValue(int(round(fval * scale_mult)))
            sl.blockSignals(False)
            callback(fval)

        def on_rst():
            if reset_callback is not None:
                reset_callback()
            else:
                spin.setValue(default_v)

        sl.valueChanged.connect(on_sl)
        spin.valueChanged.connect(on_sp)
        btn_rst.clicked.connect(on_rst)

        row.addWidget(sl, 1)
        row.addWidget(spin)
        row.addWidget(btn_rst)
        parent_layout.addLayout(row)
        return (sl, spin, scale_mult)

    def _set_coord_control(self, ctrl, val):
        sl, spin, scale_mult = ctrl
        sl.blockSignals(True)
        spin.blockSignals(True)
        sl.setValue(int(round(val * scale_mult)))
        spin.setValue(float(val))
        sl.blockSignals(False)
        spin.blockSignals(False)

    def _set_coord_enabled(self, ctrl, enabled):
        sl, spin, _ = ctrl
        sl.setEnabled(enabled)
        spin.setEnabled(enabled)

    def _populate_joint_combo(self, force=False):
        obj = self.current_obj()
        inc_det = bool(_GLOBAL_SCENE.show_detail_bones)
        if obj is not None and obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            mode_key = ("glb", id(obj.glb_model), inc_det)
            if not force and self._combo_mode_key == mode_key:
                return
            self.combo_joints.clear()
            jlist = obj.glb_model.get_filtered_joint_list(include_detail=inc_det)
            for j_idx, j_name in jlist:
                self.combo_joints.addItem(j_name, j_idx)
            if jlist and obj.glb_model.selected_joint not in {j for j, _ in jlist}:
                obj.glb_model.selected_joint = jlist[0][0]
            self._combo_mode_key = mode_key
        else:
            mode_key = ("mannequin",)
            if not force and self._combo_mode_key == mode_key:
                return
            self.combo_joints.clear()
            for j_id, j_label, _ in JOINTS_ORDER:
                self.combo_joints.addItem(tr_joint(j_id, j_label), j_id)
            self._combo_mode_key = mode_key

    def on_detail_bones_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.show_detail_bones = bool(checked)
        self._updating_ui = True
        self._populate_joint_combo(force=True)
        self._updating_ui = False
        self.sync_joint_sliders_from_model()
        _GLOBAL_SCENE.scene_changed.emit()

    def on_bone_size_changed(self, val):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.bone_visual_scale = val / 100.0
        _GLOBAL_SCENE.scene_changed.emit()

    def on_show_textures_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.show_textures = bool(checked)
        _GLOBAL_SCENE.scene_changed.emit()

    def save_scene_dialog(self):
        default_path = os.path.join(_default_scenes_dir(), "escena_01.k3d" if _detect_krita_lang() == "es" else "scene_01.k3d")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_save_sc_title"),
            default_path,
            tr("dlg_sc_filter")
        )
        if not path:
            return
        if not path.lower().endswith((".k3d", ".json")):
            path += ".k3d"
        try:
            payload = _GLOBAL_SCENE.serialize_scene()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
        except Exception as e:
            QMessageBox.warning(self, tr("err_save_sc"), str(e))

    def load_scene_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("dlg_load_sc_title"),
            _default_scenes_dir(),
            tr("dlg_sc_filter")
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            missing = _GLOBAL_SCENE.deserialize_scene(payload)
            self.on_layer_row_changed(_GLOBAL_SCENE.active_idx)
            if missing:
                QMessageBox.warning(
                    self,
                    tr("warn_missing_title"),
                    tr("warn_missing_msg") + "\n".join(missing)
                )
        except Exception as e:
            QMessageBox.warning(self, tr("err_load_sc"), str(e))

    def save_pose_dialog(self):
        obj = self.current_obj()
        is_mann = obj is not None and obj.obj_type == "mannequin" and obj.mannequin is not None
        is_glb_rig = obj is not None and obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged
        if not is_mann and not is_glb_rig:
            QMessageBox.information(self, tr("dlg_save_pose_title"), tr("msg_select_rig"))
            return
        default_path = os.path.join(_default_scenes_dir(), "pose_01.pose.json")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_save_pose_file"),
            default_path,
            tr("dlg_pose_filter")
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".pose.json"
        try:
            payload = obj.mannequin.to_dict() if is_mann else obj.glb_model.pose_to_dict()
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
        except Exception as e:
            QMessageBox.warning(self, tr("err_save_pose"), str(e))

    def load_pose_dialog(self):
        obj = self.current_obj()
        is_mann = obj is not None and obj.obj_type == "mannequin" and obj.mannequin is not None
        is_glb_rig = obj is not None and obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged
        if not is_mann and not is_glb_rig:
            QMessageBox.information(self, tr("dlg_load_pose_title"), tr("msg_select_rig"))
            return
        if obj.locked:
            QMessageBox.information(self, tr("msg_locked_title"), tr("msg_locked_body"))
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("dlg_load_pose_file"),
            _default_scenes_dir(),
            tr("dlg_pose_filter")
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                pdata = json.load(f)
            if "objects" in pdata:
                QMessageBox.warning(self, tr("msg_scene_file_title"), tr("msg_scene_file_body"))
                return
            if is_mann:
                obj.mannequin.from_dict(pdata, apply_morph=True)
            else:
                obj.glb_model.pose_from_dict(pdata)
            self.on_layer_row_changed(_GLOBAL_SCENE.active_idx)
            _GLOBAL_SCENE.scene_changed.emit()
        except Exception as e:
            QMessageBox.warning(self, tr("err_load_pose"), str(e))

    def on_match_canvas_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.match_canvas = bool(checked)
        _GLOBAL_SCENE.refresh_canvas_info(emit=True)

    def on_fit_export_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.fit_on_export = bool(checked)
        _GLOBAL_SCENE.scene_changed.emit()

    def on_dialog_state_changed(self, is_open):
        if not self.compact:
            return
        self.viewport.set_paused(is_open)
        self.view_stack_host.set_paused(is_open)
        if not is_open:
            _GLOBAL_SCENE.refresh_canvas_info(emit=False)
            self.sync_from_global_state()

    def _make_slider(self, parent_layout, label_text, min_v, max_v, val, callback):
        row = QHBoxLayout()
        row.setSpacing(4)
        lbl = QLabel(label_text)
        lbl.setMinimumWidth(64 if self.compact else 86)
        row.addWidget(lbl)
        sl = QSlider(Qt.Horizontal)
        sl.setMinimumWidth(50)
        sl.setRange(min_v, max_v)
        sl.setValue(val)
        sl.valueChanged.connect(callback)
        row.addWidget(sl)
        parent_layout.addLayout(row)
        return sl

    def switch_camera(self, cam_idx):
        st = _GLOBAL_SCENE
        st.active_cam_idx = cam_idx if cam_idx in (0, 1, 2) else 0
        if st.active_cam_idx == 2:
            pov_d = _build_pov_data(st, st.cameras[2])
            if pov_d is not None:
                st.hud_changed.emit(tr("hud_pov_active", pov_d["obj"].name, pov_d["joint_lbl"]))
            else:
                st.hud_changed.emit(tr("warn_pov_no_char"))
        st.scene_changed.emit()

    def sync_from_global_state(self):
        if self.compact and _GLOBAL_SCENE.dialog_open:
            return
        st = _GLOBAL_SCENE
        cam = st.cam()
        self._updating_ui = True

        self.chk_match_canvas.setChecked(st.match_canvas)
        self.chk_fit_canvas.setChecked(st.fit_on_export)
        self.chk_textures.setChecked(st.show_textures)
        self.chk_detail_bones.setChecked(st.show_detail_bones)
        self.chk_gizmo.setChecked(st.show_gizmo)
        self.sl_bone_size.setValue(int(round(st.bone_visual_scale * 100)))
        self.btn_sync_canvas.setText(f"↻ {st.canvas_w}×{st.canvas_h}")
        self.view_stack_host.set_aspect(st.canvas_aspect(), st.match_canvas)

        self.btn_cam1.setChecked(st.active_cam_idx == 0)
        self.btn_cam2.setChecked(st.active_cam_idx == 1)
        self.btn_cam3.setChecked(st.active_cam_idx == 2)
        self.btn_tab_c1.setChecked(st.active_cam_idx == 0)
        self.btn_tab_c2.setChecked(st.active_cam_idx == 1)
        self.btn_tab_c3.setChecked(st.active_cam_idx == 2)

        if self.layer_list.count() != len(st.objects):
            self.layer_list.clear()
            for obj in st.objects:
                self.layer_list.addItem(obj.name)
        for i, obj in enumerate(st.objects):
            item = self.layer_list.item(i)
            if item:
                lock_tag = "🔒 " if obj.locked else ""
                vis_tag = "" if obj.visible else tr("tag_hidden")
                rig_tag = "🦴 " if (obj.obj_type == "glb" and obj.glb_model and obj.glb_model.is_rigged) else ""
                item.setText(f"{lock_tag}{vis_tag}{rig_tag}{obj.name}")
        if 0 <= st.active_idx < self.layer_list.count():
            self.layer_list.setCurrentRow(st.active_idx)

        self.sl_light_yaw.setValue(int(st.light_yaw))
        self.sl_light_pitch.setValue(int(st.light_pitch))
        self.sl_light_int.setValue(int(st.light_intensity * 100))
        self.sl_ambient.setValue(int(st.ambient_light * 100))
        self.sl_fov.setValue(int(cam["fov"]))
        if hasattr(self, "sl_fisheye"):
            self.sl_fisheye.setValue(int(round(cam.get("fisheye", 0.0) * 100)))
            self.sl_circle_frame.setValue(int(round(cam.get("circle_frame", 0.0) * 100)))
            self.sl_bokeh.setValue(int(round(cam.get("bokeh", 0.0) * 100)))
            self.sl_focus_dist.setValue(int(round(cam.get("focus_dist", 3.2) * 100)))
            self.sl_chrom_ab.setValue(int(round(cam.get("chromatic_aberration", 0.0) * 100)))
            self.chk_autofocus.setChecked(bool(cam.get("auto_focus", True)))
        if hasattr(self, "_sync_pov_controls"):
            self._sync_pov_controls()
        self._sync_active_object_controls()
        self._populate_joint_combo()

        obj = self.current_obj()
        target_j = None
        if obj is not None and obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            target_j = obj.glb_model.selected_joint
        else:
            target_j = st.selected_joint_id
        for i in range(self.combo_joints.count()):
            if self.combo_joints.itemData(i) == target_j:
                self.combo_joints.setCurrentIndex(i)
                break

        self._updating_ui = False
        self.sync_joint_sliders_from_model()

    def current_obj(self):
        st = _GLOBAL_SCENE
        if 0 <= st.active_idx < len(st.objects):
            return st.objects[st.active_idx]
        return None

    def add_mannequin(self, preset):
        st = _GLOBAL_SCENE
        idx = len(st.objects) + 1
        label = tr("doll_f_label", idx) if preset == "female" else tr("doll_m_label", idx)
        m = WoodenMannequin(name=label, preset=preset)
        if len(st.objects) > 0:
            m.pos[0] = 0.65
        st.objects.append(SceneObject(label, "mannequin", mannequin=m))
        st.active_idx = len(st.objects) - 1
        self.tabs.setCurrentIndex(2)
        st.scene_changed.emit()

    def _rebuild_add_menu(self):
        m = self._add_menu
        m.clear()
        act_sec_c = m.addAction(tr("menu_sec_chars"))
        act_sec_c.setEnabled(False)
        m.addAction("🧍 " + tr("btn_doll_f_menu"), lambda _=False: self.add_mannequin("female"))
        m.addAction("🧍 " + tr("btn_doll_m_menu"), lambda _=False: self.add_mannequin("male"))

        asset_glbs = _list_asset_glbs()
        if asset_glbs:
            for fname, fpath in asset_glbs:
                stem = os.path.splitext(fname)[0]
                disp = tr("btn_base_glb_menu") if fname.lower() == "base_character.glb" else stem
                m.addAction(
                    f"🦴 {disp}",
                    lambda _=False, p=fpath, nm=stem: self.add_glb_asset(p, nm),
                )
        else:
            act_empty = m.addAction("🦴 " + tr("btn_base_glb_menu"))
            act_empty.setEnabled(False)

        m.addAction("📂 " + tr("btn_import_menu"), lambda _=False: self.load_obj_dialog())
        m.addSeparator()
        act_sec_p = m.addAction(tr("menu_sec_prims"))
        act_sec_p.setEnabled(False)
        for p_icon, shape, base_lbl in (
            ("⬜", "box", tr("cube")),
            ("⚪", "sphere", tr("sphere")),
            ("🔺", "cone", tr("cone")),
            ("🛢", "cylinder", tr("cylinder")),
        ):
            m.addAction(
                f"{p_icon} {base_lbl}",
                lambda _=False, s=shape, bl=base_lbl: self.add_primitive(s, bl),
            )

    def add_glb_asset(self, glb_path, display_name=None):
        st = _GLOBAL_SCENE
        if not glb_path or not os.path.isfile(glb_path):
            QMessageBox.warning(self, tr("warn_glb_title"), tr("warn_default_glb_missing"))
            return
        model = load_glb_model(glb_path)
        if model is None:
            return
        if model.batches:
            idx = len(st.objects) + 1
            if display_name and os.path.basename(glb_path).lower() != "base_character.glb":
                label = f"{display_name} #{idx}"
            else:
                label = tr("doll_glb_label", idx)
            obj = SceneObject(label, "glb", glb_model=model, source_path=glb_path)
            obj.pos = [0.65 if len(st.objects) > 0 else 0.0, -1.35, 0.0]
            st.objects.append(obj)
            st.active_idx = len(st.objects) - 1
            if getattr(model, "has_morphs", False):
                self.tabs.setCurrentIndex(1)
            elif model.is_rigged:
                self.tabs.setCurrentIndex(2)
            else:
                self.tabs.setCurrentIndex(0)
            st.scene_changed.emit()
        elif getattr(model, "error_msg", None):
            QMessageBox.warning(self, tr("warn_glb_title"), model.error_msg)

    def add_default_glb(self):
        self.add_glb_asset(_resolve_default_glb_path())

    def add_primitive(self, shape, label_base):
        st = _GLOBAL_SCENE
        idx = len(st.objects) + 1
        label = f"{label_base} #{idx}"
        st.objects.append(SceneObject(label, "primitive", prim_shape=shape))
        st.active_idx = len(st.objects) - 1
        self.tabs.setCurrentIndex(0)
        st.scene_changed.emit()

    def load_obj_dialog(self):
        st = _GLOBAL_SCENE
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            tr("dlg_import_title"),
            "",
            tr("dlg_import_filter")
        )
        if not paths:
            return
        last_is_rigged = False
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext == ".glb":
                model = load_glb_model(p)
                if model is not None:
                    if model.batches:
                        obj = SceneObject(model.name, "glb", glb_model=model, source_path=p)
                        obj.pos = [0.0, -1.35, 0.0]
                        st.objects.append(obj)
                        last_is_rigged = model.is_rigged
                    elif getattr(model, "error_msg", None):
                        QMessageBox.warning(self, tr("warn_glb_title"), model.error_msg)
            else:
                mesh_data = load_obj_mesh(p, auto_normalize=True)
                if mesh_data:
                    name = os.path.basename(p)
                    st.objects.append(SceneObject(name, "obj", interleaved_data=mesh_data, source_path=p))
                    last_is_rigged = False
        if len(st.objects) > 0:
            st.active_idx = len(st.objects) - 1
            self.tabs.setCurrentIndex(2 if last_is_rigged else 0)
            st.scene_changed.emit()

    def toggle_lock_selected(self):
        obj = self.current_obj()
        if obj is None:
            return
        obj.locked = self.btn_lock.isChecked()
        _GLOBAL_SCENE.scene_changed.emit()

    def toggle_vis_selected(self):
        obj = self.current_obj()
        if obj is None:
            return
        obj.visible = not obj.visible
        _GLOBAL_SCENE.scene_changed.emit()

    def duplicate_selected_obj(self):
        st = _GLOBAL_SCENE
        obj = self.current_obj()
        if obj is None:
            return
        cloned = obj.clone(offset=(0.0, 0.0, 0.0))
        st.objects.append(cloned)
        st.active_idx = len(st.objects) - 1
        st.scene_changed.emit()

    def copy_selected_obj(self):
        obj = self.current_obj()
        if obj is None:
            return
        _GLOBAL_SCENE._clipboard_obj = obj.clone(offset=(0.0, 0.0, 0.0))

    def paste_copied_obj(self):
        st = _GLOBAL_SCENE
        clip = getattr(st, "_clipboard_obj", None)
        if clip is None:
            return
        pasted = clip.clone(offset=(0.0, 0.0, 0.0))
        st.objects.append(pasted)
        st.active_idx = len(st.objects) - 1
        st.scene_changed.emit()

    def _on_layer_context_menu(self, pos):
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        act_dup = menu.addAction(tr("btn_dup_long") + " (Ctrl+D)")
        act_cpy = menu.addAction(tr("act_copy"))
        act_pst = menu.addAction(tr("act_paste"))
        act_pst.setEnabled(getattr(_GLOBAL_SCENE, "_clipboard_obj", None) is not None)
        menu.addSeparator()
        act_del = menu.addAction("🗑 " + tr("btn_del_long"))
        chosen = menu.exec_(self.layer_list.mapToGlobal(pos))
        if chosen == act_dup:
            self.duplicate_selected_obj()
        elif chosen == act_cpy:
            self.copy_selected_obj()
        elif chosen == act_pst:
            self.paste_copied_obj()
        elif chosen == act_del:
            self.delete_selected_obj()

    def delete_selected_obj(self):
        st = _GLOBAL_SCENE
        if 0 <= st.active_idx < len(st.objects):
            st.objects.pop(st.active_idx)
            st.active_idx = max(0, len(st.objects) - 1)
            st.scene_changed.emit()

    def sync_object_controls_from_model(self):
        self._updating_ui = True
        self._sync_active_object_controls()
        self._updating_ui = False

    def _sync_active_object_controls(self):
        obj = self.current_obj()
        if obj is None:
            return
        self.btn_lock.setChecked(obj.locked)
        self._set_coord_control(self.ctrl_px, obj.pos[0])
        self._set_coord_control(self.ctrl_py, obj.pos[1])
        self._set_coord_control(self.ctrl_pz, obj.pos[2])

        self._set_coord_control(self.ctrl_rx, obj.rot[0])
        self._set_coord_control(self.ctrl_ry, obj.rot[1])
        self._set_coord_control(self.ctrl_rz, obj.rot[2])

        self._set_coord_control(self.ctrl_sx, obj.scale_xyz[0])
        self._set_coord_control(self.ctrl_sy, obj.scale_xyz[1])
        self._set_coord_control(self.ctrl_sz, obj.scale_xyz[2])

        if obj.obj_type == "mannequin" and obj.mannequin is not None:
            self.mannequin_body_box.setVisible(True)
            self.glb_morph_box.setVisible(False)
            self.lbl_no_morphs.setVisible(False)
            m = obj.mannequin
            self.sl_height.setValue(int(round(m.height * 100)))
            self.sl_shoulders.setValue(int(round(m.shoulders * 100)))
            self.sl_hips.setValue(int(round(m.hips * 100)))
            self.sl_chest.setValue(int(round(m.chest * 100)))
            self.sl_bulk.setValue(int(round(m.bulk * 100)))
            self.sl_thighs.setValue(int(round(m.thigh_bulk * 100)))
            self.sl_shins.setValue(int(round(m.shin_bulk * 100)))
        elif obj.obj_type == "glb" and obj.glb_model is not None and getattr(obj.glb_model, "has_morphs", False):
            self.mannequin_body_box.setVisible(False)
            self.lbl_no_morphs.setVisible(False)
            self.glb_morph_box.setVisible(True)
            self._sync_glb_morph_controls(obj.glb_model)
        else:
            self.mannequin_body_box.setVisible(False)
            self.glb_morph_box.setVisible(False)
            self.lbl_no_morphs.setVisible(True)

    def on_layer_row_changed(self, row):
        if self._updating_ui or row < 0:
            return
        st = _GLOBAL_SCENE
        st.active_idx = row
        self._updating_ui = True
        self._sync_active_object_controls()
        self._populate_joint_combo(force=True)
        self._updating_ui = False
        self.sync_joint_sliders_from_model()
        st.scene_changed.emit()

    def on_pos_val(self, axis, val):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        obj.pos[axis] = float(val)
        obj.sync_mannequin_transform()
        _GLOBAL_SCENE.scene_changed.emit()

    def on_rot_val(self, axis, val):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        obj.rot[axis] = float(val)
        obj.sync_mannequin_transform()
        _GLOBAL_SCENE.scene_changed.emit()

    def on_scale_val(self, axis, val):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        factor = float(val)
        if self.chk_prop.isChecked():
            obj.scale_xyz = [factor, factor, factor]
            self._updating_ui = True
            self._set_coord_control(self.ctrl_sx, factor)
            self._set_coord_control(self.ctrl_sy, factor)
            self._set_coord_control(self.ctrl_sz, factor)
            self._updating_ui = False
        else:
            obj.scale_xyz[axis] = factor
        obj.sync_mannequin_transform()
        _GLOBAL_SCENE.scene_changed.emit()

    def reset_object_transform(self):
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        obj.pos = [0.0, -1.35, 0.0] if obj.obj_type == "glb" else ([0.0, -0.85, 0.0] if obj.obj_type == "primitive" else [0.0, 0.0, 0.0])
        obj.rot = [0.0, 0.0, 0.0]
        obj.scale_xyz = [1.0, 1.0, 1.0]
        obj.sync_mannequin_transform()
        self.sync_object_controls_from_model()
        _GLOBAL_SCENE.scene_changed.emit()

    def apply_body_preset(self, preset):
        obj = self.current_obj()
        if obj is None or obj.obj_type != "mannequin" or obj.mannequin is None or obj.locked:
            return
        obj.mannequin.apply_preset(preset)
        self.on_layer_row_changed(_GLOBAL_SCENE.active_idx)

    def _sync_pov_controls(self):
        if not hasattr(self, "combo_pov_joint"):
            return
        st = _GLOBAL_SCENE
        cam_pov = st.cameras[2]
        self.chk_pov_hide_head.setChecked(bool(cam_pov.get("pov_hide_head", True)))
        self.sl_pov_fwd.setValue(int(round(float(cam_pov.get("pov_fwd", 0.12)) * 100)))
        self.sl_pov_up.setValue(int(round(float(cam_pov.get("pov_up", 0.10)) * 100)))

        _, target_obj = _resolve_pov_target(st, cam_pov, require_cam3=False)
        self.combo_pov_joint.blockSignals(True)
        self.combo_pov_joint.clear()
        sel_idx = -1
        want_j = str(cam_pov.get("pov_joint", "") or "")
        if target_obj is not None:
            if target_obj.obj_type == "mannequin" and target_obj.mannequin is not None:
                jmats, _ = target_obj.mannequin.evaluate_skeleton()
                for j_id in jmats.keys():
                    self.combo_pov_joint.addItem(j_id, j_id)
                if want_j:
                    sel_idx = self.combo_pov_joint.findData(want_j)
                if sel_idx < 0:
                    sel_idx = self.combo_pov_joint.findData("head")
            elif target_obj.obj_type == "glb" and target_obj.glb_model is not None and target_obj.glb_model.is_rigged:
                for _, j_name in target_obj.glb_model.joint_list:
                    self.combo_pov_joint.addItem(j_name, j_name)
                if want_j:
                    sel_idx = self.combo_pov_joint.findData(want_j)
                if sel_idx < 0:
                    auto_j = _detect_pov_head_joint(target_obj)
                    if auto_j:
                        sel_idx = self.combo_pov_joint.findData(auto_j)
        if sel_idx >= 0:
            self.combo_pov_joint.setCurrentIndex(sel_idx)
        self.combo_pov_joint.blockSignals(False)

        has_char = target_obj is not None and self.combo_pov_joint.count() > 0
        self.combo_pov_joint.setEnabled(has_char)
        self.chk_pov_hide_head.setEnabled(has_char)
        self.sl_pov_fwd.setEnabled(has_char)
        self.sl_pov_up.setEnabled(has_char)

    def _bind_pov_to_obj(self, cam_pov, obj):
        cam_pov["pov_obj_name"] = obj.name
        cam_pov["pov_joint"] = str(_detect_pov_head_joint(obj) or "")
        cam_pov["pov_yaw"] = 0.0
        cam_pov["pov_pitch"] = 0.0

    def on_pov_use_active(self):
        st = _GLOBAL_SCENE
        obj = self.current_obj()
        if not _is_pov_capable(obj):
            QMessageBox.information(self, tr("lbl_pov_section"), tr("warn_pov_no_char"))
            return
        self._bind_pov_to_obj(st.cameras[2], obj)
        self.switch_camera(2)

    def on_pov_joint_changed(self, idx):
        if self._updating_ui or idx < 0:
            return
        j_val = self.combo_pov_joint.itemData(idx)
        if j_val is None:
            return
        _GLOBAL_SCENE.cameras[2]["pov_joint"] = str(j_val)
        _GLOBAL_SCENE.scene_changed.emit()

    def on_pov_hide_head_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.cameras[2]["pov_hide_head"] = bool(checked)
        _GLOBAL_SCENE.scene_changed.emit()

    def on_pov_offset_change(self, _=None):
        if self._updating_ui:
            return
        cam_pov = _GLOBAL_SCENE.cameras[2]
        cam_pov["pov_fwd"] = self.sl_pov_fwd.value() / 100.0
        cam_pov["pov_up"] = self.sl_pov_up.value() / 100.0
        _GLOBAL_SCENE.scene_changed.emit()

    def on_pov_reset_look(self):
        st = _GLOBAL_SCENE
        st.cameras[2]["pov_yaw"] = 0.0
        st.cameras[2]["pov_pitch"] = 0.0
        if st.active_cam_idx != 2:
            self.switch_camera(2)
        else:
            st.scene_changed.emit()

    def on_body_morph(self):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.obj_type != "mannequin" or obj.mannequin is None or obj.locked:
            return
        m = obj.mannequin
        m.height = self.sl_height.value() / 100.0
        m.shoulders = self.sl_shoulders.value() / 100.0
        m.hips = self.sl_hips.value() / 100.0
        m.chest = self.sl_chest.value() / 100.0
        m.bulk = self.sl_bulk.value() / 100.0
        m.thigh_bulk = self.sl_thighs.value() / 100.0
        m.shin_bulk = self.sl_shins.value() / 100.0
        m.mark_morph_dirty()
        _GLOBAL_SCENE.scene_changed.emit()

    def _format_morph_label(self, raw_name):
        key = raw_name.strip().lower()
        cmap = _MORPH_LABELS_EN if tr("tab_body") == "Body" else _MORPH_LABELS_ES
        if key in cmap:
            return cmap[key]
        clean = raw_name.replace("_", " ").replace(".", " ").strip()
        return clean.capitalize() if clean else raw_name

    def _sync_glb_morph_controls(self, model):
        sig = tuple(model.morph_list)
        if sig != self._glb_morph_sig:
            _clear_qt_layout(self.glb_morph_lay)
            self.glb_morph_sliders = {}
            hdr = QLabel(tr("lbl_glb_morphs"))
            hdr.setStyleSheet("font-weight: bold;")
            self.glb_morph_lay.addWidget(hdr)
            for nm in model.morph_list:
                cur_w = float(model.morph_weights.get(nm, 0.0))
                init_pct = int(round(max(0.0, min(1.0, cur_w)) * 100))
                lbl_txt = self._format_morph_label(nm)
                sl = self._make_slider(
                    self.glb_morph_lay,
                    lbl_txt,
                    0,
                    100,
                    init_pct,
                    lambda _v=0, mname=nm: self.on_glb_morph_changed(mname),
                )
                self.glb_morph_sliders[nm] = sl
            btn_rst = QPushButton(tr("btn_reset_morphs"))
            btn_rst.clicked.connect(self.reset_glb_morphs)
            self.glb_morph_lay.addWidget(btn_rst)
            self._glb_morph_sig = sig
        else:
            for nm, sl in self.glb_morph_sliders.items():
                cur_w = float(model.morph_weights.get(nm, 0.0))
                sl.setValue(int(round(max(0.0, min(1.0, cur_w)) * 100)))

    def on_glb_morph_changed(self, name):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.obj_type != "glb" or obj.glb_model is None or obj.locked:
            return
        sl = self.glb_morph_sliders.get(name)
        if sl is None:
            return
        obj.glb_model.set_morph_weight(name, sl.value() / 100.0)
        _GLOBAL_SCENE.scene_changed.emit()

    def reset_glb_morphs(self):
        obj = self.current_obj()
        if obj is None or obj.obj_type != "glb" or obj.glb_model is None or obj.locked:
            return
        obj.glb_model.reset_morphs()
        self._updating_ui = True
        for nm, sl in self.glb_morph_sliders.items():
            dv = float(obj.glb_model.morph_defaults.get(nm, 0.0))
            sl.setValue(int(round(max(0.0, min(1.0, dv)) * 100)))
        self._updating_ui = False
        _GLOBAL_SCENE.scene_changed.emit()

    def on_viewport_joint_selected(self, j_id):
        self._updating_ui = True
        self._populate_joint_combo()
        for i in range(self.combo_joints.count()):
            if self.combo_joints.itemData(i) == j_id:
                self.combo_joints.setCurrentIndex(i)
                break
        self._updating_ui = False
        self.sync_joint_sliders_from_model()

    def on_combo_joint_changed(self, idx):
        if self._updating_ui:
            return
        j_id = self.combo_joints.currentData()
        if j_id is None:
            return
        obj = self.current_obj()
        if obj is not None and obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            obj.glb_model.selected_joint = j_id
        else:
            _GLOBAL_SCENE.selected_joint_id = j_id
        self.sync_joint_sliders_from_model()
        _GLOBAL_SCENE.scene_changed.emit()

    def sync_joint_sliders_from_model(self):
        obj = self.current_obj()
        if obj is None:
            return
        is_glb_rig = (obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged)
        self._set_coord_enabled(self.ctrl_jpx, is_glb_rig)
        self._set_coord_enabled(self.ctrl_jpy, is_glb_rig)
        self._set_coord_enabled(self.ctrl_jpz, is_glb_rig)

        if obj.obj_type == "mannequin" and obj.mannequin is not None:
            j_id = _GLOBAL_SCENE.selected_joint_id
            rx, ry, rz = obj.mannequin.joint_rot.get(j_id, [0.0, 0.0, 0.0])
            px, py, pz = 0.0, 0.0, 0.0
        elif is_glb_rig:
            j_id = obj.glb_model.selected_joint
            rx, ry, rz = obj.glb_model.joint_rot.get(j_id, [0.0, 0.0, 0.0])
            px, py, pz = obj.glb_model.joint_pos_offset.get(j_id, [0.0, 0.0, 0.0])
        else:
            return

        self._updating_ui = True
        self._set_coord_control(self.ctrl_jx, rx)
        self._set_coord_control(self.ctrl_jy, ry)
        self._set_coord_control(self.ctrl_jz, rz)
        self._set_coord_control(self.ctrl_jpx, px)
        self._set_coord_control(self.ctrl_jpy, py)
        self._set_coord_control(self.ctrl_jpz, pz)
        self._updating_ui = False

    def on_bone_rot_val(self, axis, val):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        if obj.obj_type == "mannequin" and obj.mannequin is not None:
            j_id = _GLOBAL_SCENE.selected_joint_id
            obj.mannequin.joint_rot[j_id][axis] = float(val)
            _GLOBAL_SCENE.scene_changed.emit()
        elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            j_id = obj.glb_model.selected_joint
            if j_id in obj.glb_model.joint_rot:
                obj.glb_model.joint_rot[j_id][axis] = float(val)
                obj.glb_model.mark_pose_dirty()
                _GLOBAL_SCENE.scene_changed.emit()

    def on_bone_pos_val(self, axis, val):
        if self._updating_ui:
            return
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        if obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            j_id = obj.glb_model.selected_joint
            if j_id in obj.glb_model.joint_pos_offset:
                obj.glb_model.joint_pos_offset[j_id][axis] = float(val)
                obj.glb_model.mark_pose_dirty()
                _GLOBAL_SCENE.scene_changed.emit()

    def reset_selected_bone(self):
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        if obj.obj_type == "mannequin" and obj.mannequin is not None:
            j_id = _GLOBAL_SCENE.selected_joint_id
            obj.mannequin.joint_rot[j_id] = [0.0, 0.0, 0.0]
            self.sync_joint_sliders_from_model()
            _GLOBAL_SCENE.scene_changed.emit()
        elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            obj.glb_model.reset_bone(obj.glb_model.selected_joint)
            self.sync_joint_sliders_from_model()
            _GLOBAL_SCENE.scene_changed.emit()

    def reset_pose(self):
        obj = self.current_obj()
        if obj is None or obj.locked:
            return
        if obj.obj_type == "mannequin" and obj.mannequin is not None:
            obj.mannequin.reset_pose()
            self.sync_joint_sliders_from_model()
            _GLOBAL_SCENE.scene_changed.emit()
        elif obj.obj_type == "glb" and obj.glb_model is not None and obj.glb_model.is_rigged:
            obj.glb_model.reset_pose()
            self.sync_joint_sliders_from_model()
            _GLOBAL_SCENE.scene_changed.emit()

    def on_light_change(self, _):
        if self._updating_ui:
            return
        st = _GLOBAL_SCENE
        st.light_yaw = float(self.sl_light_yaw.value())
        st.light_pitch = float(self.sl_light_pitch.value())
        st.light_intensity = self.sl_light_int.value() / 100.0
        st.ambient_light = self.sl_ambient.value() / 100.0
        st.scene_changed.emit()

    def on_fov_change(self, val):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.cam()["fov"] = float(val)
        _GLOBAL_SCENE.scene_changed.emit()

    def on_cam_fx_change(self, _):
        if self._updating_ui:
            return
        cam = _GLOBAL_SCENE.cam()
        cam["fisheye"] = self.sl_fisheye.value() / 100.0
        cam["circle_frame"] = self.sl_circle_frame.value() / 100.0
        cam["bokeh"] = self.sl_bokeh.value() / 100.0
        cam["chromatic_aberration"] = self.sl_chrom_ab.value() / 100.0
        _GLOBAL_SCENE.scene_changed.emit()

    def on_focus_dist_change(self, val):
        if self._updating_ui:
            return
        cam = _GLOBAL_SCENE.cam()
        cam["auto_focus"] = False
        cam["focus_dist"] = val / 100.0
        self._updating_ui = True
        self.chk_autofocus.setChecked(False)
        self._updating_ui = False
        _GLOBAL_SCENE.scene_changed.emit()

    def on_autofocus_toggled(self, checked):
        if self._updating_ui:
            return
        _GLOBAL_SCENE.cam()["auto_focus"] = bool(checked)
        _GLOBAL_SCENE.scene_changed.emit()

    def apply_camera_fx_preset(self, preset_key):
        cam = _GLOBAL_SCENE.cam()
        if preset_key == "standard":
            cam.update({"fov": 40.0, "fisheye": 0.0, "circle_frame": 0.0, "bokeh": 0.0, "chromatic_aberration": 0.0})
        elif preset_key == "bokeh":
            cam.update({"fov": 42.0, "fisheye": 0.04, "circle_frame": 0.0, "bokeh": 0.75, "chromatic_aberration": 0.12, "auto_focus": True})
        elif preset_key == "fisheye8":
            cam.update({"fov": 80.0, "fisheye": 1.25, "circle_frame": 0.78, "bokeh": 0.58, "chromatic_aberration": 0.40, "auto_focus": True})
        elif preset_key == "action16":
            cam.update({"fov": 88.0, "fisheye": 0.58, "circle_frame": 0.0, "bokeh": 0.30, "chromatic_aberration": 0.22, "auto_focus": True})
        _GLOBAL_SCENE.scene_changed.emit()

    def send_to_canvas(self):
        app = Krita.instance()
        doc = app.activeDocument()
        if not doc:
            return

        _GLOBAL_SCENE.refresh_canvas_info(emit=False)
        doc_w = max(1, int(doc.width()))
        doc_h = max(1, int(doc.height()))

        max_fbo_dim = 4096
        if _GLOBAL_SCENE.match_canvas:
            render_w, render_h = doc_w, doc_h
        else:
            vp_aspect = max(1, self.viewport.width()) / float(max(1, self.viewport.height()))
            if (doc_w / float(doc_h)) >= vp_aspect:
                render_h = doc_h
                render_w = max(1, int(round(doc_h * vp_aspect)))
            else:
                render_w = doc_w
                render_h = max(1, int(round(doc_w / vp_aspect)))

        if max(render_w, render_h) > max_fbo_dim:
            scale = max_fbo_dim / float(max(render_w, render_h))
            render_w = max(1, int(round(render_w * scale)))
            render_h = max(1, int(round(render_h * scale)))

        img = self.viewport.render_to_image(render_w, render_h)

        if _GLOBAL_SCENE.fit_on_export and (img.width() != doc_w or img.height() != doc_h):
            smooth = Qt.SmoothTransformation if max(doc_w, doc_h) <= 4096 else Qt.FastTransformation
            if _GLOBAL_SCENE.match_canvas:
                img = img.scaled(doc_w, doc_h, Qt.IgnoreAspectRatio, smooth)
            else:
                scaled = img.scaled(doc_w, doc_h, Qt.KeepAspectRatio, smooth)
                canvas_img = QImage(doc_w, doc_h, QImage.Format_RGBA8888)
                canvas_img.fill(Qt.transparent)
                p = QPainter(canvas_img)
                p.drawImage((doc_w - scaled.width()) // 2, (doc_h - scaled.height()) // 2, scaled)
                p.end()
                img = canvas_img

        img = img.convertToFormat(QImage.Format_RGBA8888)
        w = img.width()
        h = img.height()
        ptr = img.bits()
        ptr.setsize(img.byteCount())

        raw = bytearray(ptr.asstring())
        bgra = bytearray(len(raw))
        bgra[0::4] = raw[2::4]
        bgra[1::4] = raw[1::4]
        bgra[2::4] = raw[0::4]
        bgra[3::4] = raw[3::4]

        if not any(bgra[3::4]):
            dbg = getattr(self.viewport, "_last_export_debug", "")
            QMessageBox.warning(
                self,
                tr("win_title"),
                f"El render salió transparente ({w}x{h}).\n{dbg}",
            )
            return

        layer = doc.createNode(tr("layer_ref_3d"), "paintlayer")
        doc.rootNode().addChildNode(layer, None)
        layer.setPixelData(QByteArray(bytes(bgra)), 0, 0, w, h)
        doc.refreshProjection()


class Studio3DDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setObjectName("Studio3DDialog")
        self.setWindowTitle(tr("win_title"))
        self.resize(1100, 730)
        self.setStyleSheet(f'QDialog#Studio3DDialog {{ background-color: {STUDIO_THEME["bg"]}; }}')
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.workspace = Studio3DWorkspace(self, compact=False)
        lay.addWidget(self.workspace)

    def showEvent(self, event):
        super().showEvent(event)
        _GLOBAL_SCENE.refresh_canvas_info(emit=False)
        _GLOBAL_SCENE.dialog_open = True
        _GLOBAL_SCENE.dialog_state_changed.emit(True)
        self.workspace.sync_from_global_state()

    def closeEvent(self, event):
        _GLOBAL_SCENE.dialog_open = False
        _GLOBAL_SCENE.dialog_state_changed.emit(False)
        super().closeEvent(event)

    def hideEvent(self, event):
        if _GLOBAL_SCENE.dialog_open:
            _GLOBAL_SCENE.dialog_open = False
            _GLOBAL_SCENE.dialog_state_changed.emit(False)
        super().hideEvent(event)


_studio_dialog = None


def open_3d_studio_window():
    global _studio_dialog
    if _studio_dialog is None:
        _studio_dialog = Studio3DDialog()
    _studio_dialog.show()
    _studio_dialog.raise_()
    _studio_dialog.activateWindow()


class Krita3DDocker(DockWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3D Studio")
        self.setWidget(Studio3DWorkspace(self, compact=True))

    def canvasChanged(self, canvas):
        _GLOBAL_SCENE.refresh_canvas_info(emit=True)
