"""
GUI主窗口模块
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, TclError
import os
import copy
import threading
from math import hypot
from typing import List, Optional

import keyboard

from .data_types import DrawingPoint, DrawingStroke
from .vectorizer import ImageVectorizer
from .drawer import VRChatDrawerPlanar


class DrawingToolGUI:
    """绘画工具GUI主窗口"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("VRChat 画图工具")
        self.root.geometry("1100x900")
        self.vectorizer = ImageVectorizer()
        self.drawer = VRChatDrawerPlanar(self.vectorizer)
        self.current_image_path: Optional[str] = None
        self.original_strokes: List[DrawingStroke] = []
        self.setup_ui()
        self.setup_hotkeys()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # 初始化时检查AI模型状态
        self.root.after(100, self.toggle_ai_model)

    def _create_param_entry(self, parent, label_text, tk_var, from_, to, digits=1):
        """创建参数输入控件（标签+滑块+输入框）"""
        frame = ttk.Frame(parent)
        ttk.Label(frame, text=label_text, width=15).pack(side='left', anchor='w')
        entry = ttk.Entry(frame, width=8, textvariable=tk_var)
        entry.pack(side='right', padx=(5, 0))
        scale = ttk.Scale(frame, from_=from_, to=to, variable=tk_var, orient='horizontal')
        scale.pack(side='right', fill='x', expand=True)
        format_str = f"{{:.{digits}f}}" if digits > 0 else "{:.0f}"

        def update_from_scale(value):
            try:
                tk_var.set(format_str.format(float(value)))
            except (ValueError, TclError):
                pass

        def finalize_entry(*_args):
            try:
                val = float(tk_var.get())
                val = max(from_, min(to, val))
                tk_var.set(format_str.format(val))
            except (ValueError, TclError):
                try:
                    tk_var.set(format_str.format(scale.get()))
                except (ValueError, TclError):
                    tk_var.set(format_str.format(from_))

        scale.config(command=update_from_scale)
        entry.bind("<FocusOut>", finalize_entry)
        entry.bind("<Return>", finalize_entry)
        frame.pack(fill='x', pady=2)
        return frame

    def update_status(self, text: str):
        """更新状态栏"""
        self.status_label.config(text=f"状态: {text}")

    def on_closing(self):
        """关闭窗口处理"""
        if self.drawer.drawing_active:
            if messagebox.askokcancel("退出", "绘画正在进行中，确定要退出吗？"):
                self.stop_drawing()
                self.root.destroy()
        else:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass
            self.root.destroy()

    def show_about_dialog(self):
        """显示关于对话框"""
        about_window = tk.Toplevel(self.root)
        about_window.title("关于")
        about_window.geometry("450x450")
        about_window.resizable(False, False)
        
        # 使窗口居中
        about_window.transient(self.root)
        about_window.grab_set()
        
        # 内容
        content_frame = ttk.Frame(about_window, padding=20)
        content_frame.pack(fill='both', expand=True)
        
        ttk.Label(content_frame, text="VRChat 画图工具", font=('', 14, 'bold')).pack(pady=(0, 10))
        
        ttk.Label(content_frame, text="基于 Win32 SendInput 相对移动进行绘画",
                 wraplength=350, justify='center').pack(pady=5)
        
        ttk.Separator(content_frame, orient='horizontal').pack(fill='x', pady=10)
        
        ttk.Label(content_frame, text="⚠️ 使用说明", font=('', 10, 'bold')).pack(pady=5)
        ttk.Label(content_frame, text="仅供技术交流，请勿用于禁止使用脚本的世界",
                 wraplength=350, justify='center', foreground='red').pack(pady=5)
        
        ttk.Separator(content_frame, orient='horizontal').pack(fill='x', pady=10)
        
        ttk.Label(content_frame, text="作者信息", font=('', 10, 'bold')).pack(pady=5)
        ttk.Label(content_frame, text="laomo重构 | 原始代码: 椰子梨梨花",
                 wraplength=350, justify='center').pack(pady=5)
        
        # 关闭按钮
        ttk.Button(content_frame, text="关闭", command=about_window.destroy).pack(pady=(15, 0))
    
    def setup_ui(self):
        """设置UI界面"""
        # 创建菜单栏
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self.show_about_dialog)
        
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill='both', expand=True)

        control_panel = ttk.Frame(main_frame, padding="10")
        control_panel.pack(side='left', fill='y', anchor='n', expand=False, ipadx=5)

        # 1. 文件选择区域
        file_frame = ttk.LabelFrame(control_panel, text="1. 选择图片", padding=10)
        file_frame.pack(fill='x', pady=5)
        ttk.Button(file_frame, text="打开图片文件", command=self.load_image).pack(fill='x')
        self.file_label = ttk.Label(file_frame, text="尚未选择文件", wraplength=200)
        self.file_label.pack(pady=5)

        # 2. 图像处理区域
        proc_frame = ttk.LabelFrame(control_panel, text="2. 图像处理", padding=10)
        proc_frame.pack(fill='x', pady=5)
        
        # AI模型选择
        ai_frame = ttk.Frame(proc_frame)
        ai_frame.pack(fill='x', pady=5)
        self.use_ai_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ai_frame, text="使用AI模型", variable=self.use_ai_var, command=self.toggle_ai_model).pack(side='left')
        self.ai_model_combo = ttk.Combobox(ai_frame, state='readonly', width=15)
        self.ai_model_combo['values'] = ('image-to-line', 'anime2sketch', 'anime2sketch_improved')
        self.ai_model_combo.set('image-to-line')
        self.ai_model_combo.pack(side='left', padx=5)
        self.ai_model_combo.bind('<<ComboboxSelected>>', lambda e: self.update_ai_params_visibility())
        
        # AI模型参数容器
        self.ai_params_frame = ttk.LabelFrame(proc_frame, text="AI模型参数", padding=5)
        self.ai_params_frame.pack(fill='x', pady=5)
        
        # Image-to-Line专用参数
        self.image_to_line_frame = ttk.Frame(self.ai_params_frame)
        self.ai_enhance_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.image_to_line_frame, text="增强线稿", variable=self.ai_enhance_var).pack(anchor='w', pady=2)
        
        # Anime2Sketch专用参数
        self.anime2sketch_frame = ttk.Frame(self.ai_params_frame)
        self.ai_load_size_var = tk.DoubleVar(value=512)
        self._create_param_entry(self.anime2sketch_frame, "处理尺寸:", self.ai_load_size_var, 256, 1024, 0)
        
        self.ai_clahe_var = tk.DoubleVar(value=-1)
        self._create_param_entry(self.anime2sketch_frame, "对比度增强:", self.ai_clahe_var, -1, 10, 1)
        
        # 通用参数
        self.ai_common_frame = ttk.Frame(self.ai_params_frame)
        self.ai_threshold_var = tk.DoubleVar(value=200)
        self._create_param_entry(self.ai_common_frame, "二值化阈值:", self.ai_threshold_var, 100, 250, 0)
        
        self.ai_min_length_var = tk.DoubleVar(value=5)
        self._create_param_entry(self.ai_common_frame, "最小笔画长度:", self.ai_min_length_var, 1, 50, 0)
        self.ai_common_frame.pack(fill='x')
        
        # AI笔画二次优化选项
        self.ai_optimize_frame = ttk.LabelFrame(self.ai_params_frame, text="笔画二次优化", padding=5)
        self.ai_optimize_frame.pack(fill='x', pady=5)
        
        self.ai_optimize_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(self.ai_optimize_frame, text="启用二次优化", variable=self.ai_optimize_var,
                       command=self.toggle_optimize_params).pack(anchor='w', pady=2)
        
        # 优化详细参数(默认折叠)
        self.optimize_detail_frame = ttk.Frame(self.ai_optimize_frame)
        
        # 优化功能开关
        optimize_switches_frame = ttk.Frame(self.optimize_detail_frame)
        optimize_switches_frame.pack(fill='x', pady=2)
        self.optimize_merge_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(optimize_switches_frame, text="合并线条", variable=self.optimize_merge_var).pack(side='left')
        self.optimize_denoise_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(optimize_switches_frame, text="降噪", variable=self.optimize_denoise_var).pack(side='left')
        self.optimize_smooth_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(optimize_switches_frame, text="平滑", variable=self.optimize_smooth_var).pack(side='left')
        self.optimize_simplify_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(optimize_switches_frame, text="简化", variable=self.optimize_simplify_var).pack(side='left')
        
        # 优化参数
        self.optimize_merge_dist_var = tk.DoubleVar(value=10.0)
        self._create_param_entry(self.optimize_detail_frame, "合并距离:", self.optimize_merge_dist_var, 1, 50, 1)
        self.optimize_merge_angle_var = tk.DoubleVar(value=30.0)
        self._create_param_entry(self.optimize_detail_frame, "合并角度(度):", self.optimize_merge_angle_var, 5, 90, 1)
        self.optimize_smooth_window_var = tk.DoubleVar(value=3)
        self._create_param_entry(self.optimize_detail_frame, "平滑窗口:", self.optimize_smooth_window_var, 2, 10, 0)
        self.optimize_rdp_epsilon_var = tk.DoubleVar(value=2.0)
        self._create_param_entry(self.optimize_detail_frame, "简化精度:", self.optimize_rdp_epsilon_var, 0.5, 10, 1)
        self.optimize_noise_threshold_var = tk.DoubleVar(value=20)
        self._create_param_entry(self.optimize_detail_frame, "噪声阈值:", self.optimize_noise_threshold_var, 5, 100, 0)
        
        # AI参数重置按钮
        reset_ai_frame = ttk.Frame(self.ai_params_frame)
        reset_ai_frame.pack(fill='x', pady=2)
        ttk.Button(reset_ai_frame, text="重置", width=8, command=self.reset_ai_params).pack(side='right')
        
        # 传统方法参数
        self.traditional_frame = ttk.LabelFrame(proc_frame, text="传统方法参数", padding=5)
        
        self.threshold_var = tk.DoubleVar(value=self.vectorizer.binary_threshold)
        self._create_param_entry(self.traditional_frame, "二值化阈值:", self.threshold_var, 1, 254, 0)
        self.epsilon_var = tk.DoubleVar(value=self.vectorizer.simplify_epsilon)
        self._create_param_entry(self.traditional_frame, "路径简化度:", self.epsilon_var, 0.1, 10.0, 1)
        self.max_dist_var = tk.DoubleVar(value=10.0)
        self._create_param_entry(self.traditional_frame, "最大点距(插值):", self.max_dist_var, 1, 50, 1)
        
        # 传统参数重置按钮
        reset_trad_frame = ttk.Frame(self.traditional_frame)
        reset_trad_frame.pack(fill='x', pady=2)
        ttk.Button(reset_trad_frame, text="重置", width=8, command=self.reset_traditional_params).pack(side='right')
        
        ttk.Button(proc_frame, text="处理图片并生成笔画", command=self.process_image).pack(pady=10, fill='x')
        
        # 添加处理进度显示
        self.process_progress_var = tk.DoubleVar(value=0)
        self.process_progress_bar = ttk.Progressbar(proc_frame, variable=self.process_progress_var, maximum=100)
        self.process_progress_bar.pack(fill='x', pady=5)
        self.process_progress_label = ttk.Label(proc_frame, text="等待处理...")
        self.process_progress_label.pack(anchor='w')

        # 右侧面板
        right_panel = ttk.Frame(main_frame, padding="10")
        right_panel.pack(side='right', fill='both', expand=True)
        
        # 笔画预览区域
        preview_header = ttk.Frame(right_panel)
        preview_header.pack(fill='x', pady=(0, 5))
        ttk.Label(preview_header, text="笔画预览 (2D - 原始比例)", font=('', 10, 'bold')).pack(side='left')
        self.stroke_count_label = ttk.Label(preview_header, text="笔画数: 0", foreground='blue', font=('', 10, 'bold'))
        self.stroke_count_label.pack(side='right', padx=10)
        
        preview_frame = ttk.LabelFrame(right_panel, text="", padding=10)
        preview_frame.pack(fill='both', expand=True)
        self.preview_canvas = tk.Canvas(preview_frame, bg='white')
        self.preview_canvas.pack(fill='both', expand=True)

        # 底部控制区域 - 水平布局
        bottom_control_frame = ttk.Frame(right_panel)
        bottom_control_frame.pack(fill='x', pady=10, side='bottom')
        
        # 3. 绘画参数区域 - 左侧
        draw_frame = ttk.LabelFrame(bottom_control_frame, text="3. 绘画参数", padding=10)
        draw_frame.pack(side='left', fill='both', expand=True, padx=(0, 5))
        self.sensitivity_var = tk.DoubleVar(value=self.drawer.sensitivity)
        self._create_param_entry(draw_frame, "绘画灵敏度:", self.sensitivity_var, 0.1, 100.0, 2)
        self.delay_var = tk.DoubleVar(value=self.drawer.point_delay * 1000)
        self._create_param_entry(draw_frame, "点间延迟 (ms):", self.delay_var, 0, 100, 0)
        self.lift_speed_var = tk.DoubleVar(value=100.0)
        self._create_param_entry(draw_frame, "提笔速度 (%):", self.lift_speed_var, 1, 3000, 0)
        self.stretch_var = tk.DoubleVar(value=1.4)
        self._create_param_entry(draw_frame, "垂直拉伸:", self.stretch_var, 0.2, 3.0, 2)
        
        # 画布大小调整
        self.canvas_scale_var = tk.DoubleVar(value=1.0)
        self._create_param_entry(draw_frame, "画布缩放:", self.canvas_scale_var, 0.1, 3.0, 2)
        
        # 绘画开始延迟
        self.start_delay_var = tk.DoubleVar(value=1.0)
        self._create_param_entry(draw_frame, "开始延迟(秒):", self.start_delay_var, 0, 10, 1)
        
        # 绘画参数重置按钮
        reset_draw_frame = ttk.Frame(draw_frame)
        reset_draw_frame.pack(fill='x', pady=2)
        ttk.Button(reset_draw_frame, text="重置", width=8, command=self.reset_drawing_params).pack(side='right')

        # 4. 执行控制区域 - 右侧
        exec_frame = ttk.LabelFrame(bottom_control_frame, text="4. 执行控制 (全局热键)", padding=10)
        exec_frame.pack(side='right', fill='both', expand=True, padx=(5, 0))
        
        # 绘画优化选项
        self.optimize_path_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(exec_frame, text="优化笔画顺序", variable=self.optimize_path_var).pack(anchor='w', pady=2)
        
        self.turbo_mode_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(exec_frame, text="极速模式 (减少日志输出)", variable=self.turbo_mode_var).pack(anchor='w', pady=2)
        
        ttk.Button(exec_frame, text="开始绘画 (F9)", command=self.start_drawing).pack(fill='x', pady=2)
        
        # 暂停/恢复按钮
        button_frame = ttk.Frame(exec_frame)
        button_frame.pack(fill='x', pady=2)
        self.pause_btn = ttk.Button(button_frame, text="暂停 (F11)", command=self.pause_drawing, state='disabled')
        self.pause_btn.pack(side='left', fill='x', expand=True, padx=(0, 2))
        self.resume_btn = ttk.Button(button_frame, text="恢复 (F12)", command=self.resume_drawing, state='disabled')
        self.resume_btn.pack(side='left', fill='x', expand=True, padx=(2, 0))
        
        ttk.Button(exec_frame, text="强制停止 (F10)", command=self.stop_drawing).pack(fill='x', pady=2)
        
        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(exec_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill='x', pady=5)
        self.progress_label = ttk.Label(exec_frame, text="进度: 0/0 (0%)")
        self.progress_label.pack(anchor='w')
        
        # 状态显示
        self.status_label = ttk.Label(exec_frame, text="状态: 就绪", relief='sunken', anchor='w', padding=5)
        self.status_label.pack(fill='x', pady=(10, 0))

    def setup_hotkeys(self):
        """设置全局热键"""
        try:
            keyboard.add_hotkey('f9', self.start_drawing, suppress=True)
            keyboard.add_hotkey('f10', self.stop_drawing, suppress=True)
            keyboard.add_hotkey('f11', self.pause_drawing, suppress=True)
            keyboard.add_hotkey('f12', self.resume_drawing, suppress=True)
            print("快捷键已设置: F9(开始) F10(停止) F11(暂停) F12(恢复)")
        except Exception as e:
            messagebox.showerror("快捷键错误", f"设置全局快捷键失败: {e}")
    def interpolate_strokes(self, strokes: List[DrawingStroke], max_distance: float) -> List[DrawingStroke]:
        """对笔画进行插值，使点更密集"""
        if max_distance <= 1:
            return strokes
        new_strokes = []
        for stroke in strokes:
            if len(stroke.points) < 2:
                new_strokes.append(stroke)
                continue
            new_points = [stroke.points[0]]
            for i in range(len(stroke.points) - 1):
                p1, p2 = stroke.points[i], stroke.points[i + 1]
                dist = hypot(p2.x - p1.x, p2.y - p1.y)
                if dist > max_distance:
                    num_segments = int(dist / max_distance) + 1
                    for j in range(1, num_segments):
                        ratio = j / num_segments
                        inter_x = p1.x + ratio * (p2.x - p1.x)
                        inter_y = p1.y + ratio * (p2.y - p1.y)
                        new_points.append(DrawingPoint(x=inter_x, y=inter_y))
                new_points.append(p2)
            unique_points: List[DrawingPoint] = []
            if new_points:
                unique_points.append(new_points[0])
                for k in range(1, len(new_points)):
                    if new_points[k].x != unique_points[-1].x or new_points[k].y != unique_points[-1].y:
                        unique_points.append(new_points[k])
            new_strokes.append(DrawingStroke(points=unique_points))
        return new_strokes

    def _apply_vertical_stretch(self, strokes: List[DrawingStroke]) -> List[DrawingStroke]:
        """应用垂直拉伸"""
        if not strokes:
            return []
        new_strokes = copy.deepcopy(strokes)
        stretch_factor = self.stretch_var.get()
        if abs(stretch_factor - 1.0) < 1e-3:
            return new_strokes
        center_y = self.vectorizer.image_height / 2.0
        for stroke in new_strokes:
            for point in stroke.points:
                point.y = center_y + (point.y - center_y) * stretch_factor
        return new_strokes
    
    def _apply_canvas_scale(self, strokes: List[DrawingStroke]) -> List[DrawingStroke]:
        """应用画布缩放"""
        if not strokes:
            return []
        new_strokes = copy.deepcopy(strokes)
        scale_factor = self.canvas_scale_var.get()
        if abs(scale_factor - 1.0) < 1e-3:
            return new_strokes
        
        center_x = self.vectorizer.image_width / 2.0
        center_y = self.vectorizer.image_height / 2.0
        
        for stroke in new_strokes:
            for point in stroke.points:
                point.x = center_x + (point.x - center_x) * scale_factor
                point.y = center_y + (point.y - center_y) * scale_factor
        
        return new_strokes

    def update_progress(self, progress: float, current: int, total: int):
        """更新进度显示"""
        self.root.after(0, lambda: self.progress_var.set(progress))
        self.root.after(0, lambda: self.progress_label.config(text=f"进度: {current}/{total} ({progress:.1f}%)"))
    
    def pause_drawing(self):
        """暂停绘画"""
        self.drawer.pause_drawing()
        self.pause_btn.config(state='disabled')
        self.resume_btn.config(state='normal')
        self.update_status("绘画已暂停")
    
    def resume_drawing(self):
        """恢复绘画"""
        self.drawer.resume_drawing()
        self.pause_btn.config(state='normal')
        self.resume_btn.config(state='disabled')
        self.update_status("绘画已恢复")
    
    def start_drawing(self):
        """开始绘画"""
        if not self.original_strokes:
            messagebox.showinfo("提示", "请先处理一张图片以生成笔画。")
            return

        self.update_status("准备开始绘画...")
        
        self.progress_var.set(0)
        self.progress_label.config(text="进度: 0/0 (0%)")

        strokes_for_drawing = self._apply_vertical_stretch(self.original_strokes)
        strokes_for_drawing = self._apply_canvas_scale(strokes_for_drawing)
        
        self.drawer.optimize_path = self.optimize_path_var.get()
        self.drawer.turbo_mode = self.turbo_mode_var.get()
        self.drawer.set_strokes(strokes_for_drawing)
        self.drawer.progress_callback = self.update_progress

        self.drawer.sensitivity = self.sensitivity_var.get()
        self.drawer.point_delay = self.delay_var.get() / 1000.0
        self.drawer.lift_pen_speed = self.lift_speed_var.get()
        self.drawer.start_delay = self.start_delay_var.get()

        self.drawer.start_drawing()
        if self.drawer.drawing_active:
            total_points = sum(len(s.points) for s in strokes_for_drawing)
            self.update_status(f"绘画中...({total_points}个点)")
            self.pause_btn.config(state='normal')
            self.resume_btn.config(state='disabled')

    def stop_drawing(self):
        """停止绘画"""
        self.drawer.stop_drawing()
        self.pause_btn.config(state='disabled')
        self.resume_btn.config(state='disabled')
        self.update_status("绘画已强制停止。")

    def update_ai_params_visibility(self):
        """根据选中的模型显示对应参数"""
        self.image_to_line_frame.pack_forget()
        self.anime2sketch_frame.pack_forget()
        
        selected_model = self.ai_model_combo.get()
        if selected_model == 'image-to-line':
            self.image_to_line_frame.pack(fill='x', before=self.ai_common_frame)
        elif selected_model in ['anime2sketch', 'anime2sketch_improved']:
            self.anime2sketch_frame.pack(fill='x', before=self.ai_common_frame)
    
    def toggle_optimize_params(self):
        """切换优化参数显示"""
        if self.ai_optimize_var.get():
            self.optimize_detail_frame.pack(fill='x', pady=2)
        else:
            self.optimize_detail_frame.pack_forget()
    
    def reset_ai_params(self):
        """重置AI模型参数为默认值"""
        self.ai_enhance_var.set(True)
        self.ai_load_size_var.set(512)
        self.ai_clahe_var.set(-1)
        self.ai_threshold_var.set(200)
        self.ai_min_length_var.set(5)
        # 不重置ai_optimize_var,保持用户的选择
        self.optimize_merge_var.set(True)
        self.optimize_denoise_var.set(True)
        self.optimize_smooth_var.set(True)
        self.optimize_simplify_var.set(True)
        self.optimize_merge_dist_var.set(10.0)
        self.optimize_merge_angle_var.set(30.0)
        self.optimize_smooth_window_var.set(3)
        self.optimize_rdp_epsilon_var.set(2.0)
        self.optimize_noise_threshold_var.set(20)
        self.update_status("AI参数已重置为默认值")
    
    def reset_traditional_params(self):
        """重置传统方法参数为默认值"""
        self.threshold_var.set(128)
        self.epsilon_var.set(1.5)
        self.max_dist_var.set(10.0)
        self.update_status("传统参数已重置为默认值")
    
    def reset_drawing_params(self):
        """重置绘画参数为默认值"""
        self.sensitivity_var.set(1.2)
        self.delay_var.set(31)
        self.lift_speed_var.set(100.0)
        self.stretch_var.set(1.4)
        self.canvas_scale_var.set(1.0)
        self.start_delay_var.set(1.0)
        self.update_status("绘画参数已重置为默认值")
    
    def toggle_ai_model(self):
        """切换AI模型使用状态"""
        if self.use_ai_var.get():
            self.ai_model_combo.config(state='readonly')
            self.traditional_frame.pack_forget()
            self.ai_params_frame.pack(fill='x', pady=5)
            
            try:
                from ai.ai_line_models import check_model_available, get_available_models
                available_models = get_available_models()
                if available_models:
                    self.ai_model_combo['values'] = tuple(available_models)
                    if 'image-to-line' in available_models:
                        self.ai_model_combo.set('image-to-line')
                    else:
                        self.ai_model_combo.set(available_models[0])
                    self.update_ai_params_visibility()
                    self.update_status(f"AI模型可用: {', '.join(available_models)}")
                else:
                    self.use_ai_var.set(False)
                    self.ai_model_combo.config(state='disabled')
                    self.ai_params_frame.pack_forget()
                    self.traditional_frame.pack(fill='x', pady=5)
                    messagebox.showwarning("AI模型",
                        "没有可用的AI模型！\n\n需要安装:\n"
                        "- ONNX模型: pip install onnxruntime\n"
                        "- Anime2Sketch: pip install torch torchvision kornia\n\n"
                        "并确保模型文件已下载到models目录")
            except Exception as e:
                self.use_ai_var.set(False)
                self.ai_model_combo.config(state='disabled')
                self.ai_params_frame.pack_forget()
                self.traditional_frame.pack(fill='x', pady=5)
                messagebox.showerror("错误", f"检查AI模型失败: {e}")
        else:
            self.ai_model_combo.config(state='disabled')
            self.ai_params_frame.pack_forget()
            self.traditional_frame.pack(fill='x', pady=5)
            self.image_to_line_frame.pack_forget()
            self.anime2sketch_frame.pack_forget()
    
    def load_image(self):
        """加载图像文件"""
        file_path = filedialog.askopenfilename(
            title="选择图片", 
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp")]
        )
        if file_path:
            self.current_image_path = file_path
            self.file_label.config(text=os.path.basename(file_path))
            self.update_status(f"已加载: {os.path.basename(file_path)}")
            self.preview_canvas.delete("all")
            self.original_strokes = []
            self.drawer.set_strokes([])
            self.stroke_count_label.config(text="笔画数: 0")

    def update_processing_progress(self, stage: str, progress: float):
        """更新图像处理进度"""
        self.root.after(0, lambda: self.process_progress_var.set(progress))
        self.root.after(0, lambda: self.process_progress_label.config(text=f"{stage} - {progress:.1f}%"))
    
    def process_image(self):
        """处理图像并生成笔画"""
        if not self.current_image_path:
            messagebox.showwarning("警告", "请先选择一张图片。")
            return
        self.update_status("正在处理图片...")
        self.process_progress_var.set(0)
        self.process_progress_label.config(text="开始处理...")
        self.root.update_idletasks()
        
        self.vectorizer.binary_threshold = int(self.threshold_var.get())
        self.vectorizer.simplify_epsilon = self.epsilon_var.get()
        self.vectorizer.ai_enhance = self.ai_enhance_var.get()
        self.vectorizer.ai_binary_threshold = int(self.ai_threshold_var.get())
        self.vectorizer.ai_min_length = int(self.ai_min_length_var.get())
        self.vectorizer.ai_load_size = int(self.ai_load_size_var.get())
        self.vectorizer.ai_clahe_clip = float(self.ai_clahe_var.get())
        
        # 设置优化参数
        self.vectorizer.ai_optimize = self.ai_optimize_var.get()
        self.vectorizer.optimize_merge_distance = self.optimize_merge_dist_var.get()
        self.vectorizer.optimize_merge_angle = self.optimize_merge_angle_var.get()
        self.vectorizer.optimize_smooth_window = int(self.optimize_smooth_window_var.get())
        self.vectorizer.optimize_rdp_epsilon = self.optimize_rdp_epsilon_var.get()
        self.vectorizer.optimize_min_length = int(self.ai_min_length_var.get())
        self.vectorizer.optimize_noise_threshold = int(self.optimize_noise_threshold_var.get())
        self.vectorizer.optimize_enable_merge = self.optimize_merge_var.get()
        self.vectorizer.optimize_enable_denoise = self.optimize_denoise_var.get()
        self.vectorizer.optimize_enable_smooth = self.optimize_smooth_var.get()
        self.vectorizer.optimize_enable_simplify = self.optimize_simplify_var.get()
        
        if self.use_ai_var.get():
            try:
                from ai.ai_line_models import AILineExtractor
                ai_model_type = self.ai_model_combo.get()
                print(f"初始化AI模型: {ai_model_type}")
                
                extractor = AILineExtractor(
                    model_type=ai_model_type,
                    load_size=self.vectorizer.ai_load_size,
                    clahe_clip=self.vectorizer.ai_clahe_clip
                )
                if extractor.load_model():
                    self.vectorizer.ai_extractor = extractor
                    self.vectorizer.use_ai_model = True
                    self.update_status(f"AI模型加载成功: {ai_model_type}")
                else:
                    self.use_ai_var.set(False)
                    self.vectorizer.use_ai_model = False
                    messagebox.showerror("错误", "AI模型加载失败,将使用传统方法")
            except Exception as e:
                print(f"AI模型初始化失败: {e}")
                import traceback
                traceback.print_exc()
                self.use_ai_var.set(False)
                self.vectorizer.use_ai_model = False
                messagebox.showerror("错误", f"AI模型初始化失败: {e}")
        else:
            self.vectorizer.use_ai_model = False
        
        # 设置进度回调
        self.vectorizer.progress_callback = self.update_processing_progress
        threading.Thread(target=self._process_image_thread, daemon=True).start()

    def _process_image_thread(self):
        """图像处理线程"""
        strokes = self.vectorizer.process_image(self.current_image_path)
        if strokes:
            max_dist = self.max_dist_var.get()
            interpolated_strokes = self.interpolate_strokes(strokes, max_dist)
            self.root.after(0, self.on_processing_done, interpolated_strokes)
        else:
            self.root.after(0, self.on_processing_done, None)

    def on_processing_done(self, strokes: Optional[List[DrawingStroke]]):
        """图像处理完成回调"""
        if strokes:
            self.original_strokes = strokes
            total_points = sum(len(s.points) for s in self.original_strokes)
            stroke_count = len(self.original_strokes)
            
            self.stroke_count_label.config(text=f"笔画数: {stroke_count}")
            self.process_progress_label.config(text="处理完成")
            self.update_status(f"处理完成！{stroke_count}个笔画，共 {total_points} 个点。")
            self.draw_preview()
        else:
            self.process_progress_var.set(0)
            self.process_progress_label.config(text="处理失败")
            self.update_status("处理失败，未生成任何笔画。")
            self.preview_canvas.delete("all")
            self.original_strokes = []
            self.stroke_count_label.config(text="笔画数: 0")

    def draw_preview(self):
        """绘制预览"""
        self.preview_canvas.delete("all")
        if not self.original_strokes:
            return
        self.preview_canvas.after(50, self._redraw_canvas_lines)

    def _redraw_canvas_lines(self):
        """重绘画布线条"""
        self.preview_canvas.delete("all")
        if not self.original_strokes:
            return
        
        all_points = [p for s in self.original_strokes for p in s.points if s.points]
        if not all_points:
            return

        min_x = min(p.x for p in all_points)
        max_x = max(p.x for p in all_points)
        min_y = min(p.y for p in all_points)
        max_y = max(p.y for p in all_points)
        img_width = max_x - min_x
        img_height = max_y - min_y
        canvas_width, canvas_height = self.preview_canvas.winfo_width(), self.preview_canvas.winfo_height()

        if canvas_width <= 1 or canvas_height <= 1:
            self.preview_canvas.after(100, self._redraw_canvas_lines)
            return

        scale = 1.0
        if img_width > 0 and img_height > 0:
            scale = min((canvas_width - 20) / img_width, (canvas_height - 20) / img_height)

        pad_x = (canvas_width - img_width * scale) / 2
        pad_y = (canvas_height - img_height * scale) / 2

        for stroke in self.original_strokes:
            if len(stroke.points) > 1:
                scaled_points = [
                    ((p.x - min_x) * scale + pad_x, (p.y - min_y) * scale + pad_y) 
                    for p in stroke.points
                ]
                self.preview_canvas.create_line(scaled_points, fill='black', width=1.5)


def main():
    """主函数"""
    root = tk.Tk()
    app = DrawingToolGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()