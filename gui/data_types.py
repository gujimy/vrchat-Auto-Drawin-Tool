"""
GUI数据类型定义模块
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class DrawingPoint:
    """绘画点"""
    x: float
    y: float


@dataclass
class DrawingStroke:
    """绘画笔画"""
    points: List[DrawingPoint] = field(default_factory=list)