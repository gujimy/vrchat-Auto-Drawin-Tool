from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageTk

from .config import ImageConfig


def load_image(path: str) -> Tuple[Image.Image, np.ndarray]:
    image_path = Path(path)
    pil_image = Image.open(image_path).convert("RGB")
    cv_image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
    return pil_image, cv_image


def crop_image(
    pil_image: Image.Image, crop_box: Optional[Tuple[int, int, int, int]]
) -> Image.Image:
    if not crop_box:
        return pil_image
    x1, y1, x2, y2 = crop_box
    return pil_image.crop((min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)))


def preprocess_image(cv_image: np.ndarray, cfg: ImageConfig) -> np.ndarray:
    image = cv_image
    if cfg.grayscale:
        image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if cfg.blur_size and cfg.blur_size > 1:
        image = cv2.GaussianBlur(image, (cfg.blur_size, cfg.blur_size), 0)

    if cfg.threshold_type.lower() == "otsu":
        _, binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    else:
        _, binary = cv2.threshold(image, cfg.threshold_value, 255, cv2.THRESH_BINARY)
    return binary


def resize_for_processing(pil_image: Image.Image, max_side: int) -> tuple[Image.Image, float]:
    """Resize an image to keep its longest side under ``max_side``.

    Returns the resized image plus the scale factor to map results back to the
    original resolution.
    """

    if max_side <= 0:
        return pil_image, 1.0

    longest = max(pil_image.width, pil_image.height)
    if longest <= max_side:
        return pil_image, 1.0

    ratio = max_side / float(longest)
    resized = pil_image.resize(
        (int(pil_image.width * ratio), int(pil_image.height * ratio)),
        resample=Image.LANCZOS,
    )
    return resized, 1.0 / ratio


def to_tk_image(pil_image: Image.Image) -> ImageTk.PhotoImage:
    return ImageTk.PhotoImage(pil_image)


def resize_for_display(pil_image: Image.Image, max_size: Tuple[int, int]) -> Tuple[Image.Image, float]:
    max_w, max_h = max_size
    ratio = min(max_w / pil_image.width, max_h / pil_image.height)
    if abs(ratio - 1.0) < 1e-6:
        return pil_image, 1.0
    resized = pil_image.resize(
        (int(pil_image.width * ratio), int(pil_image.height * ratio)),
        resample=Image.LANCZOS,
    )
    return resized, ratio
