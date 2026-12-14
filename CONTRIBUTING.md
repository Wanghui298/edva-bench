# 参与与反馈 / Contributing

> 邮箱 / Email：**wh2980460933@163.com**（通信作者 王晖 / WANG Hui）

---

## 中文

### 欢迎什么

| 类型 | 建议渠道 | 请附上什么 |
|---|---|---|
| **学术交流**（用判据量自己的渲染器、问公式推导、讨论 N\* 的用法） | 邮件或 Issue | 你的场景：图幅、分辨率、笔宽、阈值 |
| **Bug / 复现问题** | **Issue 优先** | 命令、`python --version`、`pip list` 关键包、完整报错 |
| **账本对不上**（`verify_facts.py` 不是 440） | Issue | 你的完整输出 + 环境；如果打了补丁，说明改了什么 |
| **数据/口径疑问**（某个数字出自哪节、口径为何这么定） | Issue | 具体是哪张表哪一行 |
| **勘误** | Issue 或邮件 | 论文节号/仓库文件路径 + 你的判断依据 |

### 想帮我们扩充数据？（三条路，都不需要你交出图纸）

| 路 | 你要做的 | 我们能得到 | 原始图纸是否离开你的电脑 |
|---|---|---|---|
| **A（推荐）** | 在你本机跑 `python scripts/contribute_aggregates.py --dxf 你的图.dxf --out agg.json`，把 **JSON** 发我们 | 页墨长度、圆半径多重集、实体/圆/弧计数 → 可扩充 κ、N\*、阈值稳健性分析 | **不离开** |
| **B** | 把你**自有版权或可公开**的数据集发布到 Zenodo / figshare / GitHub，把 **DOI 或链接** 给我们 | 我们在 README 挂一个「社区数据集」条目，**只挂链接、不转存** | 不经过我们 |
| **C** | 若图纸是你自己的作品或来自公开图库（如 LibreCAD/QCAD 那类） | 可直接作为测试集贡献，需你书面确认版权 | 会（但你有权分享） |

`contribute_aggregates.py` 输出的 JSON **只含聚合量**：实体计数、圆/弧的半径多重集与分档、`L_ideal`/`L_eval`、未计入长度的类型。
**不含**坐标、图层名、块名、文字内容、文件路径、时间戳。

### 绝对不接收什么（硬条款）

1. **客户图纸**（无论是否已获你的口头许可——你通常无权转授）；
2. **涉密数据**（"涉密"在我国是法定概念；**接收涉密载体本身即违规**，不是"承诺不外传"能解决的）；
3. 含**个人信息**（姓名、电话、身份证、住址等）的图面内容；
4. 任何含客户单位名称、**图号**的截图或文件。

原因不是不信任你，而是**我们无权持有**：论文、Zenodo 记录与本仓库都已公开声明
「客户图纸受授权限制不公开，仅提供匿名聚合统计」。这条承诺不能自相矛盾。

### 我们不承诺什么

- **不承诺即时回复**：学生团队，无专职维护；
- **不承诺一定采纳**：但**每一个可复现的问题都会被读**；
- **不承诺功能开发**：这个仓库的定位是「复算 + 标定」，不是通用矢量化工具库。

### 提交代码（如果你愿意）

1. 先开 Issue 说明问题，避免白做；
2. 一个 PR 只做一件事；改了行为请在描述里写清 `before → after`；
3. 若你改了文件，请按 Apache-2.0 的要求**在文件里注明你改过**；
4. 提交前请跑：`python tests/smoke.py`。

---

## English

### What we welcome

| Kind | Best channel | Please include |
|---|---|---|
| **Academic exchange** (applying the criteria to your renderer, derivation questions, using N\*) | email or issue | your setting: page format, resolution, stroke width, threshold |
| **Bug / reproduction issue** | **issue first** | command, `python --version`, key packages from `pip list`, full traceback |
| **Ledger mismatch** (`verify_facts.py` ≠ 440) | issue | your full output + environment; if you patched anything, say what |
| **Question on data or conventions** | issue | which table and which row |
| **Errata** | issue or email | paper section / repository path + your evidence |

### Want to help expand the dataset? (three routes, none of which hands over a drawing)

| Route | What you do | What we get | Does the raw drawing leave your machine? |
|---|---|---|---|
| **A (recommended)** | run `python scripts/contribute_aggregates.py --dxf your.dxf --out agg.json` locally and send us the **JSON** | page-ink length, multiset of circle radii, entity/circle/arc counts → extends κ, N\* and threshold-robustness analyses | **no** |
| **B** | publish a dataset you **own or may share** on Zenodo / figshare / GitHub and give us the **DOI or URL** | we list it as a "community dataset" in the README — **link only, no re-hosting** | not through us |
| **C** | if the drawing is your own work or comes from a public library (LibreCAD/QCAD-style) | it can be contributed as test data, with your written confirmation of rights | yes (but you may share it) |

The JSON emitted by `contribute_aggregates.py` contains **aggregates only**: entity counts, the multiset and
bands of circle/arc radii, `L_ideal`/`L_eval`, and the classes not counted in length.
It contains **no** coordinates, layer names, block names, text content, file paths or timestamps.

### What we will never accept (hard rule)

1. **Client drawings** (you usually have no right to re-license them);
2. **Classified / state-secret material** — "classified" is a statutory concept; **receiving such material is itself a violation**, and no promise of non-disclosure fixes that;
3. Drawings containing **personal information** (names, phone numbers, ID numbers, addresses);
4. Any screenshot or file containing a client organisation name or a **client drawing number**.

Not because we distrust you, but because **we have no right to hold it**: the paper, the Zenodo record and this
repository all state publicly that "client drawings are not released; only anonymised aggregates are provided".
That commitment must not become self-contradictory.

### What we do not promise

- **No immediate reply** — a student team with no dedicated maintainer;
- **No guaranteed adoption** — but **every reproducible problem is read**;
- **No feature development** — this repository is about *recomputation and calibration*,
  not a general vectorization toolkit.

### Pull requests

1. Open an issue first, so the work is not wasted;
2. One PR, one change; describe `before → after`;
3. If you modify a file, **state your changes in the file** as Apache-2.0 requires;
4. Run `python tests/smoke.py` before submitting.

---

## 邮件模板（可选）/ Email template (optional)

```
主题 / Subject: [EDVA-Bench] <一句话概括>

环境 / Environment:
  Python: 
  ezdxf / PyMuPDF / Pillow / matplotlib: 

我做了什么 / What I ran:
  <完整命令 / full command>

期望 / Expected:
  <例如：PASS 440 / FAIL 0>

实际 / Actual:
  <粘贴输出 / paste output>

补充 / Extra:
  <图纸类型、分辨率、笔宽、阈值；不要附客户图纸 / drawing type, resolution, width, threshold; no client drawings>
```
