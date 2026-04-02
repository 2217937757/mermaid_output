import tkinter as tk
from tkinter import messagebox
import os
import sys
import subprocess
from playwright.sync_api import sync_playwright

# --------------------------
# 依赖检查（自动安装）
# --------------------------
def check_dependencies():
    try:
        import playwright
    except ImportError:
        messagebox.showwarning("提示", "正在安装 playwright 依赖，请稍候...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "playwright"])
        messagebox.showinfo("安装", "正在安装浏览器内核...")
        subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])

# --------------------------
# 核心：Mermaid 转图片（Playwright 同步版）
# --------------------------
def mermaid2png(code: str, save_path: str):
    mermaid_cdn = "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <script src="{mermaid_cdn}"></script>
    </head>
    <body style="margin:0; padding:20px; background:#fff;">
        <div class="mermaid">{code}</div>
        <script>
            mermaid.initialize({{
                startOnLoad: true,
                theme: 'default',
                flowchart: {{ useMaxWidth: true }}
            }});
        </script>
    </body>
    </html>
    """

    with sync_playwright() as p:  # 这里修复了：加了 as
        browser = p.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.set_content(html, wait_until="networkidle")
        page.wait_for_selector(".mermaid", timeout=10000)
        
        mermaid_el = page.query_selector(".mermaid")
        mermaid_el.screenshot(
            path=save_path,
            omit_background=True,
            scale="device"
        )
        browser.close()

# --------------------------
# GUI 生成按钮事件
# --------------------------
def generate():
    code = text.get("1.0", tk.END).strip()
    if not code:
        messagebox.showwarning("提示", "请输入 Mermaid 代码")
        return

    # 保存到【脚本所在文件夹】（桌面）
    script_folder = os.path.dirname(os.path.abspath(__file__))
    save_path = os.path.join(script_folder, "mermaid_output.png")

    try:
        mermaid2png(code, save_path)
        messagebox.showinfo("成功", f"✅ 图片已生成到桌面：\n{save_path}")
        if os.name == "nt":
            os.startfile(script_folder)
    except Exception as e:
        messagebox.showerror("错误", f"❌ 生成失败：\n{str(e)}")

# --------------------------
# 主界面
# --------------------------
if __name__ == "__main__":
    check_dependencies()
    
    root = tk.Tk()
    root.title("Mermaid 转图片工具（保存到桌面）")
    root.geometry("850x650")
    root.eval('tk::PlaceWindow . center')

    tk.Label(
        root, text="请输入 Mermaid 代码", font=("微软雅黑", 12, "bold")
    ).pack(pady=8)

    text_frame = tk.Frame(root)
    text_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)
    
    text = tk.Text(text_frame, font=("Consolas", 11), wrap=tk.WORD)
    scroll = tk.Scrollbar(text_frame, command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    
    text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scroll.pack(side=tk.RIGHT, fill=tk.Y)

    tk.Button(
        root,
        text="🔥 生成图片到桌面",
        command=generate,
        bg="#2E86AB",
        fg="white",
        font=("微软雅黑", 11, "bold"),
        padx=20, pady=10,
        relief=tk.FLAT,
        cursor="hand2"
    ).pack(pady=12)

    root.mainloop()