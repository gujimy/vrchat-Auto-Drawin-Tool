@echo off
chcp 65001 >nul
echo ========================================
echo VRChat 绘画工具 - 构建脚本
echo ========================================
echo.

:: 检查是否安装了PyInstaller
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [错误] 未安装 PyInstaller
    echo 正在安装 PyInstaller...
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo [错误] PyInstaller 安装失败
        pause
        exit /b 1
    )
)

echo [1/3] 清理旧的构建文件...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist *.spec del /q *.spec

echo [2/3] 开始构建可执行文件...
echo.

:: 使用 python -m PyInstaller 避免路径编码问题
python -m PyInstaller --name=VRChatDrawingTool --onedir --windowed --icon=NONE --add-data "models;models" --hidden-import=PIL --hidden-import=PIL._tkinter_finder --hidden-import=keyboard --hidden-import=cv2 --hidden-import=numpy --hidden-import=skimage --hidden-import=skimage.morphology --hidden-import=torch --hidden-import=kornia --hidden-import=onnxruntime --collect-all=torch --collect-all=torchvision --collect-all=onnxruntime --noconfirm main.py

if errorlevel 1 (
    echo.
    echo [错误] 构建失败
    pause
    exit /b 1
)

echo.
echo [3/3] 构建完成！
echo.
echo 可执行文件位置: dist\VRChatDrawingTool\
echo 主程序: dist\VRChatDrawingTool\VRChatDrawingTool.exe
echo.
echo ========================================
echo 提示:
echo 1. 请将 models 文件夹复制到 dist\VRChatDrawingTool\ 目录
echo 2. 首次运行前确保已下载所有AI模型文件
echo 3. 需要的模型文件请参考 README.md
echo ========================================
echo.

:: 创建说明文件
echo 创建使用说明...
(
echo VRChat 绘画工具 - 使用说明
echo ========================================
echo.
echo 运行方法:
echo 双击 VRChatDrawingTool.exe 即可启动
echo.
echo 首次使用必读:
echo 1. 确保 models 文件夹已正确放置在本目录
echo 2. models 文件夹内需包含以下AI模型文件:
echo    - models/Anime2Sketch/netG.pth
echo    - models/Anime2Sketch/improved.bin (可选^)
echo    - models/image-to-line-drawing/line-drawings.onnx
echo    - models/image-to-line-drawing/line-relifer.onnx
echo.
echo 3. 模型下载地址请参考项目 README.md
echo.
echo 常见问题:
echo - 如果程序无法启动,请检查是否安装了必要的运行库
echo - 如果AI模型加载失败,请检查 models 文件夹是否完整
echo - 更多帮助请访问项目主页
echo.
echo ========================================
) > "dist\VRChatDrawingTool\使用说明.txt"

echo 构建流程全部完成！
echo.
pause