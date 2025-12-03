"""
AI生成笔画的二次优化模块
包括线条合并、降噪、平滑等后处理功能
"""
import numpy as np
import cv2
from typing import List, Tuple
from math import hypot, atan2, cos, sin


Point = Tuple[int, int]
Stroke = List[Point]


class StrokeOptimizer:
    """笔画优化器 - 对AI生成的笔画进行后处理"""
    
    def __init__(self):
        self.merge_distance_threshold = 10.0  # 合并距离阈值
        self.merge_angle_threshold = 30.0     # 合并角度阈值(度)
        self.smooth_window = 3                # 平滑窗口大小
        self.rdp_epsilon = 2.0                # RDP简化epsilon
        self.min_stroke_length = 5            # 最小笔画长度
        self.noise_area_threshold = 20        # 噪声面积阈值
    
    def optimize_strokes(self, strokes: List[Stroke], 
                        merge_lines: bool = True,
                        denoise: bool = True,
                        smooth: bool = True,
                        simplify: bool = True) -> List[Stroke]:
        """
        优化笔画集合
        
        Args:
            strokes: 输入笔画列表
            merge_lines: 是否合并相近线条
            denoise: 是否降噪
            smooth: 是否平滑
            simplify: 是否简化
        
        Returns:
            优化后的笔画列表
        """
        if not strokes:
            return []
        
        result_strokes = strokes.copy()
        
        # 1. 降噪 - 移除噪声笔画
        if denoise:
            result_strokes = self._denoise_strokes(result_strokes)
        
        # 2. 平滑处理
        if smooth:
            result_strokes = self._smooth_strokes(result_strokes)
        
        # 3. 简化笔画
        if simplify:
            result_strokes = self._simplify_strokes(result_strokes)
        
        # 4. 合并相近线条
        if merge_lines:
            result_strokes = self._merge_nearby_strokes(result_strokes)
        
        # 5. 过滤过短笔画
        result_strokes = [s for s in result_strokes if len(s) >= self.min_stroke_length]
        
        return result_strokes
    
    def _denoise_strokes(self, strokes: List[Stroke]) -> List[Stroke]:
        """
        降噪处理 - 移除孤立的噪声笔画
        基于笔画面积和长度判断是否为噪声
        """
        cleaned_strokes = []
        
        for stroke in strokes:
            if len(stroke) < 3:
                continue
            
            # 计算笔画的凸包面积
            points_array = np.array(stroke, dtype=np.int32)
            hull = cv2.convexHull(points_array)
            area = cv2.contourArea(hull)
            
            # 计算笔画总长度
            total_length = 0
            for i in range(len(stroke) - 1):
                x1, y1 = stroke[i]
                x2, y2 = stroke[i + 1]
                total_length += hypot(x2 - x1, y2 - y1)
            
            # 如果面积太小且长度太短,认为是噪声
            if area < self.noise_area_threshold and total_length < self.min_stroke_length * 2:
                continue
            
            cleaned_strokes.append(stroke)
        
        return cleaned_strokes
    
    def _smooth_strokes(self, strokes: List[Stroke]) -> List[Stroke]:
        """
        平滑处理 - 使用移动平均法平滑笔画
        """
        smoothed_strokes = []
        
        for stroke in strokes:
            if len(stroke) < self.smooth_window:
                smoothed_strokes.append(stroke)
                continue
            
            smoothed = []
            half_window = self.smooth_window // 2
            
            for i in range(len(stroke)):
                # 计算窗口范围
                start = max(0, i - half_window)
                end = min(len(stroke), i + half_window + 1)
                
                # 计算平均值
                window_points = stroke[start:end]
                avg_x = sum(p[0] for p in window_points) / len(window_points)
                avg_y = sum(p[1] for p in window_points) / len(window_points)
                
                smoothed.append((int(avg_x), int(avg_y)))
            
            smoothed_strokes.append(smoothed)
        
        return smoothed_strokes
    
    def _simplify_strokes(self, strokes: List[Stroke]) -> List[Stroke]:
        """
        简化笔画 - 使用Ramer-Douglas-Peucker算法
        """
        simplified_strokes = []
        
        for stroke in strokes:
            if len(stroke) < 3:
                simplified_strokes.append(stroke)
                continue
            
            # 转换为numpy数组
            points = np.array(stroke, dtype=np.int32).reshape((-1, 1, 2))
            
            # 使用OpenCV的approxPolyDP简化
            simplified = cv2.approxPolyDP(points, self.rdp_epsilon, False)
            
            # 转换回列表格式
            simplified_stroke = [(int(p[0][0]), int(p[0][1])) for p in simplified]
            
            if len(simplified_stroke) >= 2:
                simplified_strokes.append(simplified_stroke)
        
        return simplified_strokes
    
    def _merge_nearby_strokes(self, strokes: List[Stroke]) -> List[Stroke]:
        """
        合并相近的笔画
        如果两个笔画的端点距离很近且方向相似,则合并它们
        """
        if len(strokes) <= 1:
            return strokes
        
        merged = []
        used = set()
        
        for i in range(len(strokes)):
            if i in used:
                continue
            
            current_stroke = strokes[i].copy()
            used.add(i)
            
            # 尝试合并其他笔画
            merged_any = True
            while merged_any:
                merged_any = False
                
                for j in range(len(strokes)):
                    if j in used:
                        continue
                    
                    candidate = strokes[j]
                    
                    # 尝试四种连接方式
                    merge_result = self._try_merge_two_strokes(current_stroke, candidate)
                    
                    if merge_result is not None:
                        current_stroke = merge_result
                        used.add(j)
                        merged_any = True
                        break
            
            merged.append(current_stroke)
        
        return merged
    
    def _try_merge_two_strokes(self, stroke1: Stroke, stroke2: Stroke) -> Stroke:
        """
        尝试合并两个笔画
        检查四种可能的连接方式
        """
        s1_start, s1_end = stroke1[0], stroke1[-1]
        s2_start, s2_end = stroke2[0], stroke2[-1]
        
        # 计算四种连接方式的距离和角度
        connections = [
            (s1_end, s2_start, False, False),  # stroke1末端 -> stroke2起点
            (s1_end, s2_end, False, True),     # stroke1末端 -> stroke2末端(需反转stroke2)
            (s1_start, s2_start, True, False), # stroke1起点 -> stroke2起点(需反转stroke1)
            (s1_start, s2_end, True, True),    # stroke1起点 -> stroke2末端(都反转)
        ]
        
        best_connection = None
        min_distance = self.merge_distance_threshold
        
        for p1, p2, reverse1, reverse2 in connections:
            dist = hypot(p2[0] - p1[0], p2[1] - p1[1])
            
            if dist < min_distance:
                # 检查角度是否匹配
                if self._check_merge_angle(stroke1, stroke2, reverse1, reverse2):
                    min_distance = dist
                    best_connection = (reverse1, reverse2)
        
        if best_connection is None:
            return None
        
        reverse1, reverse2 = best_connection
        
        # 执行合并
        result = stroke1.copy()
        if reverse1:
            result.reverse()
        
        candidate = stroke2.copy()
        if reverse2:
            candidate.reverse()
        
        result.extend(candidate)
        
        return result
    
    def _check_merge_angle(self, stroke1: Stroke, stroke2: Stroke, 
                          reverse1: bool, reverse2: bool) -> bool:
        """
        检查两个笔画合并时的角度是否合适
        """
        # 获取stroke1末端的方向
        s1 = stroke1.copy()
        if reverse1:
            s1.reverse()
        
        if len(s1) < 2:
            return True
        
        # 计算stroke1末端方向向量
        dx1 = s1[-1][0] - s1[-2][0]
        dy1 = s1[-1][1] - s1[-2][1]
        angle1 = atan2(dy1, dx1)
        
        # 获取stroke2起点的方向
        s2 = stroke2.copy()
        if reverse2:
            s2.reverse()
        
        if len(s2) < 2:
            return True
        
        # 计算stroke2起点方向向量
        dx2 = s2[1][0] - s2[0][0]
        dy2 = s2[1][1] - s2[0][1]
        angle2 = atan2(dy2, dx2)
        
        # 计算角度差
        angle_diff = abs(angle1 - angle2)
        if angle_diff > np.pi:
            angle_diff = 2 * np.pi - angle_diff
        
        # 转换为度数
        angle_diff_deg = np.degrees(angle_diff)
        
        return angle_diff_deg < self.merge_angle_threshold


def optimize_ai_strokes(strokes: List[Stroke], 
                       merge_distance: float = 10.0,
                       merge_angle: float = 30.0,
                       smooth_window: int = 3,
                       rdp_epsilon: float = 2.0,
                       min_length: int = 5,
                       noise_threshold: int = 20,
                       enable_merge: bool = True,
                       enable_denoise: bool = True,
                       enable_smooth: bool = True,
                       enable_simplify: bool = True) -> List[Stroke]:
    """
    优化AI生成的笔画 - 便捷函数
    
    Args:
        strokes: 输入笔画列表
        merge_distance: 合并距离阈值
        merge_angle: 合并角度阈值(度)
        smooth_window: 平滑窗口大小
        rdp_epsilon: RDP简化epsilon
        min_length: 最小笔画长度
        noise_threshold: 噪声面积阈值
        enable_merge: 是否启用线条合并
        enable_denoise: 是否启用降噪
        enable_smooth: 是否启用平滑
        enable_simplify: 是否启用简化
    
    Returns:
        优化后的笔画列表
    """
    optimizer = StrokeOptimizer()
    optimizer.merge_distance_threshold = merge_distance
    optimizer.merge_angle_threshold = merge_angle
    optimizer.smooth_window = smooth_window
    optimizer.rdp_epsilon = rdp_epsilon
    optimizer.min_stroke_length = min_length
    optimizer.noise_area_threshold = noise_threshold
    
    return optimizer.optimize_strokes(
        strokes,
        merge_lines=enable_merge,
        denoise=enable_denoise,
        smooth=enable_smooth,
        simplify=enable_simplify
    )