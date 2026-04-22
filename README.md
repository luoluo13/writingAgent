# AI 写作强化框架 - 小说创作辅助系统

这是一个基于 DeepSeek API 的小说创作辅助工具。

## 核心功能
- **身份锚定**: 设置角色、世界观和风格。
- **双模式创作**: 
  - 自由模式 (High Temperature)
  - 定向模式 (收敛算法，支持指令贴合)
- **对话评分**: AI 生成内容评分，影响后续生成偏好。
- **特征提取**: 自动分析章节主题、情感和风格。
- **阅读器**: 内置无限章节存储与阅读功能。

## 快速开始

1. **安装依赖**:
   ```bash
   pip install -r requirements.txt
   ```

2. **配置 API**:
   编辑根目录下的 `api.json`，填入你的 DeepSeek API Key。当前已配置为使用最新模型与特定 Base URL (`https://api.deepseek.com/v3.2_speciale_expires_on_20251215`)。

3. **侧边菜单与系统提示词**:
   点击左上角的菜单按钮可展开侧边栏。你可以在此处配置：
   - **全局系统提示词**: 定义 AI 的底层人格和创作规范。
   - **身份锚定**: 设置具体的角色、世界观和风格。
   - **阅读器入口**: 快速跳转到小说阅读器。

4. **运行程序**:
   ```bash
   python main.py
   ```
   访问 `http://localhost:8000` 开始创作。
   访问 `http://localhost:8000/reader.html` 阅读小说。

## 项目结构
- `main.py`: 后端入口与 API。
- `database.py`: 数据库管理。
- `generation.py`: AI 生成逻辑。
- `feature_extractor.py`: 内容特征提取。
- `preference.py`: 用户偏好计算。
- `convergence.py`: 定向模式收敛管理。
- `static/`: 前端界面。
