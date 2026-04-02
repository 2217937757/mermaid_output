import tkinter as tk
from tkinter import messagebox, filedialog
import os
import sys
import subprocess
import logging
import tempfile
import re
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# 配置日志（同时输出到控制台和文件）
log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mermaid_converter.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# --------------------------
# 依赖检查（自动安装）
# --------------------------
def check_dependencies():
    """检查并安装必要的依赖"""
    missing_deps = []
    
    # 检查 tkinter
    try:
        import tkinter
    except ImportError:
        missing_deps.append('tkinter')
    
    # 检查 playwright
    try:
        import playwright
    except ImportError:
        missing_deps.append('playwright')
    
    if missing_deps:
        messagebox.showwarning(
            "依赖缺失", 
            f"检测到缺失的依赖：{', '.join(missing_deps)}\n\n将自动安装，请稍候..."
        )
        
        for dep in missing_deps:
            try:
                if dep == 'tkinter':
                    logger.error("Tkinter 未安装，请使用系统包管理器安装 python3-tk")
                    messagebox.showerror(
                        "安装失败", 
                        "Tkinter 未安装，请使用以下命令安装:\n"
                        "Windows: 确保安装了 Python (包含 tkinter)\n"
                        "Linux: sudo apt-get install python3-tk\n"
                        "macOS: brew install python-tk"
                    )
                    sys.exit(1)
                elif dep == 'playwright':
                    logger.info("正在安装 playwright...")
                    subprocess.check_call(
                        [sys.executable, "-m", "pip", "install", "playwright"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    logger.info("playwright 安装完成")
                    messagebox.showinfo("提示", "正在安装浏览器内核...")
                    subprocess.check_call(
                        [sys.executable, "-m", "playwright", "install", "chromium"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    logger.info("Chromium 安装完成")
            except subprocess.CalledProcessError as e:
                logger.error(f"安装 {dep} 失败：{e}")
                messagebox.showerror("错误", f"安装 {dep} 失败，请手动安装:\npip install {dep}")
                sys.exit(1)
    
    # 验证 playwright 浏览器
    try:
        with sync_playwright() as p:
            p.chromium.launch(headless=True)
    except Exception as e:
        logger.error(f"浏览器验证失败：{e}")
        response = messagebox.askyesno(
            "浏览器问题",
            "Chromium 浏览器未正确安装或损坏，是否重新安装？"
        )
        if response:
            try:
                subprocess.check_call(
                    [sys.executable, "-m", "playwright", "install", "chromium"]
                )
                messagebox.showinfo("成功", "浏览器重新安装完成")
            except Exception as e:
                logger.error(f"重新安装浏览器失败：{e}")
                messagebox.showerror("错误", f"重新安装浏览器失败：{str(e)}")

# --------------------------
# Mermaid 代码验证
# --------------------------
def validate_mermaid_code(code: str) -> tuple[bool, str]:
    """验证 Mermaid 代码的基本安全性"""
    if not code or not code.strip():
        return False, "Mermaid 代码不能为空"
    
    # 基本的 XSS 检查（虽然是在本地渲染，但保持安全意识）
    dangerous_patterns = [
        r'<script[^>]*>',
        r'javascript:',
        r'on\w+\s*=',
        r'<iframe',
        r'<object',
        r'<embed'
    ]
    
    for pattern in dangerous_patterns:
        if re.search(pattern, code, re.IGNORECASE):
            return False, f"检测到不安全的代码模式：{pattern}"
    
    # 检查是否包含基本的 mermaid 图表类型（去除前导空格和换行后检查）
    valid_types = ['graph', 'flowchart', 'sequenceDiagram', 'classDiagram', 
                   'stateDiagram', 'erDiagram', 'journey', 'gantt', 
                   'pie', 'quadrantChart', 'requirementDiagram', 'gitGraph',
                   'C4Context', 'mindmap']
    
    # 使用 strip() 后的代码进行检查
    stripped_code = code.strip()
    has_valid_type = any(stripped_code.startswith(t) for t in valid_types)
    if not has_valid_type:
        logger.warning(f"未检测到标准的 Mermaid 图表类型。代码开头：{stripped_code[:50]}")
        # 仅警告，不阻止生成（允许非标准图表类型）
    
    return True, "验证通过"


# --------------------------
# 核心：Mermaid 转图片（Playwright 同步版）
# --------------------------
class MermaidConverter:
    """Mermaid 转换器类，管理浏览器实例以提高性能"""
    
    def __init__(self):
        self.browser = None
        self.context = None
        self.page = None
        self.initialized = False
    
    def initialize_browser(self):
        """初始化浏览器实例（可复用）"""
        if not self.initialized:
            try:
                self.playwright = sync_playwright()
                self.pw = self.playwright.__enter__()
                self.browser = self.pw.chromium.launch(
                    headless=True,
                    args=[
                        '--no-sandbox',
                        '--disable-setuid-sandbox',
                        '--disable-dev-shm-usage',
                        '--disable-accelerated-2d-canvas',
                        '--disable-gpu'
                    ]
                )
                self.context = self.browser.new_context(
                    viewport={"width": 1920, "height": 1080}
                )
                self.page = self.context.new_page()
                self.initialized = True
                logger.info("浏览器初始化成功")
            except Exception as e:
                logger.error(f"浏览器初始化失败：{e}")
                raise RuntimeError(f"无法启动浏览器：{str(e)}")
    
    def convert(self, code: str, save_path: str, timeout: int = 30000) -> bool:
        """转换 Mermaid 代码为图片
        
        Args:
            code: Mermaid 代码
            save_path: 保存路径
            timeout: 超时时间（毫秒）
            
        Returns:
            bool: 转换是否成功
        """
        try:
            # 确保浏览器已初始化
            if not self.initialized:
                logger.info("浏览器未初始化，现在开始初始化...")
                self.initialize_browser()
            
            logger.info(f"开始转换，代码长度：{len(code)} 字符")
            
            # 验证代码
            is_valid, msg = validate_mermaid_code(code)
            if not is_valid:
                logger.warning(f"代码验证警告：{msg}")
                # 继续执行，因为验证函数现在只返回警告
            
            # 构建 HTML
            mermaid_cdn = "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <script src="{mermaid_cdn}"></script>
                <style>
                    body {{
                        margin: 0;
                        padding: 20px;
                        background: #ffffff;
                        font-family: Arial, sans-serif;
                    }}
                    .mermaid {{
                        display: flex;
                        justify-content: center;
                    }}
                </style>
            </head>
            <body>
                <div class="mermaid">{code}</div>
                <script>
                    mermaid.initialize({{
                        startOnLoad: true,
                        theme: 'default',
                        flowchart: {{ useMaxWidth: true }},
                        securityLevel: 'strict'
                    }});
                </script>
            </body>
            </html>
            """
            
            logger.info("HTML 页面构建完成，开始加载...")
            # 加载页面
            self.page.set_content(html, wait_until="networkidle", timeout=timeout)
            logger.info("页面加载完成，等待 SVG 渲染...")
            
            # 等待元素渲染
            try:
                self.page.wait_for_selector(".mermaid > svg", timeout=timeout)
                logger.info("SVG 元素渲染完成")
            except PlaywrightTimeoutError:
                logger.error("等待 SVG 渲染超时")
                raise TimeoutError("Mermaid 图表渲染超时，请检查代码是否正确")
            
            # 截图
            svg_element = self.page.query_selector(".mermaid > svg")
            if not svg_element:
                logger.error("无法找到 SVG 元素")
                raise RuntimeError("无法找到生成的 SVG 元素")
            
            logger.info(f"开始截图，保存到：{save_path}")
            svg_element.screenshot(
                path=save_path,
                omit_background=True,
                scale="device"
            )
            
            logger.info(f"图片生成成功：{save_path}")
            return True
            
        except Exception as e:
            logger.error(f"转换失败：{type(e).__name__} - {str(e)}", exc_info=True)
            raise
    
    def close(self):
        """关闭浏览器资源"""
        try:
            if hasattr(self, 'page') and self.page:
                self.page.close()
            if hasattr(self, 'context') and self.context:
                self.context.close()
            if hasattr(self, 'browser') and self.browser:
                self.browser.close()
            if hasattr(self, 'pw') and self.pw:
                self.playwright.__exit__(None, None, None)
            self.initialized = False
            logger.info("浏览器资源已释放")
        except Exception as e:
            logger.error(f"关闭浏览器时出错：{e}")
    
    def __del__(self):
        """析构函数，确保资源被释放"""
        if self.initialized:
            self.close()


# 全局转换器实例（单例模式）
_converter = None

def get_converter():
    """获取转换器单例实例"""
    global _converter
    if _converter is None:
        _converter = MermaidConverter()
    return _converter

# --------------------------
# GUI 生成按钮事件
# --------------------------
def generate():
    """生成图片的主函数，包含完整的错误处理和用户反馈"""
    code = text.get("1.0", tk.END).strip()
    
    # 验证输入
    is_valid, msg = validate_mermaid_code(code)
    if not is_valid:
        messagebox.showwarning("输入验证失败", msg)
        logger.warning(f"验证失败：{msg}")
        return
    
    # 弹出生成选项对话框
    options_dialog = GenerateOptionsDialog(root)
    if not options_dialog.confirmed:
        # 用户取消
        return
    
    custom_filename = options_dialog.filename
    auto_open = options_dialog.auto_open
    
    logger.info(f"开始生成图片，代码长度：{len(code)} 字符，文件名：{custom_filename}")
    
    # 禁用按钮，显示加载状态
    generate_btn.config(state=tk.DISABLED, text="⏳ 生成中...")
    root.update_idletasks()
    
    # 获取自定义文件名
    if not custom_filename:
        custom_filename = "mermaid_output"
    
    # 获取保存路径
    script_folder = os.path.dirname(os.path.abspath(__file__))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    default_name = f"{custom_filename}_{timestamp}.png"
    save_path = os.path.join(script_folder, default_name)
    
    try:
        converter = get_converter()
        
        # 显示进度信息
        status_label.config(text="正在初始化浏览器...", fg="blue")
        root.update_idletasks()
        logger.info("正在初始化浏览器...")
        
        status_label.config(text="正在渲染图表...", fg="blue")
        root.update_idletasks()
        logger.info("正在渲染图表...")
        
        # 执行转换
        success = converter.convert(code, save_path, timeout=30000)
        
        if success:
            status_label.config(text="✅ 生成成功！", fg="green")
            root.update_idletasks()
            logger.info(f"生成成功：{save_path}")
            
            file_size = os.path.getsize(save_path) / 1024
            messagebox.showinfo(
                "成功", 
                f"✅ 图片已生成:\n{save_path}\n\n文件大小：{file_size:.2f} KB"
            )
            
            # 根据用户选择是否打开文件夹
            if auto_open and os.name == "nt":
                os.startfile(script_folder)
        else:
            logger.error("转换返回失败状态")
            raise RuntimeError("转换返回失败状态")
            
    except FileNotFoundError as e:
        logger.error(f"文件路径错误：{e}")
        status_label.config(text="❌ 路径错误", fg="red")
        messagebox.showerror(
            "路径错误", 
            f"无法访问指定路径:\n{str(e)}\n\n请确保输出目录存在且可写"
        )
    except PermissionError as e:
        logger.error(f"权限错误：{e}")
        status_label.config(text="❌ 权限错误", fg="red")
        messagebox.showerror(
            "权限错误",
            f"没有写入权限:\n{str(e)}\n\n请选择其他保存位置"
        )
    except PlaywrightTimeoutError as e:
        logger.error(f"超时错误：{e}")
        status_label.config(text="❌ 超时", fg="red")
        messagebox.showerror(
            "超时错误",
            "操作超时，可能原因:\n"
            "1. 网络连接问题（无法加载 Mermaid CDN）\n"
            "2. Mermaid 代码过于复杂\n"
            "3. 系统资源不足\n\n请重试或简化代码"
        )
    except RuntimeError as e:
        logger.error(f"运行时错误：{e}")
        status_label.config(text="❌ 运行错误", fg="red")
        messagebox.showerror("错误", f"运行时错误:\n{str(e)}")
    except Exception as e:
        logger.error(f"未知错误：{e}", exc_info=True)
        status_label.config(text="❌ 生成失败", fg="red")
        messagebox.showerror(
            "错误", 
            f"❌ 生成失败:\n{type(e).__name__}: {str(e)}\n\n"
            "请检查:\n"
            "1. 网络连接是否正常\n"
            "2. Mermaid 代码是否正确\n"
            "3. 是否有足够的磁盘空间"
        )
    finally:
        # 恢复按钮状态
        generate_btn.config(state=tk.NORMAL, text="🔥 生成图片")
        # 2 秒后清除状态消息
        root.after(2000, lambda: status_label.config(text="", fg="black"))


def example_mermaid_code():
    """返回示例 Mermaid 代码"""
    return """graph TD
    A[开始] --> B{是否首次使用？}
    B -->|是 | C[查看帮助文档]
    B -->|否 | D[输入 Mermaid 代码]
    C --> D
    D --> E[点击生成按钮]
    E --> F{生成成功？}
    F -->|是 | G[保存图片]
    F -->|否 | H[检查错误]
    H --> D
    G --> I[完成]
    
    style A fill:#95E1D3,stroke:#333,stroke-width:2px
    style I fill:#FFD3B6,stroke:#333,stroke-width:2px
    style G fill:#AA96DA,stroke:#333,stroke-width:2px"""


class GenerateOptionsDialog:
    """生成选项对话框类"""
    def __init__(self, parent):
        self.confirmed = False
        self.filename = "mermaid_output"
        self.auto_open = True
        
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("生成选项")
        self.dialog.geometry("500x240")  # 设置窗口尺寸
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)  # 设置为子窗口
        self.dialog.grab_set()  # 模态对话框
        
        # 等待窗口初始化以获取正确尺寸
        self.dialog.update_idletasks()
        
        # 计算居中位置（相对于父窗口）
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        
        dialog_width = 500
        dialog_height = 240
        
        x = parent_x + (parent_width - dialog_width) // 2
        y = parent_y + (parent_height - dialog_height) // 2
        
        self.dialog.geometry(f"+{x}+{y}")
        
        # 标题
        title_label = tk.Label(
            self.dialog,
            text="📝 生成选项设置",
            font=("微软雅黑", 14, "bold"),
            fg="#2E86AB"
        )
        title_label.pack(pady=15)
        
        # 文件名输入区域
        filename_frame = tk.Frame(self.dialog)
        filename_frame.pack(fill=tk.X, padx=40, pady=12)
        
        tk.Label(
            filename_frame,
            text="输出文件名（不含扩展名）：",
            font=("微软雅黑", 10),
            fg="#333",
            width=28,
            anchor="e"
        ).pack(side=tk.LEFT)
        
        self.filename_entry = tk.Entry(
            filename_frame,
            font=("微软雅黑", 10),
            width=20
        )
        self.filename_entry.pack(side=tk.LEFT, padx=(10, 0))
        self.filename_entry.insert(0, "mermaid_output")
        
        # 自动打开选项
        options_frame = tk.Frame(self.dialog)
        options_frame.pack(fill=tk.X, padx=40, pady=12)
        
        self.auto_open_var = tk.BooleanVar(value=True)
        auto_open_check = tk.Checkbutton(
            options_frame,
            text="生成后自动打开文件夹",
            variable=self.auto_open_var,
            font=("微软雅黑", 10),
            fg="#333"
        )
        auto_open_check.pack(anchor="w", padx=18)
        
        # 按钮区域
        button_frame = tk.Frame(self.dialog)
        button_frame.pack(fill=tk.X, padx=40, pady=(12, 20))
        
        cancel_btn = tk.Button(
            button_frame,
            text="取消",
            command=self.dialog.destroy,
            font=("微软雅黑", 12),
            bg="#E8E8E8",
            fg="#333",
            padx=50,
            pady=15,
            width=8
        )
        cancel_btn.pack(side=tk.RIGHT, padx=(15, 0))
        
        ok_btn = tk.Button(
            button_frame,
            text="确定",
            command=self.on_confirm,
            font=("微软雅黑", 12, "bold"),
            bg="#2E86AB",
            fg="white",
            padx=50,
            pady=15,
            width=8
        )
        ok_btn.pack(side=tk.RIGHT)
        
        # 绑定回车键
        self.dialog.bind('<Return>', lambda event: self.on_confirm())
        self.dialog.bind('<Escape>', lambda event: self.dialog.destroy())
        
        # 等待用户操作
        self.dialog.wait_window()
    
    def on_confirm(self):
        """确认按钮处理"""
        self.filename = self.filename_entry.get().strip()
        self.auto_open = self.auto_open_var.get()
        self.confirmed = True
        self.dialog.destroy()


# --------------------------
# 主界面
# --------------------------
if __name__ == "__main__":
    try:
        check_dependencies()
        
        root = tk.Tk()
        root.title("Mermaid 转图片工具（专业版）")
        root.geometry("900x700")
        
        # 手动计算居中位置（更可靠的方法）
        root.update_idletasks()
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        window_width = 900
        window_height = 700
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        
        # 设置窗口图标（如果有的话）
        try:
            root.iconbitmap(default='icon.ico')
        except:
            pass
        
        # 标题区域
        title_frame = tk.Frame(root, bg="#2E86AB", height=50)
        title_frame.pack(fill=tk.X)
        title_frame.pack_propagate(False)
        
        tk.Label(
            title_frame,
            text="🎨 Mermaid 转图片工具",
            font=("微软雅黑", 16, "bold"),
            bg="#2E86AB",
            fg="white"
        ).pack(pady=10)
        
        # 状态栏
        status_frame = tk.Frame(root, bg="#f0f0f0", height=30)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        status_frame.pack_propagate(False)
        
        status_label = tk.Label(
            status_frame,
            text="就绪",
            font=("微软雅盒", 9),
            bg="#f0f0f0",
            anchor="w"
        )
        status_label.pack(fill=tk.X, padx=10, pady=5)
        
        # 输入区域标签
        input_frame = tk.Frame(root)
        input_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
                
        tk.Label(
            input_frame,
            text="请输入 Mermaid 代码（支持 graph、flowchart、sequenceDiagram 等）",
            font=("微软雅黑", 10, "bold"),
            fg="#333"
        ).pack(anchor="w", pady=(0, 5))
        
        # 文本编辑区域
        text_frame = tk.Frame(input_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        text = tk.Text(
            text_frame,
            font=("Consolas", 11),
            wrap=tk.WORD,
            undo=True,
            autoseparators=True,
            maxundo=-1
        )
        scroll = tk.Scrollbar(text_frame, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 示例按钮
        example_btn = tk.Button(
            root,
            text="📝 加载示例代码",
            command=lambda: text.insert(tk.END, example_mermaid_code()),
            font=("微软雅盒", 9),
            bg="#E8E8E8",
            cursor="hand2"
        )
        example_btn.pack(pady=5)
        
        # 生成按钮
        generate_btn = tk.Button(
            root,
            text="🔥 生成图片到桌面",
            command=generate,
            bg="#2E86AB",
            fg="white",
            font=("微软雅盒", 12, "bold"),
            padx=30,
            pady=12,
            relief=tk.FLAT,
            cursor="hand2",
            activebackground="#3A9BCD",
            activeforeground="white"
        )
        generate_btn.pack(pady=12)
        
        # 预初始化浏览器（在后台启动，避免第一次点击卡顿）
        def init_browser_async():
            """异步初始化浏览器"""
            try:
                logger.info("后台预初始化浏览器...")
                converter = get_converter()
                converter.initialize_browser()
                logger.info("浏览器预初始化完成")
                status_label.config(text="✓ 浏览器就绪", fg="green")
                root.after(3000, lambda: status_label.config(text="就绪", fg="black"))
            except Exception as e:
                logger.error(f"浏览器预初始化失败：{e}")
                status_label.config(text="⚠ 浏览器未就绪", fg="orange")
        
        # 延迟 1 秒后开始预初始化（给 GUI 启动时间）
        root.after(1000, init_browser_async)
        
        # 绑定窗口关闭事件
        def on_close():
            if messagebox.askokcancel("退出", "确定要退出吗？"):
                # 清理资源
                if _converter:
                    _converter.close()
                root.destroy()
        
        root.protocol("WM_DELETE_WINDOW", on_close)
        
        # 启动主循环
        root.mainloop()
        
    except KeyboardInterrupt:
        logger.info("程序已终止")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"程序启动失败：{e}", exc_info=True)
        messagebox.showerror(
            "致命错误",
            f"程序无法启动:\n{type(e).__name__}: {str(e)}\n\n请查看日志文件获取详细信息"
        )
        sys.exit(1)