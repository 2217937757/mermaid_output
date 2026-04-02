# Mermaid 转图片工具

一个基于 Playwright 的 Mermaid 流程图转图片工具，支持可视化编辑和导出。

## ✨ 功能特性

- 🎨 **实时转换**：输入 Mermaid 代码即可生成图片
- 💾 **自动保存**：图片自动保存到本地
- 🔧 **依赖自检**：自动检测并安装缺失的依赖
- 🖥️ **跨平台**：支持 Windows、Linux、macOS
- ⚙️ **自定义选项**：支持自定义文件名和选择是否自动打开文件夹
- 🎯 **居中显示**：主窗口和对话框均自动居中
- 📊 **详细日志**：同时输出到控制台和日志文件

## 📦 安装要求

### 系统要求
- Python 3.7+
- Tkinter (Python GUI 库)
- Playwright

### 自动安装
首次运行时会自动安装以下依赖：
1. `playwright` Python 包
2. Chromium 浏览器内核

### 手动安装（可选）
```bash
# 安装 playwright
pip install playwright

# 安装浏览器内核
playwright install chromium
```

## 🚀 使用方法

### 运行程序
```bash
python mermaid_output.py
```

### 基本操作
1. 在文本框中输入 Mermaid 代码
2. 点击"生成图片到桌面"按钮
3. 在弹出的对话框中设置：
   - **输出文件名**：自定义文件名（不含扩展名）
   - **自动打开文件夹**：勾选后生成完毕自动打开文件夹
4. 点击"确定"开始生成
5. 等待图片生成完成

### 示例代码
```mermaid
graph TD
    A[开始] --> B[输入 Mermaid 代码]
    B --> C[点击生成按钮]
    C --> D[获取图片]
    D --> E[结束]
```

## 📁 文件说明

- `mermaid_output.py` - 主程序文件
- `mermaid_output.png` - 生成的输出图片示例
- `mermaid_output_*.png` - 实际生成的图片（带时间戳）
- `mermaid_converter.log` - 运行日志文件
- `README.md` - 说明文档

## ⚠️ 注意事项

1. **首次运行**：需要下载 Chromium 浏览器（约 100MB），请保持网络连接
2. **网络要求**：需要访问 jsdelivr CDN 加载 Mermaid 库
3. **防火墙**：某些情况下需要允许 Python 访问网络
4. **输出路径**：默认输出到脚本所在目录
5. **文件名格式**：`自定义文件名_YYYYMMDD_HHMMSS.png`
6. **日志文件**：会在同目录下生成 `mermaid_converter.log` 便于调试

## 🛠️ 技术栈

- **GUI 框架**：Tkinter
- **渲染引擎**：Playwright + Chromium
- **图表库**：Mermaid.js (v10)
- **语言**：Python 3

## 📝 常见问题

### Q: 生成失败怎么办？
A: 检查网络连接，确保能访问 jsdelivr.net，查看日志文件 `mermaid_converter.log` 获取详细错误信息

### Q: 浏览器启动失败？
A: 重新运行 `playwright install chromium`

### Q: 如何修改输出路径？
A: 修改代码中 `generate()` 函数的 `save_path` 变量

### Q: 支持哪些 Mermaid 图表类型？
A: 支持 graph、flowchart、sequenceDiagram、classDiagram、stateDiagram、erDiagram、journey、gantt、pie、quadrantChart、requirementDiagram、gitGraph、C4Context、mindmap 等

### Q: 日志文件在哪里？
A: 与脚本在同一目录下，文件名为 `mermaid_converter.log`

### Q: 可以取消生成吗？
A: 在弹出选项对话框时，点击"取消"按钮或按 Esc 键即可取消

## 📄 许可证

MIT License

## 👤 作者

GitHub: [@2217937757](https://github.com/2217937757)

---

💡 **提示**：欢迎提交 Issue 和 Pull Request 来改进这个工具！
