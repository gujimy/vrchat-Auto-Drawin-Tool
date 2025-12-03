from dataclasses import dataclass, field


@dataclass
class ImageConfig:
    grayscale: bool = True
    blur_size: int = 3
    threshold_type: str = "otsu"  # Options: "otsu", "binary"
    threshold_value: int = 128


@dataclass
class ContourConfig:
    min_contour_length: float = 5.0
    epsilon_ratio: float = 1.5


@dataclass
class DrawingConfig:
    # Per-point delay (seconds). Forced to be at least 0.09s during playback.
    draw_speed: float = 0.09
    pixel_to_screen_scale: float = 1.0
    max_step_px: int = 4
    lift_pen_delay: float = 0.25
    start_delay: float = 2.0


@dataclass
class AppConfig:
    image: ImageConfig = field(default_factory=ImageConfig)
    contour: ContourConfig = field(default_factory=ContourConfig)
    drawing: DrawingConfig = field(default_factory=DrawingConfig)

    def copy(self) -> "AppConfig":
        return AppConfig(
            image=ImageConfig(
                grayscale=self.image.grayscale,
                blur_size=self.image.blur_size,
                threshold_type=self.image.threshold_type,
                threshold_value=self.image.threshold_value,
            ),
            contour=ContourConfig(
                min_contour_length=self.contour.min_contour_length,
                epsilon_ratio=self.contour.epsilon_ratio,
            ),
            drawing=DrawingConfig(
                draw_speed=self.drawing.draw_speed,
                pixel_to_screen_scale=self.drawing.pixel_to_screen_scale,
                max_step_px=self.drawing.max_step_px,
                lift_pen_delay=self.drawing.lift_pen_delay,
                start_delay=self.drawing.start_delay,
            ),
        )
