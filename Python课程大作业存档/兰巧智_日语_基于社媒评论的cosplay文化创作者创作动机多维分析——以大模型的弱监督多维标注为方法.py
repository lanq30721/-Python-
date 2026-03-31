#!/usr/bin/env python3
  # -*- coding: utf-8 -*-

  """
  课程项目整理版：
  基于社媒评论的 cosplay 文化创作者创作动机多维分析

  研究流程：
  1. 采集 B 站公开评论文本
  2. 导入小红书人工整理后的结构化样本
  3. 清洗文本
  4. 调用大模型进行弱监督四维标注
  5. 统计、可视化、词频分析
  6. 输出 Excel 与图表

  说明：
  - 已移除 API Key、Cookie、个人路径等敏感信息。
  - 运行前请通过环境变量配置：
    - DEEPSEEK_API_KEY
    - BILIBILI_SESSDATA（可选；仅在需要更多公开评论时使用）
  - 小红书部分为“人工整理后的结构化样本导入”，不涉及自动抓取。
  """

  from __future__ import annotations

  import ast
  import os
  import re
  import time
  from collections import Counter
  from pathlib import Path
  from typing import Dict, List, Optional, Sequence, Tuple

  import jieba
  import matplotlib.pyplot as plt
  import numpy as np
  import pandas as pd
  import requests
  from openai import OpenAI


  # =========================
  # 配置区
  # =========================

  OUTPUT_DIR = Path("outputs")
  API_BASE_URL = "https://api.deepseek.com"
  MODEL_NAME = "deepseek-chat"

  API_KEY_ENV = "DEEPSEEK_API_KEY"
  BILIBILI_COOKIE_ENV = "BILIBILI_SESSDATA"

  REQUEST_TIMEOUT = 15
  REQUEST_INTERVAL = 1.2
  ANNOTATION_INTERVAL = 0.5
  MAX_COMMENT_PAGES = 3
  MAX_COMMENTS_PER_VIDEO = 30
  PROGRESS_EVERY = 10

  DIMENSION_COLUMNS = ["creative", "social", "self", "economic"]
  DIMENSION_LABELS = {
      "creative": "创作导向",
      "social": "社交导向",
      "self": "自我认知",
      "economic": "经济考量",
  }

  STOP_WORDS = {
      "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个", "上",
      "啊", "哈哈", "哈哈哈", "呜呜", "呜", "欸", "哦", "吧", "吗", "呢", "呀",
      "这个", "那个", "感觉", "真的", "非常", "比较", "可能", "老师", "宝子", "大家",
  }

  # 如已有单独整理的小红书文件，可在此填写路径，例如：
  # XHS_INPUT_FILE = Path("data/xiaohongshu_comments.xlsx")
  XHS_INPUT_FILE: Optional[Path] = None

  # 人工筛选的视频源
  BILIBILI_VIDEO_URLS = [
      "https://www.bilibili.com/video/BV1MLhbz9Eck",
      "https://www.bilibili.com/video/BV1yngkzNE5L",
      "https://www.bilibili.com/video/BV1eX4y1H79S",
      "https://www.bilibili.com/video/BV1Yz4y1d7W8",
      "https://www.bilibili.com/video/BV158qrBeEC7",
      "https://www.bilibili.com/video/BV1Db34zqEHu",
      "https://www.bilibili.com/video/BV1wANJzDEw1",
      "https://www.bilibili.com/video/BV1CpdrYeE7w",
      "https://www.bilibili.com/video/BV1NsPQepEVE",
      "https://www.bilibili.com/video/BV1bf421m7UR",
      "https://www.bilibili.com/video/BV1fE4m1X7Sf",
      "https://www.bilibili.com/video/BV1wGabzSEQg",
      "https://www.bilibili.com/video/BV1y1421x7Th",
      "https://www.bilibili.com/video/BV1RS421c72S",
      "https://www.bilibili.com/video/BV1dwngzWEr3",
      "https://www.bilibili.com/video/BV1CpduY5EfC",
      "https://www.bilibili.com/video/BV1s1pietEPT",
      "https://www.bilibili.com/video/BV1NWy6BNEaS",
      "https://www.bilibili.com/video/BV1xf2QY7Edm",
      "https://www.bilibili.com/video/BV1eZ421u7NN",
      "https://www.bilibili.com/video/BV1Fw4m1S7hr",
      "https://www.bilibili.com/video/BV1ZD421w75g",
      "https://www.bilibili.com/video/BV1PZ421q7C4",
      "https://www.bilibili.com/video/BV1Co4y1F7cg",
      "https://www.bilibili.com/video/BV1hXSqBjE9H",
      "https://www.bilibili.com/video/BV1yHaGzBEKt",
      "https://www.bilibili.com/video/BV15c1yB8E1h",
      "https://www.bilibili.com/video/BV13NkdB1ExF",
      "https://www.bilibili.com/video/BV189f8YsEaJ",
      "https://www.bilibili.com/video/BV1n9p2zGEZU",
      "https://www.bilibili.com/video/BV1mABVBGEkE",
      "https://www.bilibili.com/video/BV1MKSYBwEJW",
  ]

  # 小红书部分：人工整理后的结构化样本导入
  DEFAULT_XHS_SAMPLE = [
      {"id": 1, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "这cos的也太敷衍了吧",
  "emotion": "负向", "theme": "作品质量评价"},
      {"id": 2, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "怎么直接把电影里的请来了",
  "emotion": "正向", "theme": "还原度"},
      {"id": 3, "platform": "小红书", "scene": "cosplay", "role_type": "中性", "comment": "但夹着嗓子进女厕会被说当成gay
  赶出来[捂脸R][捂脸R]（别问我咋知道的）", "emotion": "调侃", "theme": "性别与社会规范"},
      {"id": 4, "platform": "小红书", "scene": "日常穿搭", "role_type": "中性", "comment": "哎，我都不出成男，我就普通穿
  搭，上次走错厕所了，男女厕所标志不醒目，我进了男厕所，保洁阿姨刚好还在门口站着呢，都没拦我一点，我175，中性风穿搭[捂脸
  R]", "emotion": "自嘲", "theme": "性别气质"},
      {"id": 5, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "老师看了你的cos我将去补这个
  番。。", "emotion": "正向", "theme": "安利与文化传播"},
      {"id": 6, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "这是我看到的最开心的一条评
  论，有了你这句话我什么都值了", "emotion": "感动", "theme": "创作者反馈"},
      {"id": 7, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "p1看起来真的好享受赛场，搭
  配上文案更是感觉被具象化的野心击中", "emotion": "正向", "theme": "情绪表达与叙事"},
      {"id": 8, "platform": "小红书", "scene": "cosplay", "role_type": "成男", "comment": "5秒钟之内，我得不到这个男人就
  引爆隔壁广西[微笑R][流汗R]", "emotion": "调侃", "theme": "情感投射"},
      {"id": 9, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "感谢大家的喜欢，看见很多人
  在问就统一回复宝子们啦", "emotion": "亲切", "theme": "创作者互动"},
      {"id": 10, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "风是自由的代表，但却有着孤
  独的底色", "emotion": "诗性", "theme": "意象与角色解读"},
      {"id": 11, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "人好看，头发好看，正面的刘
  海很还原，伞也很漂亮，完美，毫不夸张地说这确实是看了很多老师中最还原的一个", "emotion": "高度正向", "theme": "还原
  度"},
      {"id": 12, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "不是，老师你比玉桂狗cos的
  还贴，没开玩笑[哇R]", "emotion": "惊讶", "theme": "跨角色比较"},
      {"id": 13, "platform": "小红书", "scene": "cosplay", "role_type": "成男", "comment": "好伟大的一张脸", "emotion":
  "爱慕", "theme": "颜值崇拜"},
      {"id": 14, "platform": "小红书", "scene": "漫展", "role_type": "不明确", "comment": "想看漂亮小哥哥小姐姐的话，看
  第二天漫展的地址", "emotion": "经验分享", "theme": "圈层文化"},
      {"id": 15, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "关注66莓老师快一年了，一直
  都觉得老师的cos很优秀", "emotion": "支持", "theme": "长期粉丝关系"},
      {"id": 16, "platform": "小红书", "scene": "cosplay", "role_type": "成男", "comment": "这个尼克真的能看出是32岁的尼
  克而不是23的", "emotion": "赞赏", "theme": "角色年龄还原"},
      {"id": 17, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "不看光环都看不出来是花子
  呢", "emotion": "中性", "theme": "角色识别"},
      {"id": 18, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "虚心求教，哪里不像",
  "emotion": "求助", "theme": "角色私设讨论"},
      {"id": 19, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "啊哈哈，我不是那个意思啦，
  只是官皮看多了", "emotion": "缓和", "theme": "粉丝沟通"},
      {"id": 20, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "老师出的花子很可爱很媚，真
  的[点赞R]", "emotion": "正向", "theme": "角色气质"},
      {"id": 21, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "谢谢你[哭惹R]，拍的时候一
  直害怕因为不像被投厕", "emotion": "脆弱", "theme": "创作焦虑"},
      {"id": 22, "platform": "小红书", "scene": "cosplay", "role_type": "成男", "comment": "阳光照在他身上的时候",
  "emotion": "抒情", "theme": "情感投射"},
      {"id": 23, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "我的爱人踹破次元壁来见我了
  [害羞R]", "emotion": "亲密幻想", "theme": "二次元情感"},
      {"id": 24, "platform": "小红书", "scene": "cosplay", "role_type": "不明确", "comment": "希望散宝能永远自由，永远爱
  散宝", "emotion": "祝福", "theme": "角色认同"},
  ]


  # =========================
  # 初始化与工具函数
  # =========================

  def configure_matplotlib() -> None:
      """配置中文字体显示。"""
      plt.rcParams["font.sans-serif"] = ["Arial Unicode MS", "Microsoft YaHei", "SimHei"]
      plt.rcParams["axes.unicode_minus"] = False


  def ensure_output_dir() -> None:
      OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


  def print_section(title: str) -> None:
      print("\n" + "=" * 60)
      print(title)
      print("=" * 60)


  def get_openai_client() -> OpenAI:
      """
      初始化大模型客户端。
      为避免泄露密钥，API Key 通过环境变量传入。
      """
      api_key = os.getenv(API_KEY_ENV, "").strip()
      if not api_key:
          raise RuntimeError(
              f"未检测到环境变量 {API_KEY_ENV}，无法执行大模型标注。"
          )
      return OpenAI(api_key=api_key, base_url=API_BASE_URL, timeout=30.0)


  def build_prompt(text: str) -> str:
      """构造四维动机标注提示词。"""
      return f"""
  你现在扮演一名“语言数据科学理论与Python应用”课程项目写作助手。请根据我提供的研究说明与代码逻辑，把“研究设计与方法”部分改写为更专业、规范、适合课程论文的中文表述。

【研究主题】
基于社媒评论的 cosplay 文化创作者创作动机多维分析：以大模型弱监督多维标注为方法。

【研究对象与材料】
- 平台：Bilibili、小红书
- 语料类型：公开评论区文本
- 数据规模：B 站约 930 条，小红书 24 条
- B 站数据通过公开视频评论接口程序化采集
- 小红书受平台反爬限制，采用人工采样并结构化整理
- 语料仅用于课程研究尝试，遵循最小必要原则，不涉及个人隐私信息存储

【研究流程】
1. 技术环境配置：大模型 API、请求头、中文字体显示等
2. 语料采集：B 站分页抓取评论；小红书人工采样
3. 文本清洗：URL、@、符号去除，分词与停用词过滤
4. 大模型弱监督标注：四维度 0-3 分评分
5. 统计与可视化：均值、总分、标签分布、柱状图、雷达图
6. 词频分析：提取各主导维度下的高频词

【四维分析框架】
A. 创作导向：创作热情、审美追求、还原度、自我实现
B. 社交导向：圈内互动、被认可、同好交流、扩列
C. 自我认知：身份认同、成为角色、自我价值、自我探索
D. 经济考量：流量、变现、接单、商业合作

【你的任务】
请将上述内容整理为课程论文中的“研究设计 / 数据与方法”部分，要求：
1. 用正式学术中文表达，避免口语化
2. 保留我原本的研究动机和平台选择理由
3. 明确说明 B 站抓取与小红书人工采样的差异
4. 强调这是“大模型弱监督标注”，对比严格人工标注
5. 对采集、清洗、评分、统计四个环节分别写清楚
6. 加入必要的研究伦理与方法局限说明
7. 不要夸大技术先进性，不要把课程项目写成正式发表论文
8. 保持“可解释、诚实、专业”的语气

【输出格式】
请输出以下三个小节：
1. 数据来源与样本构成
2. 研究流程与技术实现
3. 方法局限与伦理说明

每个小节控制在 200-350 字左右。
  """.strip()


  def clamp_score(value: int) -> int:
      return max(0, min(3, int(value)))


  def parse_score_response(response_text: str) -> Tuple[List[int], str]:
      """
      解析模型返回的四维分数。
      """
      response_text = (response_text or "").strip()

      try:
          parsed = ast.literal_eval(response_text)
          if isinstance(parsed, (list, tuple)) and len(parsed) == 4:
              return [clamp_score(x) for x in parsed], "literal_eval"
      except (ValueError, SyntaxError, TypeError):
          pass

      match = re.search(r"\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\]", response_text)
      if match:
          return [clamp_score(x) for x in match.groups()], "regex_bracket"

      match = re.search(r"(\d+)\D+(\d+)\D+(\d+)\D+(\d+)", response_text.replace(" ", ""))
      if match:
          return [clamp_score(x) for x in match.groups()], "regex_fallback"

      return [0, 0, 0, 0], "parse_failed"



  # 数据采集与导入


  def build_bilibili_headers(sessdata: str = "") -> Dict[str, str]:
      """
      构造请求头。

      """
      headers = {
          "User-Agent": (
              "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
          ),
          "Referer": "https://www.bilibili.com",
      }
      if sessdata:
          cookie_value = sessdata if "SESSDATA=" in sessdata else f"SESSDATA={sessdata}"
          headers["Cookie"] = cookie_value
      return headers


  def extract_bvid(video_url: str) -> str:
      match = re.search(r"/video/(BV[0-9A-Za-z]+)", video_url)
      return match.group(1) if match else ""


  def get_bilibili_aid(bvid: str, headers: Dict[str, str]) -> Optional[int]:
      """
      由 BV 号解析视频 aid。
      原始代码直接将 BV 号传入评论接口，存在无法稳定获取评论的问题。
      """
      try:
          response = requests.get(
              "https://api.bilibili.com/x/web-interface/view",
              params={"bvid": bvid},
              headers=headers,
              timeout=REQUEST_TIMEOUT,
          )
          response.raise_for_status()
          data = response.json()
          if data.get("code") != 0:
              print(f"  解析 aid 失败：{data.get('message', '未知错误')}")
              return None
          aid = data.get("data", {}).get("aid")
          return int(aid) if aid is not None else None
      except Exception as exc:
          print(f"  解析 aid 出错：{exc}")
          return None


  def crawl_bilibili_comments(video_url: str, max_comments: int = 30, sessdata: str = "") -> List[str]:
      """
      采集 B 站公开视频评论。
      方法局限/待改进：
      1. 评论可见性受平台接口与登录状态影响。
      2. 样本来源为人工筛选视频，不属于随机抽样。
      """
      bvid = extract_bvid(video_url)
      if not bvid:
          print(f"  无法识别视频链接：{video_url}")
          return []

      headers = build_bilibili_headers(sessdata)
      aid = get_bilibili_aid(bvid, headers)
      if aid is None:
          return []

      print(f"  采集 {bvid} ...")

      all_comments: List[str] = []
      page = 1

      while len(all_comments) < max_comments and page <= MAX_COMMENT_PAGES:
          try:
              time.sleep(REQUEST_INTERVAL)

              response = requests.get(
                  "https://api.bilibili.com/x/v2/reply",
                  params={
                      "type": 1,
                      "oid": aid,
                      "sort": 2,
                      "pn": page,
                      "ps": 20,
                  },
                  headers=headers,
                  timeout=REQUEST_TIMEOUT,
              )
              response.raise_for_status()
              data = response.json()

              if data.get("code") != 0:
                  print(f"    评论接口返回异常：{data.get('message', '未知错误')}")
                  break

              replies = data.get("data", {}).get("replies", [])
              if not replies:
                  print(f"    第 {page} 页无更多评论")
                  break

              new_count = 0
              for reply in replies:
                  if len(all_comments) >= max_comments:
                      break
                  comment = reply.get("content", {}).get("message", "").strip()
                  if len(comment) >= 3:
                      all_comments.append(comment)
                      new_count += 1

              print(f"    第 {page} 页新增 {new_count} 条，累计 {len(all_comments)} 条")
              page += 1

          except Exception as exc:
              print(f"    第 {page} 页采集失败：{exc}")
              break

      print(f"    完成，共获得 {len(all_comments)} 条有效评论")
      return all_comments


  def collect_bilibili_comments(
      video_urls: Sequence[str],
      max_comments_per_video: int = 30,
      sessdata: str = "",
  ) -> pd.DataFrame:
      """汇总 B 站评论数据为 DataFrame。"""
      records: List[Dict[str, str]] = []

      for url in video_urls:
          comments = crawl_bilibili_comments(
              video_url=url,
              max_comments=max_comments_per_video,
              sessdata=sessdata,
          )
          for comment in comments:
              records.append(
                  {
                      "platform": "B站",
                      "source": url,
                      "comment": comment,
                  }
              )

      if not records:
          return pd.DataFrame(columns=["platform", "source", "comment"])

      return pd.DataFrame(records)


  def load_xhs_data(file_path: Optional[Path] = None) -> pd.DataFrame:
      """
      导入小红书结构化样本。
     #此部分为人工整理后的样本导入，不涉及自动抓取。
      """
      if file_path and file_path.exists():
          suffix = file_path.suffix.lower()
          if suffix == ".xlsx":
              df = pd.read_excel(file_path)
          elif suffix == ".csv":
              df = pd.read_csv(file_path)
          elif suffix == ".json":
              df = pd.read_json(file_path)
          else:
              raise ValueError(f"暂不支持的小红书数据格式：{suffix}")
      else:
          df = pd.DataFrame(DEFAULT_XHS_SAMPLE)

      if "comment" not in df.columns:
          raise ValueError("小红书数据缺少 comment 列。")

      df = df.copy()
      df["platform"] = "小红书"
      if "source" not in df.columns:
          df["source"] = "人工整理样本"

      return df


  # 文本清洗

  def clean_text(text: str) -> List[str]:
      """
      文本清洗与分词。
      该步骤主要服务于词频统计，不改变原始评论文本。
      """
      if not isinstance(text, str):
          return []

      text = text.strip()
      if not text:
          return []

      text = re.sub(r"http\S+|www\.\S+", " ", text)
      text = re.sub(r"@\S+", " ", text)
      text = re.sub(r"\[[^\]]+\]", " ", text)  # 处理平台表情标记，如 [捂脸R]
      text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", " ", text)
      text = re.sub(r"\s+", " ", text).strip()

      words = list(jieba.cut(text))
      words = [
          word for word in words
          if word not in STOP_WORDS
          and len(word) > 1
          and not word.isdigit()
      ]
      return words


  # 大模型标注


  def annotate_comments(df: pd.DataFrame, client: OpenAI, platform_name: str) -> pd.DataFrame:
      """
      调用大模型对评论进行四维弱监督标注。
      """
      if df.empty:
          return df.copy()

      annotated_df = df.copy()

      creative_scores: List[int] = []
      social_scores: List[int] = []
      self_scores: List[int] = []
      economic_scores: List[int] = []
      raw_outputs: List[str] = []
      parse_statuses: List[str] = []

      print(f"\n开始对 {platform_name} 评论进行四维标注，共 {len(annotated_df)} 条。")

      for idx, text in enumerate(annotated_df["comment"].fillna("").astype(str), start=1):
          if not text.strip():
              scores = [0, 0, 0, 0]
              raw_text = ""
              status = "empty_comment"
          else:
              try:
                  response = client.chat.completions.create(
                      model=MODEL_NAME,
                      messages=[{"role": "user", "content": build_prompt(text)}],
                      temperature=0.1,
                  )
                  raw_text = (response.choices[0].message.content or "").strip()
                  scores, status = parse_score_response(raw_text)
              except Exception as exc:
                  raw_text = f"API_ERROR: {exc}"
                  scores = [0, 0, 0, 0]
                  status = "request_failed"

          creative_scores.append(scores[0])
          social_scores.append(scores[1])
          self_scores.append(scores[2])
          economic_scores.append(scores[3])
          raw_outputs.append(raw_text)
          parse_statuses.append(status)

          if idx % PROGRESS_EVERY == 0 or idx == len(annotated_df):
              print(f"  已处理 {idx}/{len(annotated_df)} 条")
          time.sleep(ANNOTATION_INTERVAL)

      annotated_df["creative"] = creative_scores
      annotated_df["social"] = social_scores
      annotated_df["self"] = self_scores
      annotated_df["economic"] = economic_scores
      annotated_df["annotation_raw"] = raw_outputs
      annotated_df["annotation_status"] = parse_statuses
      annotated_df["total_score"] = annotated_df[DIMENSION_COLUMNS].sum(axis=1)
      annotated_df["main_label"] = annotated_df.apply(get_main_label, axis=1)

      return annotated_df


  def get_main_label(row: pd.Series) -> str:
      """
      返回得分最高的主标签。
      方法局限/待改进：
      若出现并列最高分，此处按字典顺序返回第一个维度，
      正式研究中可进一步设计“并列标签”或人工复核机制。
      """
      scores = {
          "创作导向": row["creative"],
          "社交导向": row["social"],
          "自我认知": row["self"],
          "经济考量": row["economic"],
      }
      return max(scores, key=scores.get)



  # 统计与可视化

  def print_basic_statistics(df: pd.DataFrame, platform_name: str) -> None:
      if df.empty:
          print(f"{platform_name} 数据为空，跳过统计。")
          return

      print_section(f"{platform_name} 统计结果")
      for column in DIMENSION_COLUMNS:
          print(f"{DIMENSION_LABELS[column]}平均分: {df[column].mean():.2f}")

      print("\n主要标签分布：")
      label_counts = df["main_label"].value_counts()
      for label, count in label_counts.items():
          percent = count / len(df) * 100
          print(f"{label}: {count} 条 ({percent:.1f}%)")


  def plot_dimension_bar(df: pd.DataFrame, platform_key: str, platform_name: str) -> None:
      if df.empty:
          return

      totals = df[DIMENSION_COLUMNS].sum()
      labels = [DIMENSION_LABELS[col] for col in DIMENSION_COLUMNS]
      colors = ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4"]

      plt.figure(figsize=(10, 6))
      bars = plt.bar(labels, totals.values, color=colors)
      plt.ylabel("总分", fontsize=12)
      plt.title(f"{platform_name}评论各维度总分对比", fontsize=14, pad=18)

      for bar in bars:
          height = bar.get_height()
          plt.text(
              bar.get_x() + bar.get_width() / 2,
              height + 1,
              f"{int(height)}",
              ha="center",
              va="bottom",
              fontsize=10,
          )

      plt.xticks(rotation=15)
      plt.tight_layout()
      plt.savefig(OUTPUT_DIR / f"{platform_key}_dimension_bar.png", dpi=300, bbox_inches="tight")
      plt.close()


  def plot_dimension_radar(df: pd.DataFrame, platform_key: str, platform_name: str) -> None:
      if df.empty:
          return

      values = df[DIMENSION_COLUMNS].mean().values
      labels = [DIMENSION_LABELS[col] for col in DIMENSION_COLUMNS]

      angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False)
      values = np.concatenate([values, [values[0]]])
      angles = np.concatenate([angles, [angles[0]]])

      plt.figure(figsize=(8, 8))
      ax = plt.subplot(111, polar=True)
      ax.plot(angles, values, "o-", linewidth=2, markersize=6)
      ax.fill(angles, values, alpha=0.25)

      ax.set_thetagrids(angles[:-1] * 180 / np.pi, labels, fontsize=11)
      ax.set_ylim(0, 3)
      ax.set_title(f"{platform_name}评论各维度平均分雷达图", fontsize=14, pad=25)

      for angle, value in zip(angles[:-1], values[:-1]):
          ax.text(angle, value + 0.08, f"{value:.2f}", ha="center", va="center", fontsize=10)

      plt.tight_layout()
      plt.savefig(OUTPUT_DIR / f"{platform_key}_dimension_radar.png", dpi=300, bbox_inches="tight")
      plt.close()


  def export_word_frequency(df: pd.DataFrame, platform_key: str, platform_name: str, top_n: int = 8) -> None:
      """
      按主标签进行词频统计。
      """
      if df.empty:
          return

      print_section(f"{platform_name} 各维度词频分析")
      records: List[Dict[str, object]] = []

      for label_name in DIMENSION_LABELS.values():
          texts = df.loc[df["main_label"] == label_name, "comment"].astype(str).tolist()

          if len(texts) < 3:
              print(f"{label_name}: 数据不足，跳过")
              continue

          all_words: List[str] = []
          for text in texts:
              all_words.extend(clean_text(text))

          if not all_words:
              print(f"{label_name}: 无有效词项")
              continue

          word_freq = Counter(all_words)
          top_items = word_freq.most_common(top_n)

          print(f"\n【{label_name}】({len(texts)} 条评论)")
          for word, freq in top_items:
              print(f"  {word}: {freq} 次")

          for word, freq in top_items:
              records.append(
                  {
                      "platform": platform_name,
                      "main_label": label_name,
                      "word": word,
                      "frequency": freq,
                  }
              )

      if records:
          pd.DataFrame(records).to_excel(
              OUTPUT_DIR / f"{platform_key}_word_frequency.xlsx",
              index=False,
          )


  def save_labeled_data(df: pd.DataFrame, platform_key: str) -> None:
      if df.empty:
          return
      df.to_excel(OUTPUT_DIR / f"{platform_key}_labeled_comments.xlsx", index=False)


  def analyze_platform(df: pd.DataFrame, platform_key: str, platform_name: str, client: OpenAI) -> pd.DataFrame:
      if df.empty:
          print(f"{platform_name} 无有效数据，跳过。")
          return df.copy()

      annotated_df = annotate_comments(df, client, platform_name)
      save_labeled_data(annotated_df, platform_key)
      print_basic_statistics(annotated_df, platform_name)
      plot_dimension_bar(annotated_df, platform_key, platform_name)
      plot_dimension_radar(annotated_df, platform_key, platform_name)
      export_word_frequency(annotated_df, platform_key, platform_name)
      return annotated_df


  def compare_platforms(platform_results: Dict[str, pd.DataFrame]) -> None:
      """生成平台均值对比表与对比图。"""
      if len(platform_results) < 2:
          return

      rows: List[Dict[str, object]] = []
      for platform_name, df in platform_results.items():
          row = {"platform": platform_name}
          for column in DIMENSION_COLUMNS:
              row[DIMENSION_LABELS[column]] = df[column].mean()
          rows.append(row)

      comparison_df = pd.DataFrame(rows)
      comparison_df.to_excel(OUTPUT_DIR / "platform_comparison_summary.xlsx", index=False)

      plot_df = comparison_df.set_index("platform")
      plot_df.plot(kind="bar", figsize=(10, 6))
      plt.ylabel("平均分")
      plt.title("B站与小红书四维动机平均分对比")
      plt.xticks(rotation=0)
      plt.legend(title="维度")
      plt.tight_layout()
      plt.savefig(OUTPUT_DIR / "platform_comparison_bar.png", dpi=300, bbox_inches="tight")
      plt.close()




  def main() -> None:
      configure_matplotlib()
      ensure_output_dir()

      print_section("Cosplay 评论多维分析程序")
      client = get_openai_client()

      sessdata = os.getenv(BILIBILI_COOKIE_ENV, "").strip()

      print_section("A. 采集并分析 B站评论")
      df_bilibili_raw = collect_bilibili_comments(
          video_urls=BILIBILI_VIDEO_URLS,
          max_comments_per_video=MAX_COMMENTS_PER_VIDEO,
          sessdata=sessdata,
      )
      print(f"B站原始评论数：{len(df_bilibili_raw)}")

      print_section("B. 导入并分析 小红书样本")
      df_xhs_raw = load_xhs_data(XHS_INPUT_FILE)
      print(f"小红书原始评论数：{len(df_xhs_raw)}")

      platform_results: Dict[str, pd.DataFrame] = {}

      if not df_bilibili_raw.empty:
          platform_results["B站"] = analyze_platform(
              df_bilibili_raw,
              platform_key="bilibili",
              platform_name="B站",
              client=client,
          )

      if not df_xhs_raw.empty:
          platform_results["小红书"] = analyze_platform(
              df_xhs_raw,
              platform_key="xiaohongshu",
              platform_name="小红书",
              client=client,
          )

      if platform_results:
          combined_df = pd.concat(platform_results.values(), ignore_index=True)
          combined_df.to_excel(OUTPUT_DIR / "combined_labeled_comments.xlsx", index=False)

      print_section("C. 平台对比分析")
      compare_platforms(platform_results)

      print("\n输出文件已保存至:", OUTPUT_DIR.resolve())


  if __name__ == "__main__":
      main()