"""
GUI绘画引擎模块
"""
import time
import threading
import win32gui
import win32con
from math import hypot, ceil
from typing import List, Optional, Callable

from core.drawer import move_cursor_relative, press_left, release_left
from .data_types import DrawingStroke


class VRChatDrawerPlanar:
    """VRChat平面绘画器"""
    
    def __init__(self, vectorizer_ref):
        self.drawing_active = False
        self.paused = False
        self.drawing_thread: Optional[threading.Thread] = None
        self.current_strokes: List[DrawingStroke] = []
        self.vectorizer = vectorizer_ref
        self.current_stroke_index = 0
        self.progress_callback: Optional[Callable] = None

        # 平面映射参数
        self.sensitivity = 1.2
        self.point_delay = 0.031  # 默认31ms
        self.lift_pen_speed = 1000.0  # 默认1000%
        self.start_delay = 1.0  # 默认1秒
        self.optimize_path = True
        self.turbo_mode = False

        # 平面状态变量
        self.current_x_px: float = 0.0
        self.current_y_px: float = 0.0
        self.error_x: float = 0.0
        self.error_y: float = 0.0

    def set_strokes(self, strokes: List[DrawingStroke]):
        """设置要绘制的笔画"""
        self.current_strokes = self._optimize_stroke_order(strokes) if self.optimize_path else strokes
        self.current_stroke_index = 0
    
    def _optimize_stroke_order(self, strokes: List[DrawingStroke]) -> List[DrawingStroke]:
        """使用贪心算法优化笔画顺序，减少提笔移动距离"""
        if len(strokes) <= 1:
            return strokes
        
        optimized = []
        remaining = strokes.copy()
        
        # 从左上角开始
        remaining.sort(key=lambda s: hypot(s.points[0].x, s.points[0].y))
        current = remaining.pop(0)
        optimized.append(current)
        
        while remaining:
            last_point = current.points[-1]
            
            # 找到距离最近的下一个笔画
            min_dist = float('inf')
            best_idx = 0
            reverse = False
            
            for i, stroke in enumerate(remaining):
                # 检查起点距离
                dist_start = hypot(
                    stroke.points[0].x - last_point.x,
                    stroke.points[0].y - last_point.y
                )
                if dist_start < min_dist:
                    min_dist = dist_start
                    best_idx = i
                    reverse = False
                
                # 检查终点距离
                dist_end = hypot(
                    stroke.points[-1].x - last_point.x,
                    stroke.points[-1].y - last_point.y
                )
                if dist_end < min_dist:
                    min_dist = dist_end
                    best_idx = i
                    reverse = True
            
            next_stroke = remaining.pop(best_idx)
            if reverse:
                next_stroke.points.reverse()
            
            optimized.append(next_stroke)
            current = next_stroke
        
        return optimized

    def focus_vrchat_window(self) -> bool:
        """聚焦VRChat窗口"""
        hwnd = win32gui.FindWindow(None, "VRChat")
        if hwnd:
            try:
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(0.5)
                return win32gui.GetForegroundWindow() == hwnd
            except Exception as e:
                print(f"聚焦窗口失败: {e}")
                return False
        return False

    def start_drawing(self):
        """开始绘画"""
        if self.drawing_active:
            return
        if not self.current_strokes:
            return
        if not hasattr(self.vectorizer, 'image_width') or self.vectorizer.image_width == 0:
            return

        if not self.focus_vrchat_window():
            return

        self.drawing_active = True
        self.drawing_thread = threading.Thread(target=self._draw_thread, daemon=True)
        self.drawing_thread.start()

    def pause_drawing(self):
        """暂停绘画"""
        if self.drawing_active and not self.paused:
            self.paused = True
            print("绘画已暂停")
    
    def resume_drawing(self):
        """恢复绘画"""
        if self.drawing_active and self.paused:
            self.paused = False
            print("绘画已恢复")
    
    def stop_drawing(self):
        """停止绘画"""
        if self.drawing_active:
            print("正在停止绘画...")
            self.drawing_active = False
            self.paused = False
            if self.drawing_thread and self.drawing_thread.is_alive():
                self.drawing_thread.join(timeout=2.0)
            try:
                release_left()
                print("绘画已停止。")
            except Exception as e:
                print(f"停止时清理鼠标状态出错: {e}")

    def _move_to_target_pixel(self, target_x: float, target_y: float, is_pen_up: bool):
        """移动到目标像素位置"""
        if not self.drawing_active:
            return
            
        delta_px_x = target_x - self.current_x_px
        delta_px_y = target_y - self.current_y_px
        
        if abs(delta_px_x) < 1e-5 and abs(delta_px_y) < 1e-5:
            return
            
        ideal_dx_float = delta_px_x * self.sensitivity
        ideal_dy_float = delta_px_y * self.sensitivity
        
        if is_pen_up:
            if self.lift_pen_speed >= 100.0:
                num_steps = 1
            else:
                total_mouse_dist = hypot(ideal_dx_float, ideal_dy_float)
                max_pixels_per_step = 5 + (self.lift_pen_speed / 100.0) * 145
                num_steps = max(1, int(ceil(total_mouse_dist / max_pixels_per_step)))
        else:
            num_steps = 1
            
        dx_per_step = ideal_dx_float / num_steps
        dy_per_step = ideal_dy_float / num_steps
        
        for _ in range(num_steps):
            if not self.drawing_active:
                break
                
            total_dx_to_move = dx_per_step + self.error_x
            total_dy_to_move = dy_per_step + self.error_y
            move_dx = int(round(total_dx_to_move))
            move_dy = int(round(total_dy_to_move))
            self.error_x = total_dx_to_move - move_dx
            self.error_y = total_dy_to_move - move_dy
            
            if move_dx != 0 or move_dy != 0:
                move_cursor_relative(move_dx, move_dy)
            
            delay = 0.005 if is_pen_up else self.point_delay
            time.sleep(delay)
            
        self.current_x_px, self.current_y_px = target_x, target_y

    def _draw_thread(self):
        """绘画线程主函数"""
        try:
            delay_seconds = max(0, self.start_delay)
            print(f"绘图线程启动... {delay_seconds:.1f}秒后开始，请将VRChat画笔对准【画布中心】！")
            time.sleep(delay_seconds)
            if not self.drawing_active:
                return

            release_left()
            self.current_x_px = self.vectorizer.image_width / 2.0

            all_points = [p for s in self.current_strokes for p in s.points if s.points]
            if all_points:
                min_y = min(p.y for p in all_points)
                max_y = max(p.y for p in all_points)
                self.current_y_px = (min_y + max_y) / 2.0
            else:
                self.current_y_px = self.vectorizer.image_height / 2.0

            self.error_x, self.error_y = 0.0, 0.0

            total_strokes = len(self.current_strokes)
            for stroke_idx in range(self.current_stroke_index, total_strokes):
                # 检查暂停状态
                while self.paused and self.drawing_active:
                    time.sleep(0.1)
                
                if not self.drawing_active:
                    break
                
                stroke = self.current_strokes[stroke_idx]
                if not stroke.points:
                    continue
                
                self.current_stroke_index = stroke_idx
                
                # 更新进度
                if self.progress_callback:
                    progress = (stroke_idx / total_strokes) * 100
                    self.progress_callback(progress, stroke_idx + 1, total_strokes)
                
                if not self.turbo_mode:
                    print(f"正在处理笔划 {stroke_idx + 1}/{total_strokes}...")
                
                release_left()
                time.sleep(0.02)
                    
                target_point = stroke.points[0]
                self._move_to_target_pixel(target_point.x, target_point.y, is_pen_up=True)
                
                # 再次检查暂停
                while self.paused and self.drawing_active:
                    time.sleep(0.1)
                
                if not self.drawing_active:
                    break

                time.sleep(0.05)

                if not self.drawing_active:
                    break

                press_left()
                time.sleep(0.02)

                for point in stroke.points[1:]:
                    # 检查暂停
                    while self.paused and self.drawing_active:
                        time.sleep(0.1)
                    
                    if not self.drawing_active:
                        break
                    self._move_to_target_pixel(point.x, point.y, is_pen_up=False)
                
                if not self.drawing_active:
                    break
                release_left()
                time.sleep(0.02)

            if self.drawing_active:
                print("所有笔划绘制完毕。")
                if self.progress_callback:
                    self.progress_callback(100, total_strokes, total_strokes)

        except Exception as e:
            import traceback
            print(f"绘图过程中出现严重错误: {e}")
            traceback.print_exc()
        finally:
            self.drawing_active = False
            self.paused = False
            try:
                release_left()
                print("绘图线程结束。")
            except Exception as e:
                print(f"线程结束时释放鼠标按键出错: {e}")