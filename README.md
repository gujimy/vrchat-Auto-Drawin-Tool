# VRChat AI 绘画工具 (增强版)

这是一个为 VRChat 设计的自动绘画工具的增强分支。本项目在原始版本的基础上，集成了多种先进的 AI 线稿提取模型，并从零开始构建了全新的、功能完善的图形用户界面（GUI），同时对绘画逻辑、路径规划和用户体验进行了深度优化。

## 📸 效果展示

![主界面](img/1.png)
*功能完善的图形用户界面 - 支持AI模型选择、参数调整和实时预览*

![绘画参数](img/2.png)
*直观的参数控制面板 - 精细调整绘画效果*

## ✨ 主要特性

- **强大的 AI 线稿提取**:
  - 集成了 **image-to-line** (ONNX) 和 **Anime2Sketch** (PyTorch) 两种业界领先的线稿提取模型。
  - 支持多个模型版本，例如为 Anime2Sketch 提供了**原始模型**和**无伪影改进版**，用户可根据需求自由切换。
  - AI 模式作为默认选项，提供远超传统算法的线稿质量和细节。
  - **笔画二次优化**: 支持对AI生成的笔画进行降噪、平滑、简化和智能合并，进一步提升绘画质量。
  - 保留了传统的图像处理方法作为备用选项。

- **功能完善的图形用户界面 (GUI)**:
  - 提供了一个直观易用的界面，所有功能和参数一目了然。
  - **实时笔画预览**: 在处理图片后，可以在预览窗口中清晰地看到即将绘制的笔画路径和数量。
  - **处理进度显示**: 实时显示图像处理和笔画生成的详细进度。
  - **动态参数调整**: UI 会根据您选择的模型（AI 或传统，以及不同的 AI 模型）自动显示或隐藏相关参数，保持界面整洁。
  - **参数重置**: 每个参数模块（AI、传统、绘画）都配有独立的重置按钮，方便恢复默认设置。
  - **优化的布局**: 绘画参数和执行控制并排显示，关于信息通过菜单栏访问。

- **高级绘画过程控制**:
  - 支持 **开始、暂停、恢复** 和 **强制停止** 绘画过程。
  - **全局热键支持**: 可以在 VRChat 窗口激活时，通过 `F9` (开始), `F10` (停止), `F11` (暂停), `F12` (恢复) 等快捷键在游戏内直接控制绘画，无需切换窗口。
  - **实时进度反馈**: 界面上提供进度条和文本，实时显示当前绘画进度（例如 "笔画 120/300 (40%)"）。

- **智能笔画路径优化**:
  - 自动优化笔画的绘制顺序，极大减少了画笔在空中移动的距离和时间，显著提高了整体绘画效率。
  - 用户可选择开启或关闭此功能。

- **丰富的参数可调性**:
  - **AI 模型参数**: 可调整不同 AI 模型的处理尺寸、二值化阈值、对比度增强等专属参数。
  - **笔画优化参数**: 精细控制合并距离、合并角度、平滑窗口、简化精度等，实现最佳线稿质量。
  - **绘画参数**: 精细控制"绘画灵敏度"、"点间延迟"、"提笔速度"、"开始延迟"等，以适应不同的 VRChat 世界和画笔特性。
  - **画布调整**: 提供了"垂直拉伸"和"画布缩放"功能，方便您调整最终绘图的尺寸和比例，以完美匹配目标画布。

## 🚀 安装与设置

**1. 环境准备**
   - 确保您已安装 Python 3.8 或更高版本。

**2. 克隆仓库**
   ```bash
   git clone [本仓库的URL]
   cd [仓库目录]
   ```

**3. 安装依赖**
   项目所需的所有库都已在 `requirements.txt` 中列出。运行以下命令进行安装：
   ```bash
   pip install -r requirements.txt
   ```

**4. 下载 AI 模型文件**
   这是**必须**的步骤才能使用 AI 功能。请从以下链接下载模型，并将所有模型文件直接放置在项目根目录下的 `models` 文件夹中。

   **模型下载链接**:
   - **image-to-line-drawing (ONNX)**: 从 [luckycucu/image-to-line-drawing](https://github.com/luckycucu/image-to-line-drawing) 下载 `line-drawings.onnx` 和 `line-relifer.onnx`。
   - **Anime2Sketch (PyTorch)**: 从 [Mukosame/Anime2Sketch](https://github.com/Mukosame/Anime2Sketch) 或类似仓库中寻找并下载 `netG.pth` (原始模型)。
   - **Anime2Sketch (无伪影改进版)**: (可选) 下载 `improved.bin` 模型文件。

   **最终 `models` 文件夹结构应如下**:
   ```
   项目根目录/
   └── models/
       ├── Anime2Sketch/
       │   ├── netG.pth
       │   └── improved.bin  (可选)
       └── image-to-line-drawing/
           ├── line-drawings.onnx
           └── line-relifer.onnx
   ```

## 📁 项目结构

```
vrchat-drawing-script-win32-main/
├── main.py                 # 程序主入口
├── requirements.txt        # Python依赖列表
├── README.md              # 项目说明文档
├── core/                  # 核心功能模块
│   ├── __init__.py
│   ├── config.py          # 配置数据类
│   ├── drawer.py          # 绘画引擎
│   ├── image_processing.py # 图像处理
│   ├── stroke_extractor.py # 笔画提取
│   └── vectorizer.py      # 矢量化处理
├── ai/                    # AI模型模块
│   ├── __init__.py
│   ├── ai_line_models.py  # AI线稿模型接口
│   ├── ai_anime2sketch_model.py # Anime2Sketch模型定义
│   └── stroke_optimizer.py # 笔画优化器
├── gui/                   # 图形界面模块
│   ├── __init__.py
│   ├── data_types.py      # 数据类型定义
│   ├── vectorizer.py      # GUI矢量化器
│   ├── drawer.py          # GUI绘画控制器
│   └── main_window.py     # 主窗口界面
└── models/                # AI模型文件目录
    ├── Anime2Sketch/
    │   ├── netG.pth
    │   └── improved.bin
    └── image-to-line-drawing/
        ├── line-drawings.onnx
        └── line-relifer.onnx
```

## 🎮 如何使用

1.  **运行程序**:
    ```bash
    python main.py
    ```
2.  **选择图片**: 点击 "打开图片文件" 按钮，选择您想要绘制的图片。
3.  **选择处理模式**:
    - 默认使用 AI 模型。您可以在下拉菜单中选择不同的 AI 模型（如 `image-to-line` 或 `anime2sketch_improved`）。
    - 如果需要，可以取消勾选 "使用AI模型" 来切换到传统处理方法。
4.  **调整参数**: 根据预览效果和您的需求，调整 AI、绘画和画布参数。
5.  **生成笔画**: 点击 "处理图片并生成笔画" 按钮。处理完成后，您将在右侧看到预览图和总笔画数。
6.  **开始绘画**:
     - 进入 VRChat，拿起您的画笔。
     - 将画笔对准**画布的中心点**。
     - 按下 `F9` 快捷键，程序将在设定的延迟时间后开始自动绘画（默认1秒）。
7.  **控制绘画**:
    - 使用 `F11` 暂停，`F12` 恢复。
    - 如果需要中途停止，按下 `F10` 强制结束。

## 📦 构建可执行文件

如果您想自行构建 `.exe` 可执行文件，可以运行项目根目录下的 `build.bat` 脚本。

```bash
.\build.bat
```

该脚本会使用 PyInstaller 根据 `VRChatDrawingTool.spec` 配置文件将整个项目打包成一个独立的 `.exe` 文件，存放于 `dist` 目录下。这方便您在没有 Python 环境的电脑上直接运行本工具。

## 🙏 致谢

- 本项目 `fork` 自 [vrchat-drawing-script-win32](https://github.com/cocokoishi/vrchat-drawing-script-win32)，由 laomo 进行了完全的重构和功能扩展。感谢原作者椰子梨梨花的初步构想。
- 感谢 `image-to-line-drawing` 和 `Anime2Sketch` 等模型的开发者，他们的工作使得高质量的线稿提取成为可能。

## 📝 更新日志

### 最新版本特性
- ✨ 添加AI笔画二次优化功能：降噪、平滑、简化、智能合并
- ✨ 新增图像处理和笔画生成的实时进度显示
- ✨ 优化GUI布局：绘画参数和执行控制并排显示
- ✨ 添加菜单栏，关于信息移至独立对话框
- ✨ 支持自定义绘画开始延迟时间
- 🔧 调整提笔速度默认值为100%，提供更稳定的绘画体验