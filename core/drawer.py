import ctypes
import math
import platform
import time
from threading import Event
from typing import List, Sequence, Tuple

from .config import DrawingConfig
from .stroke_extractor import Stroke, stroke_bounds

# Windows API constants
INPUT_MOUSE = 0
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


def _raise_if_not_windows() -> None:
    if platform.system().lower() != "windows":
        raise EnvironmentError("Mouse drawing requires Windows APIs. Run on Windows.")


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("mi", MOUSEINPUT),
    ]


SendInput = ctypes.windll.user32.SendInput
GetCursorPos = ctypes.windll.user32.GetCursorPos


def _send_mouse_event(flags: int, dx: int = 0, dy: int = 0) -> None:
    extra = ctypes.c_ulong(0)
    input_struct = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(dx=dx, dy=dy, mouseData=0, dwFlags=flags, time=0, dwExtraInfo=ctypes.pointer(extra)),
    )
    SendInput(1, ctypes.pointer(input_struct), ctypes.sizeof(INPUT))


def move_cursor_relative(dx: int, dy: int) -> None:
    _raise_if_not_windows()
    if dx == 0 and dy == 0:
        return
    _send_mouse_event(MOUSEEVENTF_MOVE, dx=dx, dy=dy)


def press_left() -> None:
    _raise_if_not_windows()
    _send_mouse_event(MOUSEEVENTF_LEFTDOWN)


def release_left() -> None:
    _raise_if_not_windows()
    _send_mouse_event(MOUSEEVENTF_LEFTUP)


def get_cursor() -> Tuple[int, int]:
    _raise_if_not_windows()
    pt = POINT()
    GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def draw_strokes(
    strokes: Sequence[Stroke],
    cfg: DrawingConfig,
    stop_event: Event,
) -> None:
    _raise_if_not_windows()
    if not strokes:
        return

    start_x, start_y = get_cursor()
    min_x, min_y, max_x, max_y = stroke_bounds(strokes)
    center_x = (min_x + max_x) / 2
    center_y = (min_y + max_y) / 2

    offset_x = start_x - center_x * cfg.pixel_to_screen_scale
    offset_y = start_y - center_y * cfg.pixel_to_screen_scale

    time.sleep(cfg.start_delay)

    scaled_strokes: List[List[Tuple[int, int]]] = []
    for stroke in strokes:
        if stop_event.is_set():
            break
        if not stroke:
            continue
        screen_points: List[Tuple[int, int]] = []
        for x, y in stroke:
            screen_x = int(x * cfg.pixel_to_screen_scale + offset_x)
            screen_y = int(y * cfg.pixel_to_screen_scale + offset_y)
            screen_points.append((screen_x, screen_y))
        scaled_strokes.append(_densify_stroke(screen_points, cfg.max_step_px))

    ordered = _order_strokes_by_proximity(scaled_strokes)

    current_x, current_y = start_x, start_y
    base_draw_delay = max(cfg.draw_speed, 0.09)
    base_lift_delay = max(cfg.lift_pen_delay, 0.09)

    for stroke in ordered:
        if stop_event.is_set() or not stroke:
            break

        current_x, current_y = _move_relatively(
            current_x, current_y, stroke[0], cfg, stop_event, delay=False, draw_delay=base_draw_delay
        )
        if stop_event.is_set():
            break

        time.sleep(base_draw_delay)
        press_left()
        time.sleep(base_draw_delay)
        for point in stroke[1:]:
            if stop_event.is_set():
                break
            current_x, current_y = _move_relatively(
                current_x, current_y, point, cfg, stop_event, delay=True, draw_delay=base_draw_delay
            )
        release_left()
        time.sleep(base_lift_delay)


def _densify_stroke(points: List[Tuple[int, int]], max_step: int) -> List[Tuple[int, int]]:
    if not points or max_step <= 1:
        return points
    dense = [points[0]]
    for target in points[1:]:
        last = dense[-1]
        dx = target[0] - last[0]
        dy = target[1] - last[1]
        distance = math.hypot(dx, dy)
        if distance > max_step:
            steps = int(distance // max_step)
            for step in range(1, steps + 1):
                ratio = min(1.0, step * max_step / distance)
                dense.append((int(last[0] + dx * ratio), int(last[1] + dy * ratio)))
        dense.append(target)
    return dense


def _order_strokes_by_proximity(strokes: List[List[Tuple[int, int]]]) -> List[List[Tuple[int, int]]]:
    ordered: List[List[Tuple[int, int]]] = []
    remaining = strokes.copy()
    if not remaining:
        return ordered

    current = remaining.pop(0)
    ordered.append(current)
    while remaining:
        last_point = ordered[-1][-1]
        best_index = 0
        best_distance = float("inf")
        best_reversed = False
        for idx, stroke in enumerate(remaining):
            if not stroke:
                continue
            start_dist = math.hypot(stroke[0][0] - last_point[0], stroke[0][1] - last_point[1])
            end_dist = math.hypot(stroke[-1][0] - last_point[0], stroke[-1][1] - last_point[1])
            if start_dist < best_distance:
                best_distance = start_dist
                best_index = idx
                best_reversed = False
            if end_dist < best_distance:
                best_distance = end_dist
                best_index = idx
                best_reversed = True
        next_stroke = remaining.pop(best_index)
        if best_reversed:
            next_stroke = list(reversed(next_stroke))
        ordered.append(next_stroke)
    return ordered


def _move_relatively(
    current_x: int,
    current_y: int,
    target: Tuple[int, int],
    cfg: DrawingConfig,
    stop_event: Event,
    *,
    delay: bool,
    draw_delay: float,
) -> Tuple[int, int]:
    dx = target[0] - current_x
    dy = target[1] - current_y
    distance = math.hypot(dx, dy)
    if distance == 0:
        return current_x, current_y

    max_step = max(1, cfg.max_step_px)
    steps = max(1, int(math.ceil(distance / max_step)))
    step_dx = dx / steps
    step_dy = dy / steps

    accum_x = float(current_x)
    accum_y = float(current_y)
    last_int_x = current_x
    last_int_y = current_y

    for _ in range(steps):
        if stop_event.is_set():
            break
        accum_x += step_dx
        accum_y += step_dy
        next_int_x = int(round(accum_x))
        next_int_y = int(round(accum_y))
        rel_dx = next_int_x - last_int_x
        rel_dy = next_int_y - last_int_y
        if rel_dx or rel_dy:
            move_cursor_relative(rel_dx, rel_dy)
            last_int_x += rel_dx
            last_int_y += rel_dy
        if delay:
            time.sleep(draw_delay)

    return last_int_x, last_int_y
