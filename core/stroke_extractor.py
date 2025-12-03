from typing import List, Sequence, Tuple

import cv2
import numpy as np
from skimage.morphology import skeletonize

from .config import ContourConfig

Point = Tuple[int, int]
Stroke = List[Point]


def _resample_points(points: np.ndarray, step: float) -> Stroke:
    if step <= 0 or len(points) < 2:
        return [(int(pt[0]), int(pt[1])) for pt in points]

    distances = np.sqrt(np.sum(np.diff(points, axis=0) ** 2, axis=1))
    total_length = float(np.sum(distances))
    if total_length == 0:
        return [(int(pt[0]), int(pt[1])) for pt in points]

    targets = np.arange(0, total_length, step)
    resampled: Stroke = []
    seg_idx = 0
    acc_len = 0.0
    for t in targets:
        while seg_idx < len(distances) - 1 and acc_len + distances[seg_idx] < t:
            acc_len += distances[seg_idx]
            seg_idx += 1
        seg_len = distances[seg_idx]
        if seg_len == 0:
            point = points[seg_idx]
        else:
            ratio = (t - acc_len) / seg_len
            point = points[seg_idx] + ratio * (points[seg_idx + 1] - points[seg_idx])
        resampled.append((int(round(point[0])), int(round(point[1]))))
    resampled.append((int(round(points[-1][0])), int(round(points[-1][1]))))
    return resampled


def _chaikin_smooth(points: Stroke, passes: int) -> Stroke:
    if passes <= 0 or len(points) < 3:
        return points
    closed = points[0] == points[-1]
    work = points[:-1] if closed else points
    for _ in range(passes):
        new_pts: Stroke = []
        for i in range(len(work) - 1):
            p0 = work[i]
            p1 = work[i + 1]
            q = (0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1])
            r = (0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1])
            new_pts.extend([(q[0], q[1]), (r[0], r[1])])
        work = new_pts
    smoothed = [(int(round(p[0])), int(round(p[1]))) for p in work]
    if closed and smoothed and smoothed[0] != smoothed[-1]:
        smoothed.append(smoothed[0])
    return smoothed


def _trace_path(
    start_y: int, start_x: int, skeleton: np.ndarray, visited: np.ndarray
) -> Stroke:
    path: Stroke = []
    y, x = start_y, start_x
    rows, cols = skeleton.shape
    while True:
        if visited[y, x]:
            break
        visited[y, x] = True
        path.append((int(x), int(y)))
        found_next = False
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                ny, nx = y + dy, x + dx
                if 0 <= ny < rows and 0 <= nx < cols:
                    if skeleton[ny, nx] and not visited[ny, nx]:
                        y, x = ny, nx
                        found_next = True
                        break
            if found_next:
                break
        if not found_next:
            break
    return path


def _simplify(points: Stroke, epsilon_ratio: float) -> Stroke:
    if len(points) < 3 or epsilon_ratio <= 0:
        return points
    contour = np.array(points, dtype=np.float32).reshape((-1, 1, 2))
    length = cv2.arcLength(contour, closed=False)
    if length <= 0:
        return points
    epsilon = epsilon_ratio * length
    approx = cv2.approxPolyDP(contour, epsilon, closed=False)
    return [(int(pt[0][0]), int(pt[0][1])) for pt in approx]


def _reorder_strokes(strokes: List[Stroke]) -> List[Stroke]:
    if not strokes:
        return []
    ordered: List[Stroke] = []
    remaining = strokes.copy()
    remaining.sort(key=lambda s: (s[0][0] ** 2 + s[0][1] ** 2))
    current = remaining.pop(0)
    ordered.append(current)

    while remaining:
        last_x, last_y = current[-1]
        best_idx = 0
        best_dist = float("inf")
        reverse_needed = False
        for idx, stroke in enumerate(remaining):
            sx, sy = stroke[0]
            dist_start = (sx - last_x) ** 2 + (sy - last_y) ** 2
            ex, ey = stroke[-1]
            dist_end = (ex - last_x) ** 2 + (ey - last_y) ** 2
            if dist_start < best_dist:
                best_idx = idx
                best_dist = dist_start
                reverse_needed = False
            if dist_end < best_dist:
                best_idx = idx
                best_dist = dist_end
                reverse_needed = True
        next_stroke = remaining.pop(best_idx)
        if reverse_needed:
            next_stroke = list(reversed(next_stroke))
        ordered.append(next_stroke)
        current = next_stroke
    return ordered


def extract_strokes(binary_image: np.ndarray, cfg: ContourConfig) -> List[Stroke]:
    # Normalize to 0/1 mask then skeletonize to thin strokes and avoid huge contour payloads.
    mask = (binary_image > 0).astype(np.uint8)
    skeleton = skeletonize(mask).astype(np.uint8)

    visited = np.zeros_like(skeleton, dtype=bool)
    raw_strokes: List[Stroke] = []
    rows, cols = skeleton.shape
    for y in range(rows):
        for x in range(cols):
            if skeleton[y, x] and not visited[y, x]:
                path = _trace_path(y, x, skeleton, visited)
                if len(path) >= max(1, int(cfg.min_contour_length)):
                    raw_strokes.append(path)

    simplified: List[Stroke] = []
    for stroke in raw_strokes:
        clean = _simplify(stroke, cfg.epsilon_ratio)
        resampled = _resample_points(np.array(clean, dtype=np.float32), cfg.resample_step)
        smoothed = _chaikin_smooth(resampled, cfg.smooth_passes)
        if smoothed:
            simplified.append(smoothed)

    return _reorder_strokes(simplified)


def stroke_bounds(strokes: Sequence[Stroke]) -> Tuple[int, int, int, int]:
    min_x = min(point[0] for stroke in strokes for point in stroke)
    min_y = min(point[1] for stroke in strokes for point in stroke)
    max_x = max(point[0] for stroke in strokes for point in stroke)
    max_y = max(point[1] for stroke in strokes for point in stroke)
    return min_x, min_y, max_x, max_y
