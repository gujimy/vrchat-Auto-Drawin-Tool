"""
GUI图像矢量化模块
"""
import cv2
import numpy as np
from typing import List, Optional
from skimage.morphology import skeletonize

from .data_types import DrawingPoint, DrawingStroke


class ImageVectorizer:
    """图像矢量化器"""
    
    def __init__(self):
        self.binary_threshold = 128
        self.simplify_epsilon = 1.5
        self.min_stroke_length = 5
        self.image_height = 0
        self.image_width = 0
        
        # AI模型配置
        self.use_ai_model = False
        self.ai_model_type = "image-to-line"
        self.ai_extractor = None
        self.ai_enhance = True
        self.ai_binary_threshold = 200
        self.ai_min_length = 5
        self.ai_load_size = 512
        self.ai_clahe_clip = -1
        
        # AI笔画优化参数
        self.ai_optimize = False
        self.optimize_merge_distance = 10.0
        self.optimize_merge_angle = 30.0
        self.optimize_smooth_window = 3
        self.optimize_rdp_epsilon = 2.0
        self.optimize_min_length = 5
        self.optimize_noise_threshold = 20
        self.optimize_enable_merge = True
        self.optimize_enable_denoise = True
        self.optimize_enable_smooth = True
        self.optimize_enable_simplify = True
        
        # 进度回调函数
        self.progress_callback = None

    def _trace_path(
        self, 
        y_start: int, 
        x_start: int, 
        skeleton: np.ndarray, 
        visited_mask: np.ndarray
    ) -> List[DrawingPoint]:
        """追踪骨架路径"""
        path_points = []
        rows, cols = skeleton.shape
        current_y, current_x = y_start, x_start
        
        while True:
            if visited_mask[current_y, current_x]:
                break
            visited_mask[current_y, current_x] = True
            path_points.append(DrawingPoint(x=float(current_x), y=float(current_y)))
            
            found_next = False
            for dy in [-1, 0, 1]:
                for dx in [-1, 0, 1]:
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

    def _update_progress(self, stage: str, progress: float):
        """更新处理进度"""
        if self.progress_callback:
            self.progress_callback(stage, progress)
    
    def process_image(self, image_path: str) -> Optional[List[DrawingStroke]]:
        """处理图像并提取笔画"""
        try:
            self._update_progress("读取图像", 0)
            # 读取图像
            image = None
            try:
                file_bytes = np.fromfile(image_path, dtype=np.uint8)
                image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            except Exception:
                image = None
                
            if image is None:
                print(f"错误: 无法读取图片路径 '{image_path}'")
                return None

            self.image_height, self.image_width = image.shape[:2]
            self._update_progress("图像加载完成", 10)
            
            # 优先使用AI模型
            if self.use_ai_model and self.ai_extractor:
                try:
                    self._update_progress("AI模型初始化", 15)
                    print(f"使用AI模型: {self.ai_model_type}")
                    print(f"图像尺寸: {image.shape}")
                    
                    self._update_progress("AI模型处理中", 30)
                    # 使用UI中设置的AI参数
                    optimize_params = {
                        'merge_distance': self.optimize_merge_distance,
                        'merge_angle': self.optimize_merge_angle,
                        'smooth_window': self.optimize_smooth_window,
                        'rdp_epsilon': self.optimize_rdp_epsilon,
                        'min_length': self.optimize_min_length,
                        'noise_threshold': self.optimize_noise_threshold,
                        'enable_merge': self.optimize_enable_merge,
                        'enable_denoise': self.optimize_enable_denoise,
                        'enable_smooth': self.optimize_enable_smooth,
                        'enable_simplify': self.optimize_enable_simplify
                    }
                    
                    strokes_data = self.ai_extractor.process_to_strokes(
                        image,
                        enhance=self.ai_enhance,
                        min_length=self.ai_min_length,
                        binary_threshold=self.ai_binary_threshold,
                        optimize=self.ai_optimize,
                        optimize_params=optimize_params
                    )
                    if self.ai_optimize:
                        self._update_progress("AI模型处理完成(含优化)", 60)
                    else:
                        self._update_progress("AI模型处理完成", 60)
                    print(f"AI模型提取到 {len(strokes_data)} 个笔画")
                    
                    self._update_progress("转换笔画数据", 70)
                    # 转换为DrawingStroke格式
                    result_strokes = []
                    for stroke in strokes_data:
                        points = [DrawingPoint(x=float(x), y=float(y)) for x, y in stroke]
                        if len(points) >= self.min_stroke_length:
                            result_strokes.append(DrawingStroke(points=points))
                    
                    print(f"AI模型过滤后剩余 {len(result_strokes)} 个笔画")
                    
                    if result_strokes:
                        self._update_progress("处理完成", 100)
                        return result_strokes
                    else:
                        print("AI模型未生成笔画，回退到传统方法")
                        
                except Exception as e:
                    print(f"AI模型错误: {e}")
                    import traceback
                    traceback.print_exc()
                    print("回退到传统方法")
            
            # 使用传统方法
            self._update_progress("图像灰度化", 20)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

            self._update_progress("图像二值化", 30)
            _, binary_image = cv2.threshold(
                gray, self.binary_threshold, 255, cv2.THRESH_BINARY_INV
            )
            binary_image[binary_image == 255] = 1
            self._update_progress("骨架提取", 40)
            skeleton = skeletonize(binary_image)
            skeleton = skeleton.astype(np.uint8) * 255

            visited_mask = np.zeros_like(skeleton, dtype=bool)
            raw_strokes = []
            rows, cols = skeleton.shape
            
            self._update_progress("追踪路径", 50)
            total_pixels = rows * cols
            processed_pixels = 0
            last_progress = 50
            
            for y in range(rows):
                for x in range(cols):
                    if skeleton[y, x] > 0 and not visited_mask[y, x]:
                        path_points = self._trace_path(y, x, skeleton, visited_mask)
                        if len(path_points) >= self.min_stroke_length:
                            raw_strokes.append(DrawingStroke(points=path_points))
                    
                    processed_pixels += 1
                    current_progress = 50 + int((processed_pixels / total_pixels) * 20)
                    if current_progress > last_progress:
                        self._update_progress(f"追踪路径 ({processed_pixels}/{total_pixels})", current_progress)
                        last_progress = current_progress

            if not raw_strokes:
                return []

            self._update_progress("简化笔画", 70)
            # 简化笔画
            simplified_strokes = []
            for i, stroke in enumerate(raw_strokes):
                contour = (
                    np.array([[p.x, p.y] for p in stroke.points])
                    .reshape((-1, 1, 2))
                    .astype(np.int32)
                )
                simplified_contour = cv2.approxPolyDP(
                    contour, self.simplify_epsilon, False
                )
                simplified_points = [
                    DrawingPoint(float(p[0][0]), float(p[0][1])) 
                    for p in simplified_contour
                ]
                if len(simplified_points) > 1:
                    simplified_strokes.append(DrawingStroke(points=simplified_points))
                
                if (i + 1) % 100 == 0:
                    progress = 70 + int((i + 1) / len(raw_strokes) * 15)
                    self._update_progress(f"简化笔画 ({i+1}/{len(raw_strokes)})", progress)

            if not simplified_strokes:
                return []

            self._update_progress("排序笔画", 85)
            # 排序笔画
            from math import hypot
            sorted_strokes = []
            remaining_strokes = simplified_strokes.copy()
            remaining_strokes.sort(key=lambda s: hypot(s.points[0].x, s.points[0].y))
            current_stroke = remaining_strokes.pop(0)
            sorted_strokes.append(current_stroke)

            while remaining_strokes:
                last_point = current_stroke.points[-1]
                best_next_idx, min_dist, reverse_needed = -1, float('inf'), False

                for i, s in enumerate(remaining_strokes):
                    dist_to_start = hypot(
                        s.points[0].x - last_point.x, 
                        s.points[0].y - last_point.y
                    )
                    if dist_to_start < min_dist:
                        min_dist = dist_to_start
                        best_next_idx = i
                        reverse_needed = False

                    dist_to_end = hypot(
                        s.points[-1].x - last_point.x, 
                        s.points[-1].y - last_point.y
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
                
                if len(sorted_strokes) % 50 == 0:
                    progress = 85 + int(len(sorted_strokes) / len(simplified_strokes) * 14)
                    self._update_progress(f"排序笔画 ({len(sorted_strokes)}/{len(simplified_strokes)})", progress)

            self._update_progress("处理完成", 100)
            return sorted_strokes
            
        except Exception as e:
            import traceback
            print(f"图像处理失败: {e}")
            traceback.print_exc()
            return None