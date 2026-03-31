# Cosplay Creator Motivation Analysis

基于社媒评论的 cosplay 文化创作者创作动机多维分析，以大模型弱监督多维标注为核心方法。该项目面向课程研究场景，围绕 B 站公开评论与小红书人工整理样本，构建了一条从数据采集、文本清洗、弱监督标注，到统计分析、可视化和结果导出的完整流程。

## 1. What Problem This Project Solves

围绕 cosplay 文化创作者，研究者通常很难回答两个问题：

- 社媒评论里到底反映了哪些“创作动机”线索，而不只是情绪好坏？
- 当样本量上升时，如何在有限时间内完成结构化标注，而不完全依赖高成本人工编码？

这个项目解决的是一个典型的数字人文 / 计算传播学小型研究问题：把原本分散、口语化、平台风格差异明显的评论文本，转成可比较、可统计、可视化的多维标签数据。项目用大模型做弱监督评分，不把它包装成“自动真理判定器”，而是把它作为一个降低初始标注成本、帮助形成分析框架的研究辅助工具。

## 2. The Core Product Idea

核心产品思路可以概括为：

`社媒评论采集/导入 -> 文本清洗 -> 大模型四维弱监督打分 -> 生成标签、统计图表和 Excel 结果`

项目把 cosplay 创作者动机拆成四个维度：

- `creative`：创作导向
- `social`：社交导向
- `self`：自我认知
- `economic`：经济考量

对每条评论，系统调用大模型输出一个四维 `0-3` 分值数组，再计算总分和主标签，最终形成跨平台的研究结果。它本质上不是内容平台产品，而是一套面向研究汇报和课程论文写作的轻量分析工作流。

## 3. Key Product Features

- `B站评论采集`：通过 B 站公开视频接口分页抓取评论，支持从视频 URL 提取 `BV` 号，再解析 `aid` 后请求评论接口。
- `小红书样本导入`：不做自动抓取，支持导入人工整理的结构化样本，也内置了默认示例数据。
- `文本清洗与分词`：去除 URL、@ 提及、平台表情标记和噪声字符，使用 `jieba` 分词并结合停用词过滤。
- `大模型弱监督标注`：调用 DeepSeek 兼容 OpenAI SDK 的聊天接口，对每条评论进行四维评分，并保存原始返回与解析状态。
- `主标签归纳`：根据四维得分自动生成每条评论的主导动机标签。
- `统计输出`：计算平台内各维度均值、总分和主标签分布。
- `可视化输出`：生成各平台的柱状图、雷达图，以及 B 站和小红书的跨平台对比图。
- `词频分析`：按主标签分组，提取高频词并导出 Excel。
- `结果落盘`：保存平台级标注数据、跨平台汇总表和词频结果，适合直接进入课程论文或汇报材料整理阶段。

## 4. Actual Tech Stack and Implementation Details

### Runtime and Libraries

- `Python 3`
- `pandas`：结构化数据处理与 Excel 导出
- `requests`：调用 B 站公开接口
- `openai`：通过 OpenAI 兼容 SDK 访问 DeepSeek 模型接口
- `jieba`：中文分词
- `matplotlib`：柱状图、雷达图、平台对比图
- `numpy`：雷达图角度和数组计算
- `pathlib` / `collections.Counter` / `re` / `ast`：文件路径、词频统计、文本清洗、返回值解析

### Model and API Layer

- API Base URL：`https://api.deepseek.com`
- Model Name：`deepseek-chat`
- 认证方式：环境变量 `DEEPSEEK_API_KEY`
- 可选平台凭证：环境变量 `BILIBILI_SESSDATA`

### Data Pipeline

#### 1. Bilibili collection

- 输入是人工筛选的视频 URL 列表 `BILIBILI_VIDEO_URLS`
- 先用正则提取 `BV` 号
- 再请求 `https://api.bilibili.com/x/web-interface/view` 获取 `aid`
- 随后请求 `https://api.bilibili.com/x/v2/reply` 拉取公开评论
- 支持分页、节流、异常捕获和最大评论数限制

#### 2. Xiaohongshu import

- 如果提供 `XHS_INPUT_FILE`，支持导入 `xlsx / csv / json`
- 如果未提供文件，则使用脚本内置的 `DEFAULT_XHS_SAMPLE`
- 该部分明确采用“人工整理样本导入”，不是自动爬取

#### 3. Text preprocessing

- 过滤 URL、@ 用户、方括号表情标记和非中英文数字字符
- 使用 `jieba.cut()` 分词
- 基于 `STOP_WORDS` 做停用词过滤
- 过滤长度过短词项和纯数字

#### 4. Weakly supervised annotation

- `build_prompt()` 负责构造统一提示词
- `annotate_comments()` 逐条调用大模型接口
- `parse_score_response()` 用三层策略解析模型输出：
- `ast.literal_eval`
- 方括号数组正则
- 宽松数字正则兜底
- 解析失败时回退为 `[0, 0, 0, 0]`

#### 5. Analysis and export

- `get_main_label()` 选取得分最高维度为主标签
- `print_basic_statistics()` 输出均值和标签分布
- `plot_dimension_bar()` 生成维度总分柱状图
- `plot_dimension_radar()` 生成维度均值雷达图
- `export_word_frequency()` 生成按主标签划分的高频词结果
- `compare_platforms()` 输出平台间均值对比表和对比柱状图
- 所有结果统一导出到 `outputs/`

### Current Limitations

- 这是研究脚本，不是生产级数据平台
- 样本来源不是严格随机抽样
- 小红书部分依赖人工整理样本
- 并列最高分时，主标签按既定顺序取第一个维度
- 大模型评分具有启发性和弱监督属性，不等同于人工金标准标注

## 5. UI Layout and Interaction Design

这个项目没有 Web 前端或桌面 GUI，它的交互设计是“命令行分段流程 + 文件输出界面”。

### Console flow

程序启动后，控制台按研究流程分成几个清晰区块：

- `Cosplay 评论多维分析程序`
- `A. 采集并分析 B站评论`
- `B. 导入并分析 小红书样本`
- `C. 平台对比分析`

每个阶段都会输出当前进度，例如：

- 当前抓取的是哪一个视频
- 第几页新增了多少评论
- 大模型标注已处理到第几条
- 某个平台的均值和主标签分布

这种设计更接近研究脚本常见的“可追踪批处理交互”，优先保证流程透明度和调试便利性，而不是追求复杂前端体验。

### Output-oriented interface

用户真正消费结果的“界面”是 `outputs/` 目录中的文件：

- `*_labeled_comments.xlsx`
- `*_word_frequency.xlsx`
- `*_dimension_bar.png`
- `*_dimension_radar.png`
- `platform_comparison_summary.xlsx`
- `platform_comparison_bar.png`
- `combined_labeled_comments.xlsx`

因此，这个项目的交互重点不在实时操作，而在于让研究者运行一次脚本后，获得可直接用于论文写作、汇报展示和进一步人工复核的结构化结果。

## Project Structure

```text
.
├─ README.md
├─ requirements.txt
└─ 兰巧智_日语_基于社媒评论的cosplay文化创作者创作动机多维分析——以大模型的弱监督多维标注为方法.py
```

运行脚本后会在本地自动生成 `outputs/` 目录，用于保存标注结果、Excel 表格和可视化图表。该目录属于运行产物，不默认纳入仓库版本管理。

## Quick Start

### 1. Set environment variables

```powershell
$env:DEEPSEEK_API_KEY="your_api_key"
$env:BILIBILI_SESSDATA="your_sessdata"
```

`BILIBILI_SESSDATA` 是可选项，仅在需要更多公开评论或接口访问更稳定时使用。

### 2. Install dependencies

```bash
pip install pandas requests openai jieba matplotlib numpy openpyxl
```

### 3. Run

```bash
python "兰巧智_日语_基于社媒评论的cosplay文化创作者创作动机多维分析——以大模型的弱监督多维标注为方法.py"
```

### 4. Check outputs

运行结束后，到 `outputs/` 目录查看 Excel 和图表文件。

## Positioning

这是一个面向课程项目和研究训练的分析原型，重点在于：

- 把非结构化评论转成可分析的多维数据
- 用大模型降低初始标注成本
- 保持方法诚实、可解释、便于复核

如果后续要把它发展成真正的产品，下一步更合理的方向是：

- 增加人工复核界面
- 支持批量提示词版本管理
- 增加标注一致性评估
- 把输出整理成可交互 dashboard
