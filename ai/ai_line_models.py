"""
AI深度学习线稿提取模块
集成Anime2Sketch和Image-to-Line-Drawing两个模型
"""
import os
import sys
import cv2
import numpy as np
from typing import List, Tuple, Optional
from pathlib import Path


Point = Tuple[int, int]
Stroke = List[Point]


class AILineExtractor:
    """AI线稿提取器 - 支持多种模型"""
    
    def __init__(self, model_type: str = "image-to-line", load_size: int = 512, clahe_clip: float = -1):
        """
        初始化AI线稿提取器
        
        Args:
            model_type: 模型类型 ("anime2sketch", "anime2sketch_improved" 或 "image-to-line")
            load_size: 输入图像大小 (默认512)
            clahe_clip: CLAHE对比度增强阈值 (默认-1不启用, 可设0-10)
        """
        self.model_type = model_type
        self.model = None
        self.model_loaded = False
        self.available = self._check_dependencies()
        self.load_size = load_size
        self.clahe_clip = clahe_clip
    
    def _check_dependencies(self) -> bool:
        """检查依赖是否安装"""
        if self.model_type in ["anime2sketch", "anime2sketch_improved"]:
            try:
                import torch
                return True
            except ImportError:
                print("警告: Anime2Sketch需要PyTorch")
                print("安装: pip install torch torchvision kornia")
                return False
        
        elif self.model_type == "image-to-line":
            try:
                import onnxruntime
                return True
            except ImportError:
                print("警告: ONNX模型需要ONNX Runtime")
                print("安装: pip install onnxruntime")
                return False
        
        return False
    
    def load_model(self) -> bool:
        """加载模型"""
        if not self.available:
            print(f"错误: {self.model_type} 模型依赖未安装")
            return False
        
        try:
            if self.model_type in ["anime2sketch", "anime2sketch_improved"]:
                return self._load_anime2sketch()
            elif self.model_type == "image-to-line":
                return self._load_image_to_line()
            else:
                print(f"未知模型类型: {self.model_type}")
                return False
        except Exception as e:
            print(f"模型加载失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _load_anime2sketch(self) -> bool:
        """加载Anime2Sketch模型"""
        import torch
        # 从ai模块导入Anime2Sketch模型定义
        try:
            from .ai_anime2sketch_model import create_model
        except ImportError:
            print("错误: 无法导入Anime2Sketch模型定义。")
            print("请确保 `ai_anime2sketch_model.py` 文件存在于 ai 模块目录中。")
            return False

        if self.model_type == "anime2sketch_improved":
            weight_path = Path("models/Anime2Sketch/improved.bin")
        else:
            weight_path = Path("models/Anime2Sketch/netG.pth")

        if not weight_path.exists():
            print(f"错误: 模型文件不存在: {weight_path}")
            return False

        os.environ['CUDA_VISIBLE_DEVICES'] = ''
        device = torch.device('cpu')
        
        # 根据模型类型创建模型
        if self.model_type == "anime2sketch_improved":
            self.model = create_model('improved')
        else:
            self.model = create_model('default')
        
        # 加载权重并处理module.前缀
        ckpt = torch.load(str(weight_path), map_location=device)
        # 移除'module.'前缀（如果存在）
        new_ckpt = {}
        for key in ckpt.keys():
            if key.startswith('module.'):
                new_ckpt[key.replace('module.', '')] = ckpt[key]
            else:
                new_ckpt[key] = ckpt[key]
        
        self.model.load_state_dict(new_ckpt)
        self.model.to(device)
        self.model.eval()
        self.device = device
        self.model_loaded = True
        print(f"{self.model_type} 模型加载成功!")
        return True
    
    def _load_image_to_line(self) -> bool:
        """加载Image-to-Line模型"""
        import onnxruntime as ort
        
        line_drawings_path = Path("models/image-to-line-drawing/line-drawings.onnx")
        line_relifer_path = Path("models/image-to-line-drawing/line-relifer.onnx")
        
        if not line_drawings_path.exists():
            print(f"错误: 模型文件不存在: {line_drawings_path}")
            return False
        
        if not line_relifer_path.exists():
            print(f"错误: 模型文件不存在: {line_relifer_path}")
            return False
        
        # 加载ONNX模型
        self.line_drawings_session = ort.InferenceSession(str(line_drawings_path))
        self.line_relifer_session = ort.InferenceSession(str(line_relifer_path))
        
        self.model_loaded = True
        print("Image-to-Line模型加载成功!")
        return True
    
    def extract_lineart(self, image: np.ndarray, enhance: bool = True) -> np.ndarray:
        """
        提取线稿
        
        Args:
            image: 输入图像 (BGR格式)
            enhance: 是否增强线稿 (仅对image-to-line有效)
        
        Returns:
            线稿图像 (灰度图)
        """
        if not self.model_loaded:
            raise RuntimeError("模型未加载,请先调用load_model()")
        
        if self.model_type in ["anime2sketch", "anime2sketch_improved"]:
            return self._extract_anime2sketch(image)
        elif self.model_type == "image-to-line":
            return self._extract_image_to_line(image, enhance)
        
        raise RuntimeError(f"未知模型类型: {self.model_type}")
    
    def _extract_anime2sketch(self, image: np.ndarray) -> np.ndarray:
        """使用Anime2Sketch提取线稿"""
        import torch
        
        # 预处理
        img_tensor, _ = read_img_array(image, self.load_size)
        
        # CLAHE对比度增强(可选)
        if self.clahe_clip > 0:
            try:
                from kornia.enhance import equalize_clahe
                img_tensor = (img_tensor + 1) / 2  # [-1,1] to [0,1]
                img_tensor = equalize_clahe(img_tensor, clip_limit=self.clahe_clip)
                img_tensor = (img_tensor - 0.5) / 0.5  # [0,1] to [-1,1]
            except ImportError:
                print("警告: 未安装kornia库,跳过CLAHE增强")
        
        # 推理
        with torch.no_grad():
            output = self.model(img_tensor.to(self.device))
        
        # 后处理
        sketch = tensor_to_img(output)
        
        # 调整回原始大小
        h, w = image.shape[:2]
        sketch = cv2.resize(sketch, (w, h))
        
        return sketch
    
    def _extract_image_to_line(self, image: np.ndarray, enhance: bool) -> np.ndarray:
        """使用Image-to-Line提取线稿"""
        # 预处理
        img = cv2.cvtColor(image, cv2.COLOR_BGR2RGB) / 255.0
        img = img.transpose(2, 0, 1).astype('float32')
        feeds = {'input': np.expand_dims(img, axis=0)}
        
        # 第一步: 基础线稿提取
        output = self.line_drawings_session.run(None, feeds)[0]
        
        if enhance:
            # 第二步: 线稿增强
            output_image = np.transpose(output, (0, 2, 3, 1))
            output_image = output_image * 2 - 1
            
            input_name = self.line_relifer_session.get_inputs()[0].name
            output_name = self.line_relifer_session.get_outputs()[0].name
            
            output = self.line_relifer_session.run([output_name], {input_name: output_image})[0]
            output_image = (output[0] + 1) / 2 * 255
            output_image = output_image.astype(np.uint8)
        else:
            output_image = output[0, 0]
            output_image = (output_image * 255).astype(np.uint8)
        
        return output_image
    
    def process_to_strokes(self, image: np.ndarray, enhance: bool = True,
                          min_length: int = 5, binary_threshold: int = 200,
                          optimize: bool = False, optimize_params: dict = None) -> List[Stroke]:
        """
        完整处理流程: 提取线稿 -> 转换为笔画 -> 可选优化
        
        Args:
            image: 输入图像
            enhance: 是否增强线稿
            min_length: 最小笔画长度
            binary_threshold: 二值化阈值 (100-250)
            optimize: 是否进行二次优化
            optimize_params: 优化参数字典
        
        Returns:
            笔画列表
        """
        # 1. 提取线稿
        lineart = self.extract_lineart(image, enhance)
        
        # 2. 二值化
        _, binary = cv2.threshold(lineart, binary_threshold, 255, cv2.THRESH_BINARY_INV)
        
        # 3. 查找轮廓
        contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        
        # 4. 转换为笔画
        strokes: List[Stroke] = []
        for contour in contours:
            if len(contour) >= min_length:
                stroke = [(int(pt[0][0]), int(pt[0][1])) for pt in contour]
                strokes.append(stroke)
        
        # 5. 可选的二次优化
        if optimize and strokes:
            from .stroke_optimizer import optimize_ai_strokes
            
            params = optimize_params or {}
            strokes = optimize_ai_strokes(
                strokes,
                merge_distance=params.get('merge_distance', 10.0),
                merge_angle=params.get('merge_angle', 30.0),
                smooth_window=params.get('smooth_window', 3),
                rdp_epsilon=params.get('rdp_epsilon', 2.0),
                min_length=params.get('min_length', 5),
                noise_threshold=params.get('noise_threshold', 20),
                enable_merge=params.get('enable_merge', True),
                enable_denoise=params.get('enable_denoise', True),
                enable_smooth=params.get('enable_smooth', True),
                enable_simplify=params.get('enable_simplify', True)
            )
        
        return strokes


def check_model_available(model_type: str) -> Tuple[bool, str]:
    """
    检查指定模型是否可用
    
    Returns:
        (是否可用, 状态信息)
    """
    if model_type == "anime2sketch":
        try:
            import torch
            weight_path = Path("models/Anime2Sketch/netG.pth")
            if weight_path.exists():
                return True, "Anime2Sketch (原始) 模型可用"
            else:
                return False, f"模型文件不存在: {weight_path}"
        except ImportError:
            return False, "需要安装: pip install torch torchvision kornia"
    elif model_type == "anime2sketch_improved":
        try:
            import torch
            weight_path = Path("models/Anime2Sketch/improved.bin")
            if weight_path.exists():
                return True, "Anime2Sketch (无伪影) 模型可用"
            else:
                return False, f"模型文件不存在: {weight_path}"
        except ImportError:
            return False, "需要安装: pip install torch torchvision kornia"
    
    elif model_type == "image-to-line":
        try:
            import onnxruntime
            line_drawings_path = Path("models/image-to-line-drawing/line-drawings.onnx")
            line_relifer_path = Path("models/image-to-line-drawing/line-relifer.onnx")
            if line_drawings_path.exists() and line_relifer_path.exists():
                return True, "Image-to-Line模型可用"
            else:
                return False, "模型文件 line-drawings.onnx 或 line-relifer.onnx 不存在"
        except ImportError:
            return False, "需要安装: pip install onnxruntime"
    
    return False, f"未知模型类型: {model_type}"


def get_available_models() -> List[str]:
    """获取所有可用的AI模型"""
    available = []
    
    for model_type in ["image-to-line", "anime2sketch", "anime2sketch_improved"]:
        is_available, _ = check_model_available(model_type)
        if is_available:
            available.append(model_type)
    
    return available


# 为了兼容性,创建辅助函数
def read_img_array(image: np.ndarray, load_size: int):
    """读取numpy数组并转换为tensor"""
    import torch
    from PIL import Image
    
    # 转换为PIL
    if len(image.shape) == 2:
        pil_img = Image.fromarray(image).convert('RGB')
    else:
        pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    
    # 调整大小 - 必须resize到正方形以适配U-Net架构
    aus_resize = None
    if load_size > 0:
        aus_resize = pil_img.size
        # 直接resize到正方形，不保持纵横比
        pil_img = pil_img.resize((load_size, load_size), Image.BICUBIC)
    
    # 转换为tensor
    img = np.array(pil_img)
    img = img.astype(np.float32) / 255.0
    img = img.transpose(2, 0, 1)
    img = (img - 0.5) / 0.5
    img = torch.from_numpy(img).unsqueeze(0)
    
    return img, aus_resize


def tensor_to_img(tensor):
    """将tensor转换为图像"""
    img = tensor.cpu().numpy()[0, 0]
    img = (img + 1) / 2 * 255
    img = np.clip(img, 0, 255).astype(np.uint8)
    return img