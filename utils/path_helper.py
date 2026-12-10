import sys
import os

def get_resource_path(relative_path):
    """
    Get the absolute path to a resource, works for dev and for PyInstaller.
    """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # We are running in normal python environment
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        
    return os.path.join(base_path, relative_path)

def set_window_icon(window):
    """Sets the logo icon for the given window."""
    try:
        icon_path = get_resource_path("assets/logo_final.ico")
        window.iconbitmap(icon_path)
        # CustomTkinter overwrites Toplevel icons after 200ms, so we overwrite it again after 250ms
        window.after(250, lambda: window.iconbitmap(icon_path))
    except Exception as e:
        pass


def load_svg_icon(relative_path: str, size: tuple[int, int] = (18, 18)):
    """Render an SVG asset at 2x scale into a crisp transparent CTkImage."""
    import io
    import customtkinter as ctk
    import resvg_py
    from PIL import Image

    with open(get_resource_path(relative_path), "r", encoding="utf-8") as f:
        svg_data = f.read()
    png_bytes = resvg_py.svg_to_bytes(svg_data, width=size[0] * 2, height=size[1] * 2)
    img = Image.open(io.BytesIO(png_bytes))
    return ctk.CTkImage(light_image=img, size=size)
