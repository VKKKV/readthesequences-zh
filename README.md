# Rationality: From AI to Zombies — 中英对照复刻

`readthesequences.com` 的静态复刻 + 逐段中译。原文：Eliezer Yudkowsky；编辑：Rob Bensinger；CC BY-NC-SA 3.0。非官方项目。

## 状态

- 380 个内容页 + `Contents.html`：343 篇文章、26 个序列、6 本书；`data/en/` 382 个 JSON（含 2 个 redirect），`data/zh/` 379 个，Bibliography 缺译。
- 段落匹配 8,692 / 9,893（87.9%）；复刻站只注入 `<p>`，534 个非段落译文和 Glossary 的 170 条定义未显示。逐页报告在 `data/reports/alignment.json`。
- 字体为 EB Garamond、Source Sans 3、Courier Prime（OFL）；商业字体与整站 zip 不随仓库分发。

## 运行

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd site && python3 -m http.server 8765
```

打开 http://127.0.0.1:8765/。站点使用 `.html` 后缀；无后缀 URL 需要额外的 rewrite 规则。

## 重建

```bash
.venv/bin/python scripts/inject_all.py
.venv/bin/python scripts/check_zh.py --all
.venv/bin/python scripts/verify_site.py
```

## 部署

- https://vkkkv.github.io/readthesequences-zh/
- GitHub Actions：`.github/workflows/pages.yml`，发布 `site/`。

## 翻译

- 块数、顺序、`t` 与 `data/en/<slug>.json` 一致；不合并、不拆分、不增删块。
- 保留 `*斜体*`、`**粗体**`、`[文字][12]`、`[文字](url)`、`` `code` ``、URL、数学符号。
- 引用标记的数量与顺序一致；脚注文本翻译，`[↩][n]` 原样保留。
- 术语按下表；首次出现可括注英文，之后统一。人名首现用「中文名(English Name)」，之后用中文；书名、作品名保留英文斜体，必要时括注中文。
- 数学符号、变量、公式、代码、URL 不译；引用标记紧贴前句标点，不加空格。
- 书面中文，保留第一人称、讽刺与修辞；避免口语、网络流行语和“笔者”“我们”滥用；全角标点，数字与英文词两侧留空格。
- 只写 `data/zh/`，不改 `data/en/`、`site/`、`scripts/`；每篇跑 `.venv/bin/python scripts/check_zh.py <slug>` 直到 `failed=0`。

## 术语

| English                           | 中文         |
| --------------------------------- | ------------ |
| rationality                       | 理性         |
| epistemic rationality             | 认识论理性   |
| instrumental rationality          | 工具理性     |
| Bayesian                          | 贝叶斯(的)   |
| Bayes's theorem                   | 贝叶斯定理   |
| prior                             | 先验         |
| likelihood                        | 似然         |
| posterior                         | 后验         |
| belief                            | 信念         |
| evidence                          | 证据         |
| bias                              | 偏差         |
| cognitive bias                    | 认知偏差     |
| heuristic                         | 启发式       |
| availability heuristic            | 可得性启发式 |
| affect heuristic                  | 情感启发式   |
| anchoring and adjustment          | 锚定与调整   |
| priming                           | 启动效应     |
| halo effect                       | 光环效应     |
| conjunction fallacy               | 合取谬误     |
| planning fallacy                  | 规划谬误     |
| hindsight bias                    | 后见之明偏差 |
| correspondence bias               | 对应偏差     |
| map and territory                 | 地图与疆域   |
| sequence                          | 序列         |
| optimization                      | 优化         |
| optimizer                         | 优化器       |
| adaptation-executer               | 适应执行器   |
| intelligence explosion            | 智能爆炸     |
| terminal value                    | 终端价值     |
| instrumental value                | 工具价值     |
| utility function                  | 效用函数     |
| expected value                    | 期望值       |
| decision theory                   | 决策论       |
| Newcomb's problem                 | 纽科姆问题   |
| many-worlds                       | 多世界       |
| reductionism                      | 还原论       |
| physicalism                       | 物理主义     |
| zombie                            | 僵尸         |
| metaethics                        | 元伦理(学)   |
| value                             | 价值         |
| thingspace                        | 事物空间     |
| semantic stopsign                 | 语义停止符   |
| curiosity-stopper                 | 好奇心刹车   |
| applause lights                   | 掌声信号     |
| doublethink                       | 双重思想     |
| rationalization                   | 合理化       |
| motivated stopping                | 动机性停止   |
| motivated continuation            | 动机性延续   |
| cult                              | 邪教         |
| sanity waterline                  | 理智水位线   |
| Bulverism                         | 布尔弗主义   |
| anthropic                         | 人类学(的)   |
| epistemology                      | 认识论       |
| ontology                          | 本体论       |
| reference class                   | 参照类       |
| base rate                         | 基础比率     |
| falsifiability                    | 可证伪性     |
| Occam's Razor                     | 奥卡姆剃刀   |
| conservation of expected evidence | 预期证据守恒 |
| law of likelihood                 | 似然律       |
| mind projection fallacy           | 心物投射谬误 |
| Bayesian更新                      | 贝叶斯更新   |

## 人名

| English               | 中文                   |
| --------------------- | ---------------------- |
| Eliezer Yudkowsky     | 埃利泽·尤德科夫斯基    |
| Rob Bensinger         | 罗布·本辛格            |
| E. T. Jaynes          | E. T. 杰恩斯           |
| Daniel Kahneman       | 丹尼尔·卡尼曼          |
| Amos Tversky          | 阿莫斯·特沃斯基        |
| Scott Alexander       | 斯科特·亚历山大        |
| Thomas Bayes          | 托马斯·贝叶斯          |
| Judea Pearl           | 朱迪亚·珀尔            |
| Nassim Nicholas Taleb | 纳西姆·尼古拉斯·塔勒布 |

## 许可

- 正文与中译：CC BY-NC-SA 3.0；见 `LICENSE`、`NOTICE`。
- Glossary（本 README 的「术语」「人名」两节）：GFDL 1.3；见 `LICENSE-GFDL`。
- 代码：MIT；见 `LICENSE-CODE`。
- 字体：EB Garamond、Source Sans 3、Courier Prime 均为 SIL OFL 1.1；见 `LICENSE-OFL`。
- Garamond Premier Pro / Proxima Nova / Prestige Elite 是商业字体，不随仓库分发。
- 非官方项目，无原作者、MIRI 或 Said Achmiz 背书。
