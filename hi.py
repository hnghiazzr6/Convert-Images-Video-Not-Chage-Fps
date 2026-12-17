import json
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageOps


BRAND = "made by hnghiazzr6"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}

IMAGE_TARGETS = {
    "png": ("PNG", ".png"),
    "jpg": ("JPEG", ".jpg"),
    "jpeg": ("JPEG", ".jpg"),
    "webp": ("WEBP", ".webp"),
    "bmp": ("BMP", ".bmp"),
    "tiff": ("TIFF", ".tiff"),
}

VIDEO_TARGETS = ["mp4", "mkv", "mov", "webm", "avi"]

PRESETS = {
    "Giữ nét tối đa (Ảnh PNG / Video nét cao)": {
        "mode": "all",
        "image_format": "png",
        "video_format": "mp4",
        "keep_exif_icc": True,
        "webp_lossless": True,
        "jpeg_quality": 100,
        "video_quality": "high",
        "fps_mode": "keep",
        "custom_fps": "",
        "strip_audio": False,
    },
    "Web / Mạng xã hội (Ảnh WEBP / Video MP4 gọn nét)": {
        "mode": "all",
        "image_format": "webp",
        "video_format": "mp4",
        "keep_exif_icc": True,
        "webp_lossless": True,
        "jpeg_quality": 96,
        "video_quality": "balanced",
        "fps_mode": "keep",
        "custom_fps": "",
        "strip_audio": False,
    },
    "Đổi đuôi nhanh không nén lại (Video Remux + Ảnh PNG)": {
        "mode": "all",
        "image_format": "png",
        "video_format": "mkv",
        "keep_exif_icc": True,
        "webp_lossless": True,
        "jpeg_quality": 100,
        "video_quality": "remux",
        "fps_mode": "keep",
        "custom_fps": "",
        "strip_audio": False,
    },
}

DEFAULT_CONFIG = {
    "brand": BRAND,
    "preset": "Giữ nét tối đa (Ảnh PNG / Video nét cao)",
    "input_dir": "",
    "output_dir": "",
    "mode": "all",
    "image_format": "png",
    "video_format": "mp4",
    "recursive": True,
    "overwrite": True,
    "keep_exif_icc": True,
    "webp_lossless": True,
    "jpeg_quality": 100,
    "video_quality": "high",
    "fps_mode": "keep",
    "custom_fps": "",
    "strip_audio": False,
    "watermark_enabled": False,
    "watermark_path": "",
    "watermark_layout": "horizontal_band",
    "watermark_scale_pct": 85.0,
    "watermark_opacity": 0.45,
    "watermark_align_x": "center",
    "watermark_align_y": "middle",
    "watermark_pos_x_pct": 50.0,
    "watermark_pos_y_pct": 50.0,
    "ffmpeg_path": "ffmpeg",
    "ffprobe_path": "ffprobe",
}


def get_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def get_config_path() -> Path:
    return get_app_dir() / "hnghiazzr6_config.json"


def load_config() -> dict:
    cfg = DEFAULT_CONFIG.copy()
    path = get_config_path()
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                cfg.update(data)
        except Exception:
            pass
    cfg["brand"] = BRAND
    return cfg


def save_config_file(cfg: dict) -> Path:
    cfg["brand"] = BRAND
    path = get_config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return path


def resolve_tool(custom_path: str, tool_name: str) -> str | None:
    candidates = []
    if custom_path and custom_path.strip():
        candidates.append(custom_path.strip())
    app_dir = get_app_dir()
    candidates.append(str(app_dir / f"{tool_name}.exe"))
    candidates.append(str(app_dir / tool_name))
    candidates.append(tool_name)

    for c in candidates:
        p = Path(c)
        if p.is_file():
            return str(p)
        found = shutil.which(c)
        if found:
            return found
    return None


def compute_logo_rect(
    canvas_w: int,
    canvas_h: int,
    logo_w: int,
    logo_h: int,
    cfg: dict,
) -> tuple[int, int, int, int]:
    scale_pct = max(1.0, min(200.0, float(cfg.get("watermark_scale_pct", 85.0))))
    layout = cfg.get("watermark_layout", "horizontal_band")
    align_x = cfg.get("watermark_align_x", "center")
    align_y = cfg.get("watermark_align_y", "middle")
    pos_x_pct = max(0.0, min(100.0, float(cfg.get("watermark_pos_x_pct", 50.0))))
    pos_y_pct = max(0.0, min(100.0, float(cfg.get("watermark_pos_y_pct", 50.0))))

    target_w = max(1, int(round(canvas_w * (scale_pct / 100.0))))
    ratio = target_w / max(1, logo_w)
    target_h = max(1, int(round(logo_h * ratio)))

    if layout == "horizontal_band":
        if align_x == "left":
            x = 0
        elif align_x == "right":
            x = canvas_w - target_w
        elif align_x == "custom":
            x = int(round((canvas_w - target_w) * (pos_x_pct / 100.0)))
        else:
            x = (canvas_w - target_w) // 2

        if align_y == "top":
            y = int(round(canvas_h * 0.08))
        elif align_y == "bottom":
            y = int(round(canvas_h * 0.92)) - target_h
        elif align_y == "custom":
            y = int(round((canvas_h - target_h) * (pos_y_pct / 100.0)))
        else:
            y = (canvas_h - target_h) // 2
        return x, y, target_w, target_h

    if align_x == "left":
        x = int(round(canvas_w * 0.03))
    elif align_x == "right":
        x = int(round(canvas_w * 0.97)) - target_w
    elif align_x == "custom":
        x = int(round((canvas_w - target_w) * (pos_x_pct / 100.0)))
    else:
        x = (canvas_w - target_w) // 2

    if align_y == "top":
        y = int(round(canvas_h * 0.05))
    elif align_y == "bottom":
        y = int(round(canvas_h * 0.95)) - target_h
    elif align_y == "custom":
        y = int(round((canvas_h - target_h) * (pos_y_pct / 100.0)))
    else:
        y = (canvas_h - target_h) // 2

    return x, y, target_w, target_h


def apply_watermark_to_pil(base_img: Image.Image, cfg: dict) -> Image.Image:
    if not cfg.get("watermark_enabled"):
        return base_img

    wm_path_str = str(cfg.get("watermark_path", "")).strip()
    if not wm_path_str:
        raise ValueError("Đã bật Watermark nhưng chưa chọn file logo.")

    wm_path = Path(wm_path_str)
    if not wm_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file logo: {wm_path}")

    opacity = max(0.0, min(1.0, float(cfg.get("watermark_opacity", 0.45))))

    with Image.open(wm_path) as raw_logo:
        logo = ImageOps.exif_transpose(raw_logo).convert("RGBA")
        cw, ch = base_img.size
        x, y, tw, th = compute_logo_rect(cw, ch, logo.width, logo.height, cfg)
        resized_logo = logo.resize((tw, th), Image.Resampling.LANCZOS)

        if opacity < 1.0:
            r, g, b, a = resized_logo.split()
            a = a.point(lambda px: int(round(px * opacity)))
            resized_logo = Image.merge("RGBA", (r, g, b, a))

        canvas = base_img.convert("RGBA")
        canvas.alpha_composite(resized_logo, dest=(x, y))
        return canvas


def probe_video_info(video_path: Path, ffprobe_bin: str | None) -> str:
    if not ffprobe_bin:
        return "Chưa có ffprobe"
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate,codec_name",
        "-of",
        "json",
        str(video_path),
    ]
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=creationflags,
            timeout=8,
        )
        if proc.returncode != 0:
            return "Không đọc được thông số"
        data = json.loads(proc.stdout or "{}")
        streams = data.get("streams") or []
        if not streams:
            return "Không có luồng video"
        s = streams[0]
        w = s.get("width", "?")
        h = s.get("height", "?")
        codec = s.get("codec_name", "?")
        rate = s.get("r_frame_rate", "0/1")
        fps_str = rate
        if "/" in str(rate):
            num, den = str(rate).split("/", 1)
            if float(den) != 0:
                fps_str = f"{float(num) / float(den):.2f} fps"
        return f"{w}x{h} | {fps_str} | {codec}"
    except Exception:
        return "Không đọc được thông số"


def convert_image_file(src: Path, dst_dir: Path, cfg: dict) -> Path:
    fmt_key = cfg["image_format"].lower()
    if fmt_key not in IMAGE_TARGETS:
        raise ValueError(f"Định dạng ảnh không hỗ trợ: {fmt_key}")

    pil_fmt, ext = IMAGE_TARGETS[fmt_key]
    dst_dir.mkdir(parents=True, exist_ok=True)
    out_path = dst_dir / f"{src.stem}{ext}"

    if out_path.exists() and not cfg["overwrite"]:
        return out_path

    with Image.open(src) as raw:
        img = ImageOps.exif_transpose(raw) if cfg["keep_exif_icc"] else raw.copy()
        icc = img.info.get("icc_profile") if cfg["keep_exif_icc"] else None
        exif = img.info.get("exif") if cfg["keep_exif_icc"] else None

        if cfg.get("watermark_enabled"):
            img = apply_watermark_to_pil(img, cfg)

        if pil_fmt == "JPEG":
            if img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                mask = img.split()[-1] if "A" in img.mode else None
                bg.paste(img, mask=mask)
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")

            q = max(1, min(100, int(cfg["jpeg_quality"])))
            kw = {"format": "JPEG", "quality": q, "subsampling": 0, "optimize": True}
            if icc:
                kw["icc_profile"] = icc
            if exif:
                kw["exif"] = exif
            img.save(out_path, **kw)

        elif pil_fmt == "WEBP":
            kw = {
                "format": "WEBP",
                "lossless": bool(cfg["webp_lossless"]),
                "quality": 100,
                "method": 6,
            }
            if icc:
                kw["icc_profile"] = icc
            img.save(out_path, **kw)

        elif pil_fmt == "PNG":
            kw = {"format": "PNG", "compress_level": 6}
            if icc:
                kw["icc_profile"] = icc
            img.save(out_path, **kw)

        else:
            kw = {"format": pil_fmt}
            if icc and pil_fmt == "TIFF":
                kw["icc_profile"] = icc
            img.save(out_path, **kw)

    return out_path


def build_ffmpeg_filter(cfg: dict) -> str | None:
    filters: list[str] = []
    fps_mode = cfg.get("fps_mode", "keep")
    custom_fps = str(cfg.get("custom_fps", "")).strip()

    if fps_mode == "custom" and custom_fps:
        filters.append(f"[0:v]fps={custom_fps}[vfps]")
        cur_v = "[vfps]"
    else:
        cur_v = "[0:v]"

    if cfg.get("watermark_enabled"):
        wm_path = str(cfg.get("watermark_path", "")).strip()
        if not wm_path or not Path(wm_path).is_file():
            raise ValueError("Đã bật Watermark video nhưng chưa chọn file logo hợp lệ.")

        scale_pct = max(1.0, min(200.0, float(cfg.get("watermark_scale_pct", 85.0))))
        opacity = max(0.0, min(1.0, float(cfg.get("watermark_opacity", 0.45))))
        layout = cfg.get("watermark_layout", "horizontal_band")
        align_x = cfg.get("watermark_align_x", "center")
        align_y = cfg.get("watermark_align_y", "middle")
        pos_x_pct = max(0.0, min(100.0, float(cfg.get("watermark_pos_x_pct", 50.0)))) / 100.0
        pos_y_pct = max(0.0, min(100.0, float(cfg.get("watermark_pos_y_pct", 50.0)))) / 100.0

        w_expr = f"max(1,round(iw*{scale_pct/100.0}))"
        filters.append(f"[1:v]format=rgba,scale={w_expr}:-1:flags=lanczos,colorchannelmixer=aa={opacity:.3f}[wm]")

        if align_x == "left":
            x_expr = "0" if layout == "horizontal_band" else "main_w*0.03"
        elif align_x == "right":
            x_expr = "main_w-overlay_w" if layout == "horizontal_band" else "main_w*0.97-overlay_w"
        elif align_x == "custom":
            x_expr = f"(main_w-overlay_w)*{pos_x_pct:.4f}"
        else:
            x_expr = "(main_w-overlay_w)/2"

        if align_y == "top":
            y_expr = "main_h*0.08" if layout == "horizontal_band" else "main_h*0.05"
        elif align_y == "bottom":
            y_expr = "main_h*0.92-overlay_h" if layout == "horizontal_band" else "main_h*0.95-overlay_h"
        elif align_y == "custom":
            y_expr = f"(main_h-overlay_h)*{pos_y_pct:.4f}"
        else:
            y_expr = "(main_h-overlay_h)/2"

        filters.append(f"{cur_v}[wm]overlay=x={x_expr}:y={y_expr}:shortest=1[vout]")
        cur_v = "[vout]"

    if not filters:
        return None

    if filters[-1].endswith("[vfps]"):
        filters[-1] = filters[-1].replace("[vfps]", "[vout]")

    return ";".join(filters)


def convert_video_file(src: Path, dst_dir: Path, cfg: dict, ffmpeg_bin: str) -> Path:
    v_fmt = cfg["video_format"].lower().lstrip(".")
    if v_fmt not in VIDEO_TARGETS:
        raise ValueError(f"Định dạng video không hỗ trợ: {v_fmt}")

    dst_dir.mkdir(parents=True, exist_ok=True)
    out_path = dst_dir / f"{src.stem}.{v_fmt}"

    if out_path.exists() and not cfg["overwrite"]:
        return out_path

    quality = cfg.get("video_quality", "high")
    fps_mode = cfg.get("fps_mode", "keep")
    strip_audio = bool(cfg.get("strip_audio", False))
    use_wm = bool(cfg.get("watermark_enabled", False))
    wm_path = str(cfg.get("watermark_path", "")).strip()

    filter_graph = build_ffmpeg_filter(cfg)
    cmd = [ffmpeg_bin, "-y" if cfg["overwrite"] else "-n", "-i", str(src)]
    if use_wm:
        cmd += ["-i", wm_path]

    if filter_graph:
        cmd += ["-filter_complex", filter_graph, "-map", "[vout]"]
        if not strip_audio:
            cmd += ["-map", "0:a?"]
    elif quality == "remux" and fps_mode == "keep":
        cmd += ["-c:v", "copy"]
        if not strip_audio:
            cmd += ["-c:a", "copy"]
    else:
        if not strip_audio:
            cmd += ["-map", "0:a?"]

    if not (not filter_graph and quality == "remux" and fps_mode == "keep"):
        if v_fmt in ("mp4", "mov"):
            crf = "14" if quality == "high" else "18"
            cmd += ["-c:v", "libx264", "-crf", crf, "-preset", "medium", "-pix_fmt", "yuv420p"]
            if not strip_audio:
                cmd += ["-c:a", "aac", "-b:a", "192k"]
        elif v_fmt == "webm":
            crf = "16" if quality == "high" else "22"
            cmd += ["-c:v", "libvpx-vp9", "-crf", crf, "-b:v", "0"]
            if not strip_audio:
                cmd += ["-c:a", "libopus", "-b:a", "160k"]
        elif v_fmt == "mkv":
            crf = "14" if quality == "high" else "18"
            cmd += ["-c:v", "libx264", "-crf", crf, "-preset", "medium"]
            if not strip_audio:
                cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:v", "mpeg4", "-qscale:v", "2"]
            if not strip_audio:
                cmd += ["-c:a", "mp3", "-b:a", "192k"]

    if strip_audio:
        cmd.append("-an")

    cmd.append(str(out_path))

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=creationflags,
    )
    if proc.returncode != 0:
        err_tail = (proc.stderr or "").strip().splitlines()[-3:]
        raise RuntimeError("FFmpeg lỗi: " + " | ".join(err_tail))

    return out_path


class StudioApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.title(f"hnghiazzr6 Media Studio Pro — {BRAND}")
        self.geometry("1080x740")
        self.minsize(960, 650)

        self.palette = {
            "bg": "#0F131A",
            "sidebar": "#151B24",
            "card": "#1A222E",
            "card_alt": "#131922",
            "border": "#263244",
            "accent": "#38BDF8",
            "accent_hover": "#0EA5E9",
            "danger": "#EF4444",
            "text": "#F1F5F9",
            "muted": "#94A3B8",
        }
        self.configure(bg=self.palette["bg"])

        self.msg_queue: queue.Queue = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self.stop_flag = threading.Event()
        self.nav_buttons: dict[str, tk.Button] = {}
        self.pages: dict[str, tk.Frame] = {}
        self._drag_start = None
        self._preview_box = None

        self._setup_styles()
        self._build_layout()
        self._load_into_ui()
        self._switch_page("convert")
        self.after(100, self._poll_queue)

    def _setup_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        p = self.palette
        style.configure("TFrame", background=p["bg"])
        style.configure("Card.TFrame", background=p["card"])
        style.configure("TLabel", background=p["bg"], foreground=p["text"], font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=p["card"], foreground=p["text"], font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=p["card"], foreground=p["muted"], font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=p["bg"], foreground=p["text"], font=("Segoe UI", 15, "bold"))
        style.configure("CardTitle.TLabel", background=p["card"], foreground=p["text"], font=("Segoe UI", 11, "bold"))

        style.configure(
            "Accent.TButton",
            background=p["accent"],
            foreground="#071018",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 7),
            borderwidth=0,
        )
        style.map("Accent.TButton", background=[("active", p["accent_hover"]), ("disabled", "#334155")])

        style.configure(
            "Ghost.TButton",
            background=p["card_alt"],
            foreground=p["text"],
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
            bordercolor=p["border"],
            lightcolor=p["card_alt"],
            darkcolor=p["card_alt"],
        )
        style.map("Ghost.TButton", background=[("active", "#243042"), ("disabled", "#1E293B")])

        style.configure(
            "Danger.TButton",
            background="#3A1D24",
            foreground="#FCA5A5",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 6),
        )
        style.map("Danger.TButton", background=[("active", "#52232D"), ("disabled", "#1E293B")])

        style.configure(
            "Dark.TEntry",
            fieldbackground=p["card_alt"],
            foreground=p["text"],
            insertcolor=p["text"],
            bordercolor=p["border"],
            padding=6,
        )
        style.configure(
            "Dark.TCombobox",
            fieldbackground=p["card_alt"],
            background=p["card_alt"],
            foreground=p["text"],
            arrowcolor=p["accent"],
            bordercolor=p["border"],
            padding=5,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", p["card_alt"])],
            selectbackground=[("readonly", p["card_alt"])],
        )

        style.configure("Dark.TCheckbutton", background=p["card"], foreground=p["text"], font=("Segoe UI", 9))
        style.map("Dark.TCheckbutton", background=[("active", p["card"])])

        style.configure("Dark.TRadiobutton", background=p["card"], foreground=p["text"], font=("Segoe UI", 9))
        style.map("Dark.TRadiobutton", background=[("active", p["card"])])

        style.configure(
            "Dark.Horizontal.TScale",
            background=p["card"],
            troughcolor=p["card_alt"],
            bordercolor=p["border"],
            lightcolor=p["accent"],
            darkcolor=p["accent"],
        )

        style.configure(
            "Studio.Horizontal.TProgressbar",
            troughcolor=p["card_alt"],
            background=p["accent"],
            bordercolor=p["border"],
            lightcolor=p["accent"],
            darkcolor=p["accent"],
        )

    def _make_card(self, parent: tk.Widget, title: str, subtitle: str = "") -> ttk.Frame:
        p = self.palette
        outer = tk.Frame(parent, bg=p["card"], highlightbackground=p["border"], highlightthickness=1)
        outer.pack(fill="x", pady=(0, 10))
        inner = ttk.Frame(outer, style="Card.TFrame", padding=12)
        inner.pack(fill="both", expand=True)

        top = ttk.Frame(inner, style="Card.TFrame")
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text=title, style="CardTitle.TLabel").pack(side="left")
        if subtitle:
            ttk.Label(top, text=subtitle, style="Muted.TLabel").pack(side="right")

        body = ttk.Frame(inner, style="Card.TFrame")
        body.pack(fill="both", expand=True)
        return body

    def _build_layout(self):
        p = self.palette

        sidebar = tk.Frame(self, bg=p["sidebar"], width=230, highlightbackground=p["border"], highlightthickness=1)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand_box = tk.Frame(sidebar, bg=p["sidebar"], padx=16, pady=18)
        brand_box.pack(fill="x")
        tk.Label(
            brand_box,
            text="hnghiazzr6 STUDIO",
            bg=p["sidebar"],
            fg=p["accent"],
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand_box,
            text=BRAND,
            bg=p["sidebar"],
            fg=p["muted"],
            font=("Segoe UI", 9, "italic"),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Frame(sidebar, bg=p["border"], height=1).pack(fill="x", padx=12, pady=(0, 10))

        nav_items = [
            ("convert", "Chuyển đổi hàng loạt", "Ảnh & Video giữ nét"),
            ("watermark", "Watermark & Logo ngang", "Tỉ lệ, vị trí & kéo chỉnh"),
            ("inspector", "Kiểm tra & Preset", "Thông số video & mẫu nhanh"),
            ("config", "Cấu hình hệ thống", "FFmpeg, chất lượng & lưu file"),
        ]
        for key, title, desc in nav_items:
            btn = tk.Button(
                sidebar,
                text=f"  {title}\n  {desc}",
                justify="left",
                anchor="w",
                bg=p["sidebar"],
                fg=p["text"],
                activebackground="#1E293B",
                activeforeground=p["text"],
                relief="flat",
                bd=0,
                padx=12,
                pady=10,
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
                command=lambda k=key: self._switch_page(k),
            )
            btn.pack(fill="x", padx=10, pady=4)
            btn.bind("<Enter>", lambda e, k=key: self._on_nav_hover(k, True))
            btn.bind("<Leave>", lambda e, k=key: self._on_nav_hover(k, False))
            self.nav_buttons[key] = btn

        foot = tk.Frame(sidebar, bg=p["sidebar"], padx=14, pady=14)
        foot.pack(side="bottom", fill="x")
        self.lbl_tool_status = tk.Label(
            foot,
            text="Đang kiểm tra FFmpeg...",
            bg=p["sidebar"],
            fg=p["muted"],
            font=("Segoe UI", 8),
            justify="left",
            anchor="w",
            wraplength=195,
        )
        self.lbl_tool_status.pack(fill="x")

        main_area = ttk.Frame(self, padding=(18, 14, 18, 14))
        main_area.pack(side="right", fill="both", expand=True)

        header = ttk.Frame(main_area)
        header.pack(fill="x", pady=(0, 12))
        self.lbl_page_title = ttk.Label(header, text="Chuyển đổi hàng loạt", style="Title.TLabel")
        self.lbl_page_title.pack(side="left")
        ttk.Button(header, text="Lưu cấu hình", style="Ghost.TButton", command=self._save_ui_config).pack(side="right")
        ttk.Button(header, text="Mở thư mục lưu", style="Ghost.TButton", command=self._open_output_dir).pack(
            side="right", padx=(0, 8)
        )

        content_host = ttk.Frame(main_area)
        content_host.pack(fill="both", expand=True)

        self.pages["convert"] = ttk.Frame(content_host)
        self.pages["watermark"] = ttk.Frame(content_host)
        self.pages["inspector"] = ttk.Frame(content_host)
        self.pages["config"] = ttk.Frame(content_host)

        for pg in self.pages.values():
            pg.place(relx=0, rely=0, relwidth=1, relheight=1)

        self._build_convert_page(self.pages["convert"])
        self._build_watermark_page(self.pages["watermark"])
        self._build_inspector_page(self.pages["inspector"])
        self._build_config_page(self.pages["config"])

    def _on_nav_hover(self, key: str, entering: bool):
        current = getattr(self, "_active_page", "convert")
        if key == current:
            return
        btn = self.nav_buttons[key]
        btn.configure(bg="#1D2736" if entering else self.palette["sidebar"])

    def _switch_page(self, key: str):
        self._active_page = key
        titles = {
            "convert": "Chuyển đổi hàng loạt",
            "watermark": "Watermark logo ngang màn & Tùy chỉnh vị trí",
            "inspector": "Kiểm tra tệp & Preset nhanh",
            "config": "Cấu hình hệ thống & Xuất file",
        }
        self.lbl_page_title.configure(text=titles.get(key, "hnghiazzr6 Studio"))
        self.pages[key].lift()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(bg="#1E3A52", fg=self.palette["accent"])
            else:
                btn.configure(bg=self.palette["sidebar"], fg=self.palette["text"])

        self._refresh_tool_badge()
        if key == "watermark":
            self._redraw_preview()

    def _refresh_tool_badge(self):
        cfg = self._collect_config()
        ff = resolve_tool(cfg["ffmpeg_path"], "ffmpeg")
        fp = resolve_tool(cfg["ffprobe_path"], "ffprobe")
        ff_txt = "FFmpeg: Sẵn sàng" if ff else "FFmpeg: Chưa thấy"
        fp_txt = "FFprobe: Sẵn sàng" if fp else "FFprobe: Chưa thấy"
        wm_txt = "Logo: BẬT" if cfg.get("watermark_enabled") else "Logo: Tắt"
        self.lbl_tool_status.configure(text=f"{ff_txt} • {fp_txt}\n{wm_txt} • {BRAND}")

    def _build_convert_page(self, parent: ttk.Frame):
        p = self.palette

        c_paths = self._make_card(parent, "Thư mục nguồn & đích", "Hỗ trợ quét toàn bộ thư mục con")
        c_paths.columnconfigure(1, weight=1)

        ttk.Label(c_paths, text="Thư mục nguồn:", style="Card.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        self.var_in_dir = tk.StringVar()
        ttk.Entry(c_paths, textvariable=self.var_in_dir, style="Dark.TEntry").grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(c_paths, text="Chọn nguồn", style="Ghost.TButton", command=self._pick_in_dir).grid(
            row=0, column=2, padx=(8, 0), pady=4
        )

        ttk.Label(c_paths, text="Thư mục đích:", style="Card.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        self.var_out_dir = tk.StringVar()
        ttk.Entry(c_paths, textvariable=self.var_out_dir, style="Dark.TEntry").grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Button(c_paths, text="Chọn đích", style="Ghost.TButton", command=self._pick_out_dir).grid(
            row=1, column=2, padx=(8, 0), pady=4
        )

        c_fmt = self._make_card(parent, "Chế độ & Định dạng xuất", "Không resize làm vỡ ảnh, giữ FPS gốc mặc định")

        ttk.Label(c_fmt, text="Loại tệp:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        mode_row = ttk.Frame(c_fmt, style="Card.TFrame")
        mode_row.grid(row=0, column=1, columnspan=3, sticky="w", pady=4)
        self.var_mode = tk.StringVar(value="all")
        for val, lbl in [("all", "Tất cả (Ảnh + Video)"), ("image", "Chỉ Ảnh"), ("video", "Chỉ Video")]:
            ttk.Radiobutton(mode_row, text=lbl, variable=self.var_mode, value=val, style="Dark.TRadiobutton").pack(
                side="left", padx=(0, 18)
            )

        ttk.Label(c_fmt, text="Định dạng Ảnh:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.var_img_fmt = tk.StringVar(value="png")
        ttk.Combobox(
            c_fmt,
            textvariable=self.var_img_fmt,
            values=list(IMAGE_TARGETS.keys()),
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        ).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(c_fmt, text="Định dạng Video:", style="Card.TLabel").grid(row=1, column=2, sticky="w", padx=(22, 8), pady=4)
        self.var_vid_fmt = tk.StringVar(value="mp4")
        ttk.Combobox(
            c_fmt,
            textvariable=self.var_vid_fmt,
            values=VIDEO_TARGETS,
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        ).grid(row=1, column=3, sticky="w", pady=4)

        opt_row = ttk.Frame(c_fmt, style="Card.TFrame")
        opt_row.grid(row=2, column=0, columnspan=4, sticky="w", pady=(6, 2))
        self.var_recursive = tk.BooleanVar(value=True)
        self.var_overwrite = tk.BooleanVar(value=True)
        self.var_strip_audio = tk.BooleanVar(value=False)
        self.var_wm_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt_row, text="Quét thư mục con", variable=self.var_recursive, style="Dark.TCheckbutton").pack(
            side="left", padx=(0, 14)
        )
        ttk.Checkbutton(opt_row, text="Ghi đè tệp trùng tên", variable=self.var_overwrite, style="Dark.TCheckbutton").pack(
            side="left", padx=(0, 14)
        )
        ttk.Checkbutton(opt_row, text="Tắt tiếng video", variable=self.var_strip_audio, style="Dark.TCheckbutton").pack(
            side="left", padx=(0, 14)
        )
        ttk.Checkbutton(
            opt_row,
            text="Gắn Watermark Logo",
            variable=self.var_wm_enabled,
            style="Dark.TCheckbutton",
            command=self._refresh_tool_badge,
        ).pack(side="left")

        act_bar = ttk.Frame(parent)
        act_bar.pack(fill="x", pady=(0, 8))
        self.btn_start = ttk.Button(act_bar, text="Bắt đầu chuyển đổi", style="Accent.TButton", command=self._start_batch)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(act_bar, text="Dừng", style="Danger.TButton", command=self._stop_batch, state="disabled")
        self.btn_stop.pack(side="left", padx=10)
        self.lbl_progress = ttk.Label(act_bar, text="Sẵn sàng", style="TLabel")
        self.lbl_progress.pack(side="right")

        self.progress = ttk.Progressbar(parent, style="Studio.Horizontal.TProgressbar", mode="determinate")
        self.progress.pack(fill="x", pady=(0, 8))

        log_outer = tk.Frame(parent, bg=p["card"], highlightbackground=p["border"], highlightthickness=1)
        log_outer.pack(fill="both", expand=True)
        log_head = ttk.Frame(log_outer, style="Card.TFrame", padding=(12, 8))
        log_head.pack(fill="x")
        ttk.Label(log_head, text="Nhật ký xử lý", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(log_head, text="Xóa log", style="Ghost.TButton", command=self._clear_log).pack(side="right")

        log_body = ttk.Frame(log_outer, style="Card.TFrame", padding=(12, 0, 12, 12))
        log_body.pack(fill="both", expand=True)
        self.txt_log = tk.Text(
            log_body,
            bg=p["card_alt"],
            fg="#E2E8F0",
            insertbackground=p["text"],
            relief="flat",
            bd=0,
            font=("Consolas", 9),
            state="disabled",
            wrap="word",
        )
        sb = ttk.Scrollbar(log_body, command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=sb.set)
        self.txt_log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _build_watermark_page(self, parent: ttk.Frame):
        p = self.palette

        top_split = ttk.Frame(parent)
        top_split.pack(fill="both", expand=True)
        top_split.columnconfigure(0, weight=1)
        top_split.columnconfigure(1, weight=1)

        left_col = ttk.Frame(top_split)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        right_col = ttk.Frame(top_split)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        c_logo = self._make_card(left_col, "Logo & Chế độ ngang màn", "Chọn file logo PNG/WEBP/JPG có nền trong suốt càng tốt")
        c_logo.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            c_logo,
            text="Kích hoạt gắn Watermark Logo khi xuất file",
            variable=self.var_wm_enabled,
            style="Dark.TCheckbutton",
            command=self._on_wm_ui_change,
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        ttk.Label(c_logo, text="File Logo:", style="Card.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.var_wm_path = tk.StringVar()
        ttk.Entry(c_logo, textvariable=self.var_wm_path, style="Dark.TEntry").grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Button(c_logo, text="Chọn Logo", style="Ghost.TButton", command=self._pick_logo).grid(row=1, column=2, padx=(6, 0), pady=4)

        ttk.Label(c_logo, text="Kiểu đặt:", style="Card.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.var_wm_layout = tk.StringVar(value="horizontal_band")
        layout_cb = ttk.Combobox(
            c_logo,
            textvariable=self.var_wm_layout,
            values=["horizontal_band", "free_pos"],
            state="readonly",
            style="Dark.TCombobox",
            width=18,
        )
        layout_cb.grid(row=2, column=1, sticky="w", pady=4)
        layout_cb.bind("<<ComboboxSelected>>", lambda e: self._on_wm_ui_change())
        ttk.Label(c_logo, text="horizontal_band = ngang màn", style="Muted.TLabel").grid(row=2, column=2, sticky="w", padx=(6, 0))

        c_size = self._make_card(left_col, "Chỉnh tỉ lệ & Độ mờ", "Tỉ lệ tính theo % chiều rộng khung hình gốc")
        c_size.columnconfigure(1, weight=1)

        ttk.Label(c_size, text="Tỉ lệ rộng (%):", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        self.var_wm_scale = tk.DoubleVar(value=85.0)
        scale_sl = ttk.Scale(
            c_size,
            from_=10.0,
            to=150.0,
            variable=self.var_wm_scale,
            style="Dark.Horizontal.TScale",
            command=lambda v: self._on_wm_ui_change(),
        )
        scale_sl.grid(row=0, column=1, sticky="ew", padx=(4, 8), pady=4)
        self.lbl_wm_scale = ttk.Label(c_size, text="85%", style="Card.TLabel", width=6)
        self.lbl_wm_scale.grid(row=0, column=2, sticky="e")

        ttk.Label(c_size, text="Độ mờ (Opacity):", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.var_wm_opacity = tk.DoubleVar(value=0.45)
        op_sl = ttk.Scale(
            c_size,
            from_=0.05,
            to=1.0,
            variable=self.var_wm_opacity,
            style="Dark.Horizontal.TScale",
            command=lambda v: self._on_wm_ui_change(),
        )
        op_sl.grid(row=1, column=1, sticky="ew", padx=(4, 8), pady=4)
        self.lbl_wm_opacity = ttk.Label(c_size, text="45%", style="Card.TLabel", width=6)
        self.lbl_wm_opacity.grid(row=1, column=2, sticky="e")

        c_pos = self._make_card(left_col, "Chỉnh vị trí logo", "Chọn mốc nhanh hoặc kéo thanh X / Y để căn vị trí")
        c_pos.columnconfigure(1, weight=1)

        ttk.Label(c_pos, text="Căn ngang (X):", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=4)
        self.var_wm_ax = tk.StringVar(value="center")
        ax_cb = ttk.Combobox(
            c_pos,
            textvariable=self.var_wm_ax,
            values=["center", "left", "right", "custom"],
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        )
        ax_cb.grid(row=0, column=1, sticky="w", pady=4)
        ax_cb.bind("<<ComboboxSelected>>", lambda e: self._on_wm_ui_change())

        ttk.Label(c_pos, text="Căn dọc (Y):", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=4)
        self.var_wm_ay = tk.StringVar(value="middle")
        ay_cb = ttk.Combobox(
            c_pos,
            textvariable=self.var_wm_ay,
            values=["middle", "top", "bottom", "custom"],
            state="readonly",
            style="Dark.TCombobox",
            width=14,
        )
        ay_cb.grid(row=1, column=1, sticky="w", pady=4)
        ay_cb.bind("<<ComboboxSelected>>", lambda e: self._on_wm_ui_change())

        ttk.Label(c_pos, text="Kéo X (%):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=4)
        self.var_wm_px = tk.DoubleVar(value=50.0)
        px_sl = ttk.Scale(
            c_pos,
            from_=0.0,
            to=100.0,
            variable=self.var_wm_px,
            style="Dark.Horizontal.TScale",
            command=lambda v: self._set_custom_axis("x", v),
        )
        px_sl.grid(row=2, column=1, sticky="ew", padx=(4, 8), pady=4)
        self.lbl_wm_px = ttk.Label(c_pos, text="50%", style="Card.TLabel", width=6)
        self.lbl_wm_px.grid(row=2, column=2, sticky="e")

        ttk.Label(c_pos, text="Kéo Y (%):", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=4)
        self.var_wm_py = tk.DoubleVar(value=50.0)
        py_sl = ttk.Scale(
            c_pos,
            from_=0.0,
            to=100.0,
            variable=self.var_wm_py,
            style="Dark.Horizontal.TScale",
            command=lambda v: self._set_custom_axis("y", v),
        )
        py_sl.grid(row=3, column=1, sticky="ew", padx=(4, 8), pady=4)
        self.lbl_wm_py = ttk.Label(c_pos, text="50%", style="Card.TLabel", width=6)
        self.lbl_wm_py.grid(row=3, column=2, sticky="e")

        c_prev = self._make_card(right_col, "Xem trước & Kéo trực tiếp", "Kéo khung logo trên màn hình mô phỏng để chỉnh X / Y")
        self.preview_canvas = tk.Canvas(
            c_prev,
            bg="#090D12",
            highlightbackground=p["border"],
            highlightthickness=1,
            height=290,
            cursor="fleur",
        )
        self.preview_canvas.pack(fill="both", expand=True)
        self.preview_canvas.bind("<ButtonPress-1>", self._on_canvas_press)
        self.preview_canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.preview_canvas.bind("<Configure>", lambda e: self._redraw_preview())

        prev_foot = ttk.Frame(c_prev, style="Card.TFrame")
        prev_foot.pack(fill="x", pady=(8, 0))
        ttk.Button(prev_foot, text="Giữa ngang màn", style="Ghost.TButton", command=self._preset_center_band).pack(side="left")
        ttk.Button(prev_foot, text="Trên ngang màn", style="Ghost.TButton", command=self._preset_top_band).pack(
            side="left", padx=6
        )
        ttk.Button(prev_foot, text="Dưới ngang màn", style="Ghost.TButton", command=self._preset_bottom_band).pack(
            side="left"
        )
        ttk.Button(prev_foot, text="Lưu cấu hình", style="Accent.TButton", command=self._save_ui_config).pack(side="right")

    def _set_custom_axis(self, axis: str, val):
        if axis == "x":
            self.var_wm_ax.set("custom")
        else:
            self.var_wm_ay.set("custom")
        self._on_wm_ui_change()

    def _preset_center_band(self):
        self.var_wm_enabled.set(True)
        self.var_wm_layout.set("horizontal_band")
        self.var_wm_scale.set(90.0)
        self.var_wm_ax.set("center")
        self.var_wm_ay.set("middle")
        self._on_wm_ui_change()

    def _preset_top_band(self):
        self.var_wm_enabled.set(True)
        self.var_wm_layout.set("horizontal_band")
        self.var_wm_scale.set(90.0)
        self.var_wm_ax.set("center")
        self.var_wm_ay.set("top")
        self._on_wm_ui_change()

    def _preset_bottom_band(self):
        self.var_wm_enabled.set(True)
        self.var_wm_layout.set("horizontal_band")
        self.var_wm_scale.set(90.0)
        self.var_wm_ax.set("center")
        self.var_wm_ay.set("bottom")
        self._on_wm_ui_change()

    def _on_wm_ui_change(self):
        sc = float(self.var_wm_scale.get())
        op = float(self.var_wm_opacity.get())
        px = float(self.var_wm_px.get())
        py = float(self.var_wm_py.get())

        self.lbl_wm_scale.configure(text=f"{int(round(sc))}%")
        self.lbl_wm_opacity.configure(text=f"{int(round(op * 100))}%")
        self.lbl_wm_px.configure(text=f"{int(round(px))}%")
        self.lbl_wm_py.configure(text=f"{int(round(py))}%")
        self._refresh_tool_badge()
        self._redraw_preview()

    def _on_canvas_press(self, event):
        if not self._preview_box:
            return
        bx1, by1, bx2, by2 = self._preview_box
        if bx1 <= event.x <= bx2 and by1 <= event.y <= by2:
            self._drag_start = (event.x, event.y, float(self.var_wm_px.get()), float(self.var_wm_py.get()))
        else:
            self._drag_start = None

    def _on_canvas_drag(self, event):
        if not self._drag_start or not self._preview_box:
            return
        sx, sy, start_px, start_py = self._drag_start
        cw = max(1, self.preview_canvas.winfo_width() - 24)
        ch = max(1, self.preview_canvas.winfo_height() - 24)
        bx1, by1, bx2, by2 = self._preview_box
        bw = max(1, bx2 - bx1)
        bh = max(1, by2 - by1)

        dx_pct = ((event.x - sx) / max(1, cw - bw)) * 100.0 if cw > bw else 0.0
        dy_pct = ((event.y - sy) / max(1, ch - bh)) * 100.0 if ch > bh else 0.0

        new_px = max(0.0, min(100.0, start_px + dx_pct))
        new_py = max(0.0, min(100.0, start_py + dy_pct))

        self.var_wm_px.set(round(new_px, 1))
        self.var_wm_py.set(round(new_py, 1))
        self.var_wm_ax.set("custom")
        self.var_wm_ay.set("custom")
        self._on_wm_ui_change()

    def _redraw_preview(self):
        c = self.preview_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 40 or h < 40:
            return

        pad = 12
        fw = w - pad * 2
        fh = h - pad * 2
        c.create_rectangle(pad, pad, pad + fw, pad + fh, outline="#334155", fill="#101722", width=1)
        c.create_text(
            pad + fw // 2,
            pad + 14,
            text=f"Khung mô phỏng ({BRAND}) — Kéo dải logo để chỉnh vị trí",
            fill="#64748B",
            font=("Segoe UI", 8),
        )

        cfg = self._collect_config()
        wm_path = Path(cfg["watermark_path"]) if cfg["watermark_path"] else None
        logo_w, logo_h = 400, 90
        if wm_path and wm_path.is_file():
            try:
                with Image.open(wm_path) as im:
                    logo_w, logo_h = im.size
            except Exception:
                pass

        x, y, tw, th = compute_logo_rect(fw, fh, logo_w, logo_h, cfg)
        rx1 = pad + x
        ry1 = pad + y
        rx2 = rx1 + tw
        ry2 = ry1 + th
        self._preview_box = (rx1, ry1, rx2, ry2)

        fill_col = "#1D4ED8" if cfg["watermark_enabled"] else "#1E293B"
        border_col = "#38BDF8" if cfg["watermark_enabled"] else "#475569"
        c.create_rectangle(
            rx1,
            ry1,
            rx2,
            ry2,
            fill=fill_col,
            outline=border_col,
            width=2,
            dash=(4, 2) if cfg["watermark_layout"] == "horizontal_band" else (),
        )

        label = wm_path.name if (wm_path and wm_path.name) else "LOGO NGANG MÀN"
        op_pct = int(round(float(cfg["watermark_opacity"]) * 100))
        sc_pct = int(round(float(cfg["watermark_scale_pct"])))
        c.create_text(
            (rx1 + rx2) // 2,
            (ry1 + ry2) // 2,
            text=f"{label}  [{sc_pct}% • {op_pct}%]",
            fill="#F8FAFC",
            font=("Segoe UI", 9, "bold"),
        )

    def _build_inspector_page(self, parent: ttk.Frame):
        p = self.palette
        c_preset = self._make_card(parent, "Preset chuyển đổi nhanh", "Chọn nhanh cấu hình tối ưu chất lượng hoặc dung lượng")
        c_preset.columnconfigure(1, weight=1)

        ttk.Label(c_preset, text="Mẫu cấu hình:", style="Card.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=5)
        self.var_preset = tk.StringVar(value=list(PRESETS.keys())[0])
        ttk.Combobox(
            c_preset,
            textvariable=self.var_preset,
            values=list(PRESETS.keys()),
            state="readonly",
            style="Dark.TCombobox",
            width=44,
        ).grid(row=0, column=1, sticky="w", pady=5)
        ttk.Button(c_preset, text="Áp dụng Preset", style="Accent.TButton", command=self._apply_preset).grid(
            row=0, column=2, padx=(10, 0), pady=5
        )

        c_probe = self._make_card(parent, "Kiểm tra thông số tệp (Ảnh / Video)", "Xem độ phân giải, FPS và codec trước khi xuất")
        probe_top = ttk.Frame(c_probe, style="Card.TFrame")
        probe_top.pack(fill="x", pady=(0, 8))
        ttk.Button(probe_top, text="Quét thông số thư mục nguồn", style="Ghost.TButton", command=self._scan_media_info).pack(
            side="left"
        )
        ttk.Button(probe_top, text="Chọn 1 tệp lẻ để soi", style="Ghost.TButton", command=self._probe_single_file).pack(
            side="left", padx=8
        )

        self.txt_probe = tk.Text(
            c_probe,
            bg=p["card_alt"],
            fg="#CBD5E1",
            relief="flat",
            bd=0,
            height=15,
            font=("Consolas", 9),
            wrap="word",
        )
        self.txt_probe.pack(fill="both", expand=True)

    def _build_config_page(self, parent: ttk.Frame):
        c_img = self._make_card(parent, "Cấu hình Ảnh (giữ nguyên độ phân giải gốc)", "Tối ưu độ nét và màu sắc")
        self.var_keep_meta = tk.BooleanVar(value=True)
        self.var_webp_lossless = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            c_img,
            text="Giữ EXIF / ICC Profile & tự xoay đúng hướng ảnh",
            variable=self.var_keep_meta,
            style="Dark.TCheckbutton",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(
            c_img,
            text="WEBP Lossless (không giảm chất lượng điểm ảnh)",
            variable=self.var_webp_lossless,
            style="Dark.TCheckbutton",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=4)

        ttk.Label(c_img, text="Chất lượng JPG (1 - 100):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=6)
        self.var_jpg_q = tk.StringVar(value="100")
        ttk.Entry(c_img, textvariable=self.var_jpg_q, style="Dark.TEntry", width=10).grid(row=2, column=1, sticky="w", pady=6)

        c_vid = self._make_card(parent, "Cấu hình Video & FPS", "Mặc định giữ nguyên FPS gốc để không giật/mất khung hình")
        c_vid.columnconfigure(1, weight=1)

        ttk.Label(c_vid, text="Chế độ chất lượng:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=5)
        self.var_vid_q = tk.StringVar(value="high")
        ttk.Combobox(
            c_vid,
            textvariable=self.var_vid_q,
            values=["high", "balanced", "remux"],
            state="readonly",
            style="Dark.TCombobox",
            width=18,
        ).grid(row=0, column=1, sticky="w", pady=5)

        ttk.Label(c_vid, text="Chế độ FPS:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=5)
        fps_row = ttk.Frame(c_vid, style="Card.TFrame")
        fps_row.grid(row=1, column=1, sticky="w", pady=5)
        self.var_fps_mode = tk.StringVar(value="keep")
        ttk.Radiobutton(fps_row, text="Giữ FPS gốc", variable=self.var_fps_mode, value="keep", style="Dark.TRadiobutton").pack(
            side="left", padx=(0, 14)
        )
        ttk.Radiobutton(
            fps_row, text="Tùy chỉnh FPS:", variable=self.var_fps_mode, value="custom", style="Dark.TRadiobutton"
        ).pack(side="left", padx=(0, 6))
        self.var_custom_fps = tk.StringVar(value="")
        ttk.Entry(fps_row, textvariable=self.var_custom_fps, style="Dark.TEntry", width=8).pack(side="left")

        ttk.Label(c_vid, text="Đường dẫn ffmpeg:", style="Card.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=5)
        self.var_ffmpeg = tk.StringVar(value="ffmpeg")
        ttk.Entry(c_vid, textvariable=self.var_ffmpeg, style="Dark.TEntry").grid(row=2, column=1, sticky="ew", pady=5)
        ttk.Button(c_vid, text="Chọn ffmpeg.exe", style="Ghost.TButton", command=self._pick_ffmpeg).grid(
            row=2, column=2, padx=(8, 0), pady=5
        )

        ttk.Label(c_vid, text="Đường dẫn ffprobe:", style="Card.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 10), pady=5)
        self.var_ffprobe = tk.StringVar(value="ffprobe")
        ttk.Entry(c_vid, textvariable=self.var_ffprobe, style="Dark.TEntry").grid(row=3, column=1, sticky="ew", pady=5)
        ttk.Button(c_vid, text="Chọn ffprobe.exe", style="Ghost.TButton", command=self._pick_ffprobe).grid(
            row=3, column=2, padx=(8, 0), pady=5
        )

        foot_cfg = ttk.Frame(parent)
        foot_cfg.pack(fill="x", pady=(4, 0))
        ttk.Button(foot_cfg, text="Lưu cấu hình ngay", style="Accent.TButton", command=self._save_ui_config).pack(side="left")
        ttk.Button(foot_cfg, text="Khôi phục mặc định", style="Ghost.TButton", command=self._reset_config).pack(
            side="left", padx=8
        )
        ttk.Label(foot_cfg, text=f"File lưu: {get_config_path().name}", style="TLabel").pack(side="right")

    def _load_into_ui(self):
        c = self.cfg
        self.var_preset.set(c.get("preset", list(PRESETS.keys())[0]))
        self.var_in_dir.set(c.get("input_dir", ""))
        self.var_out_dir.set(c.get("output_dir", ""))
        self.var_mode.set(c.get("mode", "all"))
        self.var_img_fmt.set(c.get("image_format", "png"))
        self.var_vid_fmt.set(c.get("video_format", "mp4"))
        self.var_recursive.set(bool(c.get("recursive", True)))
        self.var_overwrite.set(bool(c.get("overwrite", True)))
        self.var_strip_audio.set(bool(c.get("strip_audio", False)))
        self.var_wm_enabled.set(bool(c.get("watermark_enabled", False)))
        self.var_wm_path.set(c.get("watermark_path", ""))
        self.var_wm_layout.set(c.get("watermark_layout", "horizontal_band"))
        self.var_wm_scale.set(float(c.get("watermark_scale_pct", 85.0)))
        self.var_wm_opacity.set(float(c.get("watermark_opacity", 0.45)))
        self.var_wm_ax.set(c.get("watermark_align_x", "center"))
        self.var_wm_ay.set(c.get("watermark_align_y", "middle"))
        self.var_wm_px.set(float(c.get("watermark_pos_x_pct", 50.0)))
        self.var_wm_py.set(float(c.get("watermark_pos_y_pct", 50.0)))
        self.var_keep_meta.set(bool(c.get("keep_exif_icc", True)))
        self.var_webp_lossless.set(bool(c.get("webp_lossless", True)))
        self.var_jpg_q.set(str(c.get("jpeg_quality", 100)))
        self.var_vid_q.set(c.get("video_quality", "high"))
        self.var_fps_mode.set(c.get("fps_mode", "keep"))
        self.var_custom_fps.set(str(c.get("custom_fps", "")))
        self.var_ffmpeg.set(c.get("ffmpeg_path", "ffmpeg"))
        self.var_ffprobe.set(c.get("ffprobe_path", "ffprobe"))
        self._on_wm_ui_change()

    def _collect_config(self) -> dict:
        try:
            q_val = int(self.var_jpg_q.get().strip())
        except ValueError:
            q_val = 100
        q_val = max(1, min(100, q_val))

        out_dir = self.var_out_dir.get().strip()
        if not out_dir:
            out_dir = str(get_app_dir() / "output_hnghiazzr6")

        return {
            "brand": BRAND,
            "preset": self.var_preset.get(),
            "input_dir": self.var_in_dir.get().strip(),
            "output_dir": out_dir,
            "mode": self.var_mode.get(),
            "image_format": self.var_img_fmt.get().strip().lower(),
            "video_format": self.var_vid_fmt.get().strip().lower(),
            "recursive": bool(self.var_recursive.get()),
            "overwrite": bool(self.var_overwrite.get()),
            "strip_audio": bool(self.var_strip_audio.get()),
            "watermark_enabled": bool(self.var_wm_enabled.get()),
            "watermark_path": self.var_wm_path.get().strip(),
            "watermark_layout": self.var_wm_layout.get().strip(),
            "watermark_scale_pct": round(float(self.var_wm_scale.get()), 2),
            "watermark_opacity": round(float(self.var_wm_opacity.get()), 3),
            "watermark_align_x": self.var_wm_ax.get().strip(),
            "watermark_align_y": self.var_wm_ay.get().strip(),
            "watermark_pos_x_pct": round(float(self.var_wm_px.get()), 2),
            "watermark_pos_y_pct": round(float(self.var_wm_py.get()), 2),
            "keep_exif_icc": bool(self.var_keep_meta.get()),
            "webp_lossless": bool(self.var_webp_lossless.get()),
            "jpeg_quality": q_val,
            "video_quality": self.var_vid_q.get().strip(),
            "fps_mode": self.var_fps_mode.get().strip(),
            "custom_fps": self.var_custom_fps.get().strip(),
            "ffmpeg_path": self.var_ffmpeg.get().strip() or "ffmpeg",
            "ffprobe_path": self.var_ffprobe.get().strip() or "ffprobe",
        }

    def _apply_preset(self):
        name = self.var_preset.get()
        p_cfg = PRESETS.get(name)
        if not p_cfg:
            return
        self.cfg.update(p_cfg)
        self.cfg["preset"] = name
        self._load_into_ui()
        save_config_file(self.cfg)
        self._append_log(f"[PRESET] Đã áp dụng: {name}")
        self._switch_page("convert")

    def _save_ui_config(self):
        self.cfg = self._collect_config()
        p = save_config_file(self.cfg)
        self._refresh_tool_badge()
        self._append_log(f"[CONFIG] Đã lưu tại: {p}")

    def _reset_config(self):
        self.cfg = DEFAULT_CONFIG.copy()
        save_config_file(self.cfg)
        self._load_into_ui()
        self._append_log("[CONFIG] Đã khôi phục cấu hình mặc định.")

    def _pick_in_dir(self):
        d = filedialog.askdirectory(title="Chọn thư mục nguồn")
        if d:
            self.var_in_dir.set(d)

    def _pick_out_dir(self):
        d = filedialog.askdirectory(title="Chọn thư mục đích")
        if d:
            self.var_out_dir.set(d)

    def _pick_logo(self):
        f = filedialog.askopenfilename(
            title="Chọn ảnh logo watermark",
            filetypes=[("Image files", "*.png *.webp *.jpg *.jpeg *.bmp"), ("All files", "*.*")],
        )
        if f:
            self.var_wm_path.set(f)
            self._on_wm_ui_change()

    def _pick_ffmpeg(self):
        f = filedialog.askopenfilename(title="Chọn ffmpeg.exe", filetypes=[("Executable", "*.exe"), ("All files", "*.*")])
        if f:
            self.var_ffmpeg.set(f)
            self._refresh_tool_badge()

    def _pick_ffprobe(self):
        f = filedialog.askopenfilename(title="Chọn ffprobe.exe", filetypes=[("Executable", "*.exe"), ("All files", "*.*")])
        if f:
            self.var_ffprobe.set(f)
            self._refresh_tool_badge()

    def _open_output_dir(self):
        out = Path(self._collect_config()["output_dir"])
        out.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", str(out)])

    def _clear_log(self):
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

    def _append_log(self, line: str):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", line + "\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _write_probe(self, text: str):
        self.txt_probe.delete("1.0", "end")
        self.txt_probe.insert("1.0", text)

    def _scan_media_info(self):
        cfg = self._collect_config()
        src = Path(cfg["input_dir"])
        if not cfg["input_dir"] or not src.is_dir():
            messagebox.showwarning("Thiếu thư mục", "Hãy chọn thư mục nguồn hợp lệ ở tab Chuyển đổi.")
            return

        ffprobe_bin = resolve_tool(cfg["ffprobe_path"], "ffprobe")
        walker = src.rglob("*") if cfg["recursive"] else src.glob("*")
        files = [p for p in walker if p.is_file() and p.suffix.lower() in (IMAGE_EXTS | VIDEO_EXTS)]

        lines = [f"Tổng số tệp tìm thấy: {len(files)} ({BRAND})", "-" * 72]
        for f in files[:120]:
            ext = f.suffix.lower()
            if ext in IMAGE_EXTS:
                try:
                    with Image.open(f) as im:
                        lines.append(f"[ẢNH]   {f.name} — {im.size[0]}x{im.size[1]} ({im.mode})")
                except Exception as exc:
                    lines.append(f"[ẢNH]   {f.name} — Lỗi: {exc}")
            elif ext in VIDEO_EXTS:
                info = probe_video_info(f, ffprobe_bin)
                lines.append(f"[VIDEO] {f.name} — {info}")

        if len(files) > 120:
            lines.append(f"... và {len(files) - 120} tệp khác.")
        self._write_probe("\n".join(lines))

    def _probe_single_file(self):
        f_path = filedialog.askopenfilename(
            title="Chọn tệp ảnh hoặc video",
            filetypes=[
                (
                    "Media files",
                    "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.mp4 *.mkv *.avi *.mov *.webm *.flv",
                )
            ],
        )
        if not f_path:
            return
        p = Path(f_path)
        cfg = self._collect_config()
        if p.suffix.lower() in IMAGE_EXTS:
            with Image.open(p) as im:
                self._write_probe(
                    f"Tệp: {p.name}\nLoại: Ảnh\nKích thước: {im.size[0]}x{im.size[1]}\nMode: {im.mode}\n{BRAND}"
                )
        else:
            fp = resolve_tool(cfg["ffprobe_path"], "ffprobe")
            info = probe_video_info(p, fp)
            self._write_probe(f"Tệp: {p.name}\nLoại: Video\nThông số: {info}\n{BRAND}")

    def _start_batch(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return

        cfg = self._collect_config()
        self.cfg = cfg
        save_config_file(cfg)

        src_root = Path(cfg["input_dir"])
        if not cfg["input_dir"] or not src_root.exists() or not src_root.is_dir():
            messagebox.showwarning("Thiếu thư mục", "Vui lòng chọn thư mục nguồn hợp lệ.")
            return

        if cfg["watermark_enabled"]:
            wm_p = Path(cfg["watermark_path"])
            if not cfg["watermark_path"] or not wm_p.is_file():
                messagebox.showwarning("Thiếu Logo", "Bạn đang bật Watermark nhưng chưa chọn file logo hợp lệ.")
                return

        if cfg["fps_mode"] == "custom":
            try:
                fps_val = float(cfg["custom_fps"])
                if fps_val <= 0:
                    raise ValueError()
            except ValueError:
                messagebox.showwarning("FPS không hợp lệ", "Vui lòng nhập số FPS lớn hơn 0 hoặc chọn Giữ FPS gốc.")
                return

        self.stop_flag.clear()
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.progress.configure(value=0, maximum=100)
        self.lbl_progress.configure(text="Đang khởi chạy...")
        self._append_log(f"=== Bắt đầu xử lý ({BRAND}) ===")

        self.worker_thread = threading.Thread(target=self._run_worker, args=(cfg,), daemon=True)
        self.worker_thread.start()

    def _stop_batch(self):
        self.stop_flag.set()
        self.lbl_progress.configure(text="Đang dừng...")
        self._append_log("[STOP] Đang dừng sau tệp hiện tại...")

    def _run_worker(self, cfg: dict):
        src_root = Path(cfg["input_dir"])
        dst_root = Path(cfg["output_dir"])
        mode = cfg["mode"]

        allowed_exts = set()
        if mode in ("all", "image"):
            allowed_exts |= IMAGE_EXTS
        if mode in ("all", "video"):
            allowed_exts |= VIDEO_EXTS

        ffmpeg_bin = resolve_tool(cfg["ffmpeg_path"], "ffmpeg") if mode in ("all", "video") else None
        walker = src_root.rglob("*") if cfg["recursive"] else src_root.glob("*")
        files = [p for p in walker if p.is_file() and p.suffix.lower() in allowed_exts]

        total = len(files)
        if total == 0:
            self.msg_queue.put(("log", "Không tìm thấy tệp ảnh/video phù hợp."))
            self.msg_queue.put(("done", (0, 0)))
            return

        self.msg_queue.put(("init_prog", total))
        ok = err = 0

        for idx, item in enumerate(files, start=1):
            if self.stop_flag.is_set():
                break

            rel = item.parent.relative_to(src_root) if cfg["recursive"] else Path(".")
            target_dir = dst_root / rel
            ext = item.suffix.lower()

            try:
                if ext in IMAGE_EXTS:
                    saved = convert_image_file(item, target_dir, cfg)
                    ok += 1
                    self.msg_queue.put(("log", f"[ẢNH OK] {item.name} -> {saved.name}"))
                elif ext in VIDEO_EXTS:
                    if not ffmpeg_bin:
                        raise RuntimeError("Không tìm thấy ffmpeg. Hãy kiểm tra tab Cấu hình.")
                    saved = convert_video_file(item, target_dir, cfg, ffmpeg_bin)
                    ok += 1
                    self.msg_queue.put(("log", f"[VIDEO OK] {item.name} -> {saved.name}"))
            except Exception as exc:
                err += 1
                self.msg_queue.put(("log", f"[LỖI] {item.name}: {exc}"))

            self.msg_queue.put(("step_prog", (idx, total)))

        self.msg_queue.put(("done", (ok, err)))

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.msg_queue.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                elif kind == "init_prog":
                    self.progress.configure(maximum=max(1, payload), value=0)
                elif kind == "step_prog":
                    idx, total = payload
                    self.progress.configure(value=idx)
                    self.lbl_progress.configure(text=f"Đang xử lý {idx}/{total}")
                elif kind == "done":
                    ok, err = payload
                    self.lbl_progress.configure(text=f"Hoàn tất: {ok} OK / {err} lỗi")
                    self._append_log(f"Hoàn tất: {ok} thành công, {err} lỗi | {BRAND}")
                    self.btn_start.configure(state="normal")
                    self.btn_stop.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)


if __name__ == "__main__":
    app = StudioApp()
    app.mainloop()