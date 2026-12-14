# EDVA-Bench · 工程图矢量化验收基准

> **📄 想追根究底的话，论文在这里。**
> 本仓库负责「怎么量」；「为什么这样量、量到哪儿就不准了」写在论文里，含完整推导与边界。
> **引用与否完全由你决定，与使用本仓库无关。**
>
> 论文 DOI：[10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915)
> （概念 DOI [10.5281/zenodo.25158355](https://doi.org/10.5281/zenodo.25158355)，中/英全文都在该记录下）
> 一页导读：[docs/论文要点与边界.md](docs/论文要点与边界.md)（推导链索引 + 七条边界）
>
> English version: [scroll down ↓](#english) ｜ 英文文档见下方或 `docs/*-en.md`

> **AI 辅助说明**：本仓库的文本与代码有 AI 助手参与，分工与核对方式见文末「AI 辅助声明」/ [AI assistance disclosure](#ai-disclosure)。

| 项 | 内容 |
|---|---|
| 预印本 | DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915) |
| 数据集 | ScienceDB DOI [10.57760/sciencedb.01dtj](https://doi.org/10.57760/sciencedb.01dtj) ｜ CSTR 31253.11.sciencedb.01dtj |
| 代码许可 | **Apache-2.0**（含明示专利授权与"改动须声明"；见 `LICENSE`） |
| 数据许可 | CC BY 4.0 |
| 运行环境 | Python 3.12 + numpy / scipy / Pillow / ezdxf / matplotlib / PyMuPDF |

---

## ⚠️ 先说结论：**目前没有任何一个开源渲染器能通过五步协议——包括我们自己**

这不是谦辞，是本仓库最希望被看到的一条事实。我们用同一套五步协议（S1–S5）跑了四个实现，
**没有一个五步全过**；我们自己的渲染器在 6 px/mm 主口径下 **S1、S2 就不过**。

### 四个实现 × 五步（数字取自论文表 30，6 px/mm，w = 0.25 mm，墨迹阈值灰度 < 200）

| 实现 | S1 覆盖 | S2 三档（6 / 12 px/mm） | S3 嵌套块 | S4 poly36 | S4 arc2line（6 / 12 px/mm） | S5 波动 |
|---|---|---|---|---|---|---|
| 本文渲染器（旧版，冻结） | **4/7 ✗** | 2 档 ✗ / 3 档 ✓ | **0 墨迹 ✗** | 3.12% | 0.18% ✗ / 0.19% ✗ | 48.8% |
| 本文渲染器（修复版） | 7/7 | **2 档 ✗** / 3 档 ✓ | IoU 1.00 | 3.19% | 0.18% ✗ / 0.20% ✗ | 49.2% |
| ezdxf + matplotlib | 7/7 | **1 档 ✗ / 2 档 ✗** | IoU 1.00 | 4.70% | 0.27% ✗ / 0.52% | 75.8% |
| ezdxf + PyMuPDF | 7/7 | 3 档 ✓ / 3 档 ✓ | IoU 1.00 | 4.44% | 0.27% ✗ / 0.32% ✗ | 41.4% |

**为什么修复版也没过**：12 px/mm 下它通过 S1、S2、S3、S5 四步，S4 只差 `arc2line`；
而该项经 6 → 12 → 24 → 36 px/mm 扫描（0.182% → 0.196% → 0.251% → 0.233%）
**始终不到 0.5% 阈值的一半**，属**原理性不可测**。所以「四步通过 + 一项不可测」是**忠实渲染器的能力上限**。

---

## 论文里有什么（30 秒版）

代码告诉你「跑出来是多少」，论文告诉你「这个数从哪儿来、什么时候失效」：

| 论文给的 | 一句话 |
|---|---|
| **闭式检出不限** | `δ(N)=Σ2πr·2·min(s,w)`、`ΔIoU≈δ/(L·w)`、`N*=max{N:ΔIoU≥δ_thr}` —— 像素指标从哪个尺度开始看不见，可以算出来 |
| **稀释律** | 同一退化：孤立页 30.44% → 合成真值页 2.47% → 工业图量级 **0.108%**；临界页墨 **L\* ≈ 76 510 mm** |
| **安慰剂校准** | 圆改成 360 边形（几何上等于没改）读数 **1.24%**，真实退化 `arc2line` 只有 **0.18%** —— 该退化与「零改动」无法区分 |
| **五步协议** | S1 列清单 / S2 断言线宽 / S3 拆到底 / S4 先量已知答案 / S5 报敏感度，每步都有可判定的通过条件 |
| **诚实的自评** | 用这套协议查自己：**四个实现没有一个五步全过** |

---

## 这个仓库能干什么

1. **标定你自己的渲染器/评价器**：跑 `scripts/s5_calibrate.py`，拿到 S1–S5 的逐项判定（见 `docs/五步协议.md`）。
2. **复算论文里的每一个数**：`scripts/verify_facts.py` 逐条核账（公开环境应得 **PASS 440 ｜ FAIL 0**）。
3. **拿测试集做自己的对照**：25 个合成真值 DXF + 45 页扩展件 + 40 实例横评 fixture。

```bash
pip install -r requirements.txt

# 1) 复算账本（论文 4.17 节承诺：公开环境 440 条可复现）
python scripts/verify_facts.py            # 期望：PASS 440 ｜ FAIL 0 ｜ 覆盖 440/491

# 2a) 用仓库自带的参考渲染器跑一遍五步协议（开箱即用）
python scripts/s5_calibrate.py \
    --renderer "python scripts/render_reference.py --dxf {dxf} --out {png} --ppm {ppm} --lw {lw}" \
    --ppm 6
#     本机实测：三档可分数 = 2 ｜ 判定 = FAIL ← 与论文表 30 的 ezdxf+matplotlib 一行同向

# 2b) 标定你自己的渲染器
python scripts/s5_calibrate.py --renderer "python my_render.py {dxf} {png} --ppm {ppm} --lw {lw}" --ppm 6

# 3) 合成集上的对象级匹配（S4 真值侧）
python scripts/e_s4_M.py --dir data/e1_pages --out out/s4.json
```

---

## 数据边界：哪些**没有**随仓库发布

| 未发布 | 原因 |
|---|---|
| 客户图纸 13 张（工业图 A–E、H–J、K–O） | 商业授权限制，**不提供图面、图名与坐标**，只提供匿名聚合统计（`data/A_aggregates.json`） |
| 位图 PDF 与超大图（页面 5 m 宽） | 超出本文方法与链路覆盖范围 |
| 300 页扩展集与 40 页大图幅集（约 86 MB） | 体积过大，由固定随机种子的脚本重建 |

**因此**：凡**由聚合量派生**的检查（ΔIoU、N\*、弦高范围、E3d 派生量等）在公开环境**都可以复算**；
只有 13 条直接读客户图纸像素的量**无法由公开用户独立重现**，它们被明确列为 MANUAL（论文附录 A）。

> 一句话：**能给的都给，不能给的说清楚为什么不能给。**

### 想帮我们扩充数据？**不需要交出图纸**

```bash
# 在你自己的机器上跑，只输出聚合量（不含坐标/图层/文字/路径）
python scripts/contribute_aggregates.py --dxf 你的图纸.dxf --out agg.json
```

把生成的 **JSON** 发我们就行（Issue 附件或邮件）。文件里只有：实体计数、圆/弧半径多重集与分档、
`L_ideal` / `L_eval`、未计入长度的类型——**没有坐标、没有图层名、没有文字**。

也可以把你**自有版权或可公开**的数据集发到 Zenodo/figshare/GitHub，把 DOI 给我们，我们只挂链接、不转存。

**客户图纸与涉密数据，任何渠道都不接收**——不是不信任，是我们无权持有（详见 `CONTRIBUTING.md`）。


---

## 目录结构

```
edva-bench/
├── README.md                 # 本文件（中英）
├── LICENSE                   # Apache-2.0 全文（代码）
├── LICENSING.md              # 双许可说明：代码 Apache-2.0 / 数据 CC BY 4.0
├── NOTICE                    # 版权与"想追根究底？论文在此"的说明（随副本保留）
├── CITATION.cff              # 引用元数据（GitHub 右侧 "Cite this repository"）
├── CONTRIBUTING.md           # 参与与反馈（邮箱、Issue 规范、拒收内容）
├── requirements.txt
├── data/
│   ├── e1_pages/             # 合成真值集 25 个 DXF + 4 个 text_drop 变体
│   ├── fixture.dxf           # 40 实例横评 fixture
│   ├── A_aggregates.json     # 客户图纸 A 的聚合统计（替代私有 DXF）
│   └── E*.json               # 论文全部统计产物（E0b…E64）
├── scripts/
│   ├── s5_calibrate.py       # ★ 五步协议标定驱动（详见 docs/五步协议.md）
│   ├── render_reference.py   # 参考渲染器（ezdxf+matplotlib），让标定开箱即用
│   ├── contribute_aggregates.py  # 贡献数据：本地算聚合量，只输出 JSON
│   ├── verify_facts.py       # 491 条账本逐条复算
│   └── …（共 97 个脚本）
├── docs/
│   ├── 五步协议.md / five-step-protocol-en.md   # ★ S1–S5 判据与失败形态
│   ├── 复现指南.md / reproduce-en.md            # 论文每个数对应哪条命令
│   ├── 数据边界.md / data-boundary-en.md        # 授权与红线
│   ├── 论文要点与边界.md / paper-notes-en.md     # 一页导读
│   └── 发布检查单.md / release-checklist-en.md   # 发布前实跑记录
└── tests/smoke.py            # 一条命令自检
```

---

## 论文与引用（**引用完全自愿**）

论文全文见 **DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915)**（中/英文两份 PDF 都在该记录下）。
`docs/论文要点与边界.md` 是**一页导读**，把每个公式对到论文节号与对应脚本——不下载论文也能先看结构。

**引不引、怎么引，由你自己判断，与使用本仓库无关。** 如果你愿意引：

```bibtex
@misc{wang2026edva,
  title  = {工程图矢量化验收 Benchmark：评价器标定与检出下限 /
            Benchmark for Engineering-Drawing Vectorization Acceptance},
  author = {王晖 and 赵志成 and 张翠莲},
  year   = {2026},
  doi    = {10.5281/zenodo.25172915},
  note   = {Preprint; dataset: 10.57760/sciencedb.01dtj}
}
```

> 许可方面只有两条是**条款本身**的要求（不是我们的额外条件）：
> 数据用 CC BY 4.0，署名是该许可的条款；代码用 Apache-2.0，分发时保留 `NOTICE` 即可。

---

## AI 辅助声明

本仓库的**文本与代码在撰写过程中使用了 AI 助手**（DeepSeek 系列模型，经 DeepSeek Harness 环境调用）。
分工如下，写在这里是为了让读者知道**哪些东西该被信任到什么程度**：

| 环节 | 谁做 |
|---|---|
| 研究问题、判据设计（S1–S5、N\*、κ）、公式推导、实验方案 | **作者** |
| 数据采集、实验执行、结果判定、结论 | **作者** |
| 中文表述打磨、英文全文翻译与润色 | AI 辅助，**作者逐段核对** |
| 脚本草稿、重构、注释、文档初稿、配图与标定工具代码 | AI 辅助，**作者运行并核对输出** |
| 491 条账本的每一条数值 | **作者逐条复核**；AI 生成的内容一律以脚本输出为准 |

**三条原则**：

1. **AI 不参与"结论"的形成**——所有判断、口径选择与边界声明由作者负责；
2. **凡是仓库与论文里出现的数字，都能由本仓库脚本重新算出**
   （`verify_facts.py` → **PASS 440 ｜ FAIL 0**，公开环境可独立复现）；
3. **发现的任何错误都归作者**——若你发现 AI 引入的疏漏，请通过下面的联系方式告知，
   我们会在仓库的更正说明里记录。

> 论文正文另有 AIGC 合规声明（由第三作者把关），与本仓库此处说明一致。

---

## 联系与反馈

先看 [CONTRIBUTING.md](CONTRIBUTING.md)：里面有 Issue 模板、需要附上的信息、以及**不能发的内容**。

**邮箱：`wh2980460933@163.com`**（通信作者：王晖）

欢迎来信的几类内容：

| 类型 | 说明 |
|---|---|
| **学术交流** | 想用这套判据量自己的渲染器 / 想问某个公式的推导 / 想讨论"怎么把 N\* 用到自己的图纸上" |
| **Bug 与复现问题** | 脚本跑不通、`verify_facts.py` 结果与 440 不一致、某条账本对不上——**请附上命令、环境（Python 版本/依赖版本）与完整报错** |
| **数据与口径提问** | 某个数字在论文哪一节、为什么这个口径、为什么这 13 张图纸不能给 |
| **勘误** | 发现论文或仓库里的错误，非常欢迎；会记在仓库的更正说明里 |

**请勿通过邮件或 Issue 发送**：客户图纸、涉密数据、任何含有客户单位名称或图号的截图/文件。
这类材料一律不要外传，**这既是法律要求，也是我们对授权方的承诺**。

> 邮件不保证即时回复（学生团队、无专职维护），但**每一个可复现的问题都会看**。
> 提 Issue 更好：`verify_facts.py` 的输出贴上去，别人也能对照。


---

## 已知限制（论文 5.12 节，七条原样）

1. 不报告页级 IoU 的绝对值（跨渲染器不可比，只报 ΔIoU）；
2. 七张交付件里只有一张到 L4 完成度，其余停在几何级；
3. 未与商业软件做定量比较；
4. 位图 PDF 与超大图不在覆盖范围内；
5. S4 的 M 只能在合成集上算（真实图纸无对象级真值）；
6. MTEXT 命中率因采样点落不到字上而空缺；
7. **生态效度**：受控退化是「整圈均匀多边形化」，真实退化多为局部非均匀，分类与定位不在本文能力范围内。

---

<a id="english"></a>

# EDVA-Bench · Engineering-Drawing Vectorization Acceptance Benchmark

> **📄 Want the reasoning behind the numbers? The paper is one DOI away.**
> This repository does the *measuring*; the paper does the *why* — the full derivation and the boundaries.
> **Citing it is entirely your call; using this code does not depend on it.**
>
> Paper DOI: [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915)
> (concept DOI [10.5281/zenodo.25158355](https://doi.org/10.5281/zenodo.25158355); both Chinese and English full texts live under that record)
> One-page guide: [docs/paper-notes-en.md](docs/paper-notes-en.md) (derivation index + seven boundaries)

| Item | Value |
|---|---|
| Preprint | DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915) |
| Dataset | ScienceDB DOI [10.57760/sciencedb.01dtj](https://doi.org/10.57760/sciencedb.01dtj) ｜ CSTR 31253.11.sciencedb.01dtj |
| Code licence | **Apache-2.0** (explicit patent grant + "state your changes"; see `LICENSE`) |
| Data licence | CC BY 4.0 |
| Runtime | Python 3.12 + numpy / scipy / Pillow / ezdxf / matplotlib / PyMuPDF |

## ⚠️ Headline: **no open-source renderer passes the five-step protocol — including ours**

Running the same five-step protocol (S1–S5) on four implementations, **not one passes all five**;
our own renderer fails **S1 and S2** already at the 6 px/mm main convention.

### Four implementations × five steps (numbers from Table 30 of the paper; 6 px/mm; w = 0.25 mm; ink = grey < 200)

| Implementation | S1 coverage | S2 three levels (6 / 12 px/mm) | S3 nested block | S4 poly36 | S4 arc2line (6 / 12 px/mm) | S5 fluctuation |
|---|---|---|---|---|---|---|
| Renderer here (old, frozen) | **4/7 ✗** | 2 levels ✗ / 3 levels ✓ | **zero ink ✗** | 3.12% | 0.18% ✗ / 0.19% ✗ | 48.8% |
| Renderer here (fixed) | 7/7 | **2 levels ✗** / 3 levels ✓ | IoU 1.00 | 3.19% | 0.18% ✗ / 0.20% ✗ | 49.2% |
| ezdxf + matplotlib | 7/7 | **1 level ✗ / 2 levels ✗** | IoU 1.00 | 4.70% | 0.27% ✗ / 0.52% | 75.8% |
| ezdxf + PyMuPDF | 7/7 | 3 levels ✓ / 3 levels ✓ | IoU 1.00 | 4.44% | 0.27% ✗ / 0.32% ✗ | 41.4% |

**Why the fixed version still fails**: at 12 px/mm it passes S1, S2, S3 and S5, falling short on S4 only in the
`arc2line` item; sweeping 6 → 12 → 24 → 36 px/mm gives 0.182% → 0.196% → 0.251% → 0.233%,
**never reaching half of the 0.5% threshold** — the item is **untestable in principle**.
"Four steps passed plus one untestable item" is therefore **the capability ceiling of a faithful renderer**.

## What the paper adds (30-second version)

| Contribution | One line |
|---|---|
| **Closed-form detection limit** | `δ(N)=Σ2πr·2·min(s,w)`, `ΔIoU≈δ/(L·w)`, `N*=max{N:ΔIoU≥δ_thr}` — the scale below which pixel metrics go blind can be *computed* |
| **Dilution law** | Same degradation: isolated page 30.44% → synthetic ground-truth page 2.47% → industrial-drawing magnitude **0.108%**; critical page ink **L\* ≈ 76 510 mm** |
| **Placebo calibration** | Circles → 360-gons (geometrically a no-op) read **1.24%**, while the real degradation `arc2line` reads only **0.18%** — indistinguishable from "changing nothing" |
| **Five-step protocol** | S1 list the inventory / S2 assert the line width / S3 flatten to the bottom / S4 measure a known answer first / S5 report the sensitivity |
| **Honest self-assessment** | Applied to ourselves: **no implementation passes all five** |

## What you can do here

```bash
pip install -r requirements.txt
python scripts/verify_facts.py        # expect PASS 440 | FAIL 0 | coverage 440/491
python scripts/s5_calibrate.py --recorded     # reproduces Table 30; 0 of 4 pass
python scripts/s5_calibrate.py \
    --renderer "python scripts/render_reference.py --dxf {dxf} --out {png} --ppm {ppm} --lw {lw}" --ppm 6
python tests/smoke.py                 # one-command self-check
```

## Data boundaries (what is *not* shipped)

| Not shipped | Why |
|---|---|
| 13 client drawings (industrial A–E, H–J, K–O) | commercial licence; only **anonymised aggregates** (`data/A_aggregates.json`) are provided — no images, no names, no coordinates |
| Bitmap PDFs and the oversized drawing (5 m page width) | outside the scope of the method |
| 300-page and 40-page extension sets (~86 MB) | too large; rebuilt by scripts with fixed random seeds |

### Want to help expand the dataset? **You do not need to hand over the drawing**

```bash
# run locally; emits aggregates only (no coordinates, layers, text or paths)
python scripts/contribute_aggregates.py --dxf your.dxf --out agg.json
```

Send us the resulting **JSON** (issue attachment or email). It contains only: entity counts, the multiset and
bands of circle/arc radii, `L_ideal` / `L_eval`, and the classes not counted in length — **no coordinates,
no layer names, no text**.

You may also publish a dataset you own on Zenodo/figshare/GitHub and give us the DOI; we list it as a link
and never re-host it.

**Client drawings and classified material are not accepted through any channel** — not out of distrust,
but because we have no right to hold them (see `CONTRIBUTING.md`).

Everything derived from **aggregate quantities** is therefore recomputable in a public environment;
only 13 ledger entries that read client-drawing pixels cannot be reproduced by public users
(they are listed as MANUAL in Appendix A of the paper).

## Documentation

- `docs/five-step-protocol-en.md` — S1–S5: criteria, how to run, what failure looks like
- `docs/reproduce-en.md` — which command reproduces which number
- `docs/data-boundary-en.md` — licensing and red lines
- `docs/paper-notes-en.md` — one-page guide: derivation index + seven boundaries
- `docs/release-checklist-en.md` — the release gate that was actually executed

## Citation (entirely optional)

```bibtex
@misc{wang2026edva,
  title  = {Benchmark for Engineering-Drawing Vectorization Acceptance:
            Evaluator Calibration and Detection Limit},
  author = {Wang, Hui and Zhao, Zhicheng and Zhang, Cuilian},
  year   = {2026},
  doi    = {10.5281/zenodo.25172915}
}
```

> Only two things are **licence terms** (not extra demands from us): CC BY 4.0 asks for attribution of the data,
> and Apache-2.0 asks that the `NOTICE` be kept when redistributing the code.


<a id="ai-disclosure"></a>

## AI assistance disclosure

The **text and code in this repository were prepared with the help of an AI assistant**
(DeepSeek family models, accessed through the DeepSeek Harness environment). The division of work is
stated so that readers know **how far each part should be trusted**:

| Part | Who did it |
|---|---|
| Research question, criteria design (S1–S5, N\*, κ), derivations, experiment plan | **the authors** |
| Data collection, experiment execution, verdicts, conclusions | **the authors** |
| Chinese wording, English full-text translation and polishing | AI-assisted, **checked paragraph by paragraph by the authors** |
| Script drafts, refactoring, comments, documentation drafts, plotting and calibration tooling | AI-assisted, **run and checked by the authors** |
| Every one of the 491 ledger entries | **re-checked entry by entry by the authors**; AI output is only ever accepted when the script reproduces it |

**Three rules**:

1. **The AI took no part in forming the conclusions** — every judgement, convention and boundary statement is the authors';
2. **Every number in this repository and in the paper can be recomputed by the scripts here**
   (`verify_facts.py` → **PASS 440 | FAIL 0**, independently reproducible in a public environment);
3. **Any remaining error is the authors'** — if you find something the AI introduced,
   please tell us via the contact section; it will be recorded in the repository's corrections note.

> The manuscript itself carries an AIGC-compliance statement (overseen by the third author),
> consistent with what is said here.

## Contact and feedback

**Email: `wh2980460933@163.com`** (corresponding author: WANG Hui)

What we are glad to receive:

| Kind | What it covers |
|---|---|
| **Academic exchange** | applying these criteria to your own renderer; asking about a derivation; discussing how to use N\* on your drawings |
| **Bug reports / reproduction issues** | a script failing, `verify_facts.py` not returning 440, a ledger entry that does not match — **please include the command, your environment (Python and dependency versions) and the full traceback** |
| **Questions about data or conventions** | which section a number comes from, why a convention was chosen, why 13 drawings cannot be released |
| **Errata** | any error found in the paper or the repository is very welcome; it will be recorded in the repository's correction notes |

**Please do NOT send** client drawings, confidential data, or any screenshot/file containing a client
organisation name or drawing number — by email or by issue. Such material must never leave your machine:
this is both a legal requirement and our commitment to the licence holders.

> Replies are not guaranteed to be immediate (a student team, no dedicated maintainer), but **every
> reproducible problem is read**. Opening an issue is better: paste the `verify_facts.py` output and
> others can cross-check it.

## Known limitations (Section 5.12 of the paper)

1. Absolute page-level IoU is not reported (not comparable across renderers; only ΔIoU is used);
2. Only one of the seven deliverables reaches L4 completeness;
3. No quantitative comparison with commercial software;
4. Bitmap PDFs and the oversized drawing are out of scope;
5. The M of S4 can only be computed on the synthetic set;
6. The MTEXT hit rate is left blank (sample points do not land on glyphs);
7. **Ecological validity**: the controlled degradation is uniform polygonisation of the whole circle,
   whereas real degradation is local and non-uniform; classifying and localising it is beyond this paper.
