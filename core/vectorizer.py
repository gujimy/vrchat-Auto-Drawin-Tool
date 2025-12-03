from dataclasses import dataclass, field
from math import hypot
from typing import List, Optional

import cv2
import numpy as np
from skimage.morphology import skeletonize


@dataclass
class DrawingPoint:
    x: float
    y: float


@dataclass
class DrawingStroke:
    points: List[DrawingPoint] = field(default_factory=list)


class ImageVectorizer:
    def __init__(self) -> None:
        self.binary_threshold = 128
        self.simplify_epsilon = 1.5
        self.min_stroke_length = 5
        self.image_height = 0
        self.image_width = 0

    def _trace_path(
        self, y_start: int, x_start: int, skeleton: np.ndarray, visited_mask: np.ndarray
    ) -> List[DrawingPoint]:
        path_points: List[DrawingPoint] = []
        rows, cols = skeleton.shape
        current_y, current_x = y_start, x_start
        while True:
            if visited_mask[current_y, current_x]:
                break
            visited_mask[current_y, current_x] = True
            path_points.append(DrawingPoint(x=float(current_x), y=float(current_y)))
            found_next = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    next_y, next_x = current_y + dy, current_x + dx
                    if 0 <= next_y < rows and 0 <= next_x < cols:
                        if skeleton[next_y, next_x] > 0 and not visited_mask[next_y, next_x]:
                            current_y, current_x = next_y, next_x
                            found_next = True
                            break
                if found_next:
                    break
            if not found_next:
                break
        return path_points

    def process_array(self, gray_image: np.ndarray) -> Optional[List[DrawingStroke]]:
        try:
            if gray_image is None:
                return None
            if len(gray_image.shape) > 2:
                gray_image = cv2.cvtColor(gray_image, cv2.COLOR_BGR2GRAY)

            self.image_height, self.image_width = gray_image.shape[:2]

            _, binary_image = cv2.threshold(
                gray_image, self.binary_threshold, 255, cv2.THRESH_BINARY_INV
            )
            binary_image[binary_image == 255] = 1
            skeleton = skeletonize(binary_image)
            skeleton = skeleton.astype(np.uint8) * 255

            visited_mask = np.zeros_like(skeleton, dtype=bool)
            raw_strokes: List[DrawingStroke] = []
            rows, cols = skeleton.shape
            for y in range(rows):
                for x in range(cols):
                    if skeleton[y, x] > 0 and not visited_mask[y, x]:
                        path_points = self._trace_path(y, x, skeleton, visited_mask)
                        if len(path_points) >= self.min_stroke_length:
                            raw_strokes.append(DrawingStroke(points=path_points))

            if not raw_strokes:
                return []

            simplified_strokes: List[DrawingStroke] = []
            for stroke in raw_strokes:
                contour = (
                    np.array([[p.x, p.y] for p in stroke.points])
                    .reshape((-1, 1, 2))
                    .astype(np.int32)
                )
                simplified_contour = cv2.approxPolyDP(contour, self.simplify_epsilon, False)
                simplified_points = [
                    DrawingPoint(float(p[0][0]), float(p[0][1])) for p in simplified_contour
                ]
                if len(simplified_points) > 1:
                    simplified_strokes.append(DrawingStroke(points=simplified_points))

            if not simplified_strokes:
                return []

            sorted_strokes: List[DrawingStroke] = []
            remaining_strokes = simplified_strokes.copy()
            remaining_strokes.sort(key=lambda s: hypot(s.points[0].x, s.points[0].y))
            current_stroke = remaining_strokes.pop(0)
            sorted_strokes.append(current_stroke)

            while remaining_strokes:
                last_point = current_stroke.points[-1]
                best_next_idx, min_dist, reverse_needed = -1, float("inf"), False

                for i, s in enumerate(remaining_strokes):
                    dist_to_start = hypot(
                        s.points[0].x - last_point.x, s.points[0].y - last_point.y
                    )
                    if dist_to_start < min_dist:
                        min_dist = dist_to_start
                        best_next_idx = i
                        reverse_needed = False

                    dist_to_end = hypot(
                        s.points[-1].x - last_point.x, s.points[-1].y - last_point.y
                    )
                    if dist_to_end < min_dist:
                        min_dist = dist_to_end
                        best_next_idx = i
                        reverse_needed = True

                next_stroke = remaining_strokes.pop(best_next_idx)
                if reverse_needed:
                    next_stroke.points.reverse()

                sorted_strokes.append(next_stroke)
                current_stroke = next_stroke

            return sorted_strokes
        except Exception:
            return None

    def process_image(self, image_path: str) -> Optional[List[DrawingStroke]]:
        image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        return self.process_array(image)
