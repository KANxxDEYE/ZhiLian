#  关于我
   
首先我并不会开发 这个软件的诞生也是一次无聊的小测试 由我全程向GPT6.3许愿完成他的作用和我的想法是可以通过识别我屏幕上的题目来完成自动解题答题之类的
但是因为我技术和理解都有限现在只完成了网页一种情况的适配还有很多很多不足在此我恳请各位大佬不要喷我骂我我会用课余时间慢慢完成它 同时我也希望也欢迎大佬来给我提出意见和帮我修改 谢谢各位



# 知练 ZhiLian 5.3.1

Windows 桌面练习工具。选择浏览器或桌面窗口，先在本地读取题目，再按需调用兼容 Chat Completions 的模型获取解析或填写答案。

**[下载 Windows x64 版](https://github.com/KANxxDEYE/ZhiLian/releases/latest)** · [更新记录](CHANGELOG.md) · [反馈问题](https://github.com/KANxxDEYE/ZhiLian/issues)

## 第一次使用

1. 从 Releases 下载 `ZhiLian.exe`，无需安装 Python。使用视觉识别时请确保系统已安装对应的 Windows OCR 语言包。
2. 可先下载源码并解压，用 Edge 或 Chrome 打开 [综合练习.html](综合练习.html)。点击工作台预览区的「选择练习窗口」，或从顶部下拉框搜索窗口名称。重名时可用编号区分。
3. 点击「本地识别」核对题干和选项，这一步不调用模型。
4. 在「模型中心」填写服务商、接口根地址和模型 ID。按服务商要求填写密钥，测试后保存。支持本地 Ollama 和兼容服务。
5. 先点「只看解析」，确认结果后再设定题数并开始。**按 F8 停止**，已发出的请求可能稍后才返回。

长按侧栏前三个导航项约 0.3 秒可上下拖动，松手切换，按 Esc 取消。模型配置沿用原有存储位置。

## 选择识别方式

| 使用场景 | 设置 | 说明 |
| --- | --- | --- |
| 标准单选、多选、判断、行内填空和简答 | 优先读取标准控件 | 通过 Windows UI Automation 读取题干及选项，支持可写的空白答题框 |
| Edge 或 Chrome 在后台运行 | 网页后台模式 | 保持标签页选中、窗口未最小化。支持同一文档内切题，无法核实时停止 |
| 自绘选项、长页和需要看图的题目 | 关闭后台模式与控件优先 | 用 Windows Graphics Capture 截取窗口，配合 OCR 或视觉模型。前台模式可能移动鼠标和滚动页面 |

仅在本人有权操作且允许自动化的练习环境中使用。程序不会主动交卷，部分网页可能在选择后立即提交单题。建议先用样题验证。模型可能答错，识别结果也受页面布局、缩放和遮挡影响。

## 隐私与配置

- 控件模式发送提取的题目文字。视觉模型在截图模式下可能收到窗口内容区截图或拼接长图。使用外部服务前，请移开含个人信息的内容。
- 配置位于 `%LOCALAPPDATA%\ZhiLian\models.dat`，由当前 Windows 用户的 DPAPI 加密保存。请勿上传密钥、配置文件或含敏感信息的截图。
- 模型服务可能收费。请先核对接口地址及服务商的计费和数据处理方式。

## 从源码运行

使用 Windows x64、Python 3.13（含 Tk）和 .NET Framework 4.x 的 C# 编译器。在仓库根目录运行以下 PowerShell 命令。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\controls.bat
.\.venv\Scripts\python.exe -X utf8 studio5.py
```

## 测试与打包

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest
.\build.bat
```

当前版本生成 `dist\V5.3.1\ZhiLian.exe`。离线测试使用模拟响应。另可运行 `judge_test.py`、`inline_test.py`、`next_test.py` 或 `browser_stress.py`。这些脚本会打开本机 Edge 和 Chrome 的样题窗口，执行实际控件操作，结束时关闭测试窗口。建议两个浏览器分开运行。

反馈问题时请注明 Windows 和浏览器版本、页面缩放、所用模式，以及脱敏后的错误信息。

## 界面与浏览器验证

使用项目虚拟环境分别运行 `popup_check.py`、`nav_check.py`、`ui_check5.py` 和 `ui_scan5.py`。前面三项使用模拟配置，最后一项会打开本地桌面样题。`progress_cards_test.py` 在 Edge 和 Chrome 打开本地进度卡片页，验证选项识别、翻页和停止行为。测试使用模拟答案，不需要 API Key。
