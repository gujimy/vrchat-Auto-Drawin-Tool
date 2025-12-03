"""
VRChat Drawing Script - Core Module
核心功能模块
"""

from .config import ImageConfig, ContourConfig, DrawingConfig, AppConfig
from .drawer import (
    move_cursor_relative,
    press_left,
    release_left,
    get_cursor,
    draw_strokes,
)
from .image_processing import (
    load_image,
    crop_image,
    preprocess_image,
    resize_for_processing,
    to_tk_image,
    resize_for_display,
)
from .stroke_extractor import extract_strokes, stroke_bounds, Point, Stroke
from .vectorizer import DrawingPoint, DrawingStroke, ImageVectorizer

__all__ = [
    # Config
    "ImageConfig",
    "ContourConfig",
    "DrawingConfig",
    "AppConfig",
    # Drawer
    "move_cursor_relative",
    "press_left",
    "release_left",
    "get_cursor",
    "draw_strokes",
    # Image Processing
    "load_image",
    "crop_image",
    "preprocess_image",
    "resize_for_processing",
    "to_tk_image",
    "resize_for_display",
    # Stroke Extractor
    "extract_strokes",
    "stroke_bounds",
    "Point",
    "Stroke",
    # Vectorizer
    "DrawingPoint",
    "DrawingStroke",
    "ImageVectorizer",
]