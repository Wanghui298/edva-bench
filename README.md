# EDVA-Bench · 工程图矢量化验收基准 / Engineering-Drawing Vectorization Acceptance Benchmark

> **📄 想追根究底的话，论文在这里。**
> 本仓库负责「怎么量」；「为什么这样量、量到哪儿就不准了」写在论文里，含完整推导与边界。
> **引用与否完全由你决定，与使用本仓库无关。**
>
> 论文 / Preprint：**DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915)**
> （概念 DOI [10.5281/zenodo.25158355](https://doi.org/10.5281/zenodo.25158355)，中/英全文都在该记录下）
> 一页导读：[docs/论文要点与边界.md](docs/论文要点与边界.md)（推导链索引 + 七条边界）

> 本仓库是与论文《工程图矢量化验收 Benchmark：评价器标定与检出下限》配套的**评价器标定工具 + 测试集 + 全部可复算脚本**。
> This repository ships the **evaluator-calibration tooling, the test set, and every recomputable script** behind the paper
> *Benchmark for Engineering-Drawing Vectorization Acceptance: Evaluator Calibration and Detection Limit*.

| 项 | 内容 |
|---|---|
| 预印本 / Preprint | DOI [10.5281/zenodo.25172915](http.//10.5281/zenodo.25172915)（概念 DOI 10.5281/zenodo.25158355） |
| 数据集 / Dataset | ScienceDB DOI [10.57760/sciencedb.01dtj](http.//10.57760/sciencedb.01dtj) ｜ CSTR 31253.11.sciencedb.01dtj |
| 代码许可 / Code licence | **Apache-2.0**（含明示专利授权与“改动须声明”；见 `LICENSE`） |
| 数据许可 / Data licence | CC BY 4.0 |
| 运行环境 / Runtime | Python 3.12 + numpy / scipy / Pillow / ezdxf / matplotlib / PyMuPDF |

---

## ⚠️ 先说结论：**目前没有任何一个开源渲染器能通过五步协议——包括我们自己**

这不是谦辞，是本仓库最希望被看到的一条事实。我们用同一套五步协议（S1–S5）跑了四个实现，
**没有一个五步全过**；我们自己的渲染器在 6 px/mm 主口径下 **S1、S2 就不过**。

> **Nothing here "passes".** Running the same five-step protocol (S1–S5) on four implementations,
> **not one passes all five**; our own renderer fails **S1 and S2** already at the 6 px/mm main convention.

### 四个实现 × 五步（数字取自论文 Table 30，6 px/mm，w = 0.25 mm，墨迹阈值灰度 < 200）

| 实现 | S1 覆盖 | S2 三档（6 / 12 px/mm） | S3 嵌套块 | S4 poly36 | S4 arc2line（6 / 12 px/mm） | S5 波动 |
|---|---|---|---|---|---|---|
| 本文渲染器（旧版，冻结） | **4/7 ✗** | 2 档 ✗ / 3 档 ✓ | **0 墨迹 ✗** | 3.12% | 0.18% ✗ / 0.19% ✗ | 48.8% |
| 本文渲染器（修复版） | 7/7 | **2 档 ✗** / 3 档 ✓ | IoU 1.00 | 3.19% | 0.18% ✗ / 0.20% ✗ | 49.2% |
| ezdxf + matplotlib | 7/7 | **1 档 ✗ / 2 档 ✗** | IoU 1.00 | 4.70% | 0.27% ✗ / 0.52% | 75.8% |
| ezdxf + PyMuPDF | 7/7 | 3 档 ✓ / 3 档 ✓ | IoU 1.00 | 4.44% | 0.27% ✗ / 0.32% ✗ | 41.4% |

**怎么读这张表（论文 4.21 节的口径）**

- **S1 列清单**：文件里有几类实体，渲染器实际画得出几类。旧版丢 SPLINE / ELLIPSE / INSERT，只到 4/7。
- **S2 断言线宽**：三档名义线宽（0.13 / 0.25 / 0.50 mm）在渲染结果上**能否被区分**。6 px/mm 下 0.13 mm 只有 0.78 像素，
  四个实现里只有 PyMuPDF 靠「按最近像素取整」分成三档；换到 12 px/mm，本文两版与 PyMuPDF 都能分开，matplotlib 仍只有两档。
- **S3 拆到底**：块展开到第几层。旧版在该 fixture 上墨迹为 0，修复版展开到第 3 层、整页 IoU = 1.0000。
- **S4 先量已知答案**：合成真值页 250 个对象必须判对（M ≥ 0.99 且 P ≥ 0.99），**同时**四个退化变体必须判错（M < 0.99）。
  `poly36` 一列是「32 个圆改画成 36 边形」的页级 ΔIoU，四家都能看见（3.12%–4.70%）；
  `arc2line` 一列是「弧改成两段折线」，四家**全部低于 0.5% 阈值**，即看不见。
- **S5 报敏感度**：3 → 12 px/mm 的 ΔIoU 波动，四家分别 48.8% / 49.2% / 75.8% / 41.4%，没有谁能免掉「声明分辨率」这一步。

**为什么修复版仍被判「没过」**：在 12 px/mm 下它通过 S1、S2、S3、S5 四步，S4 只差 `arc2line` 一项；
而该项经 6 → 12 → 24 → 36 px/mm 扫描（0.182% → 0.196% → 0.251% → 0.233%）**始终不到阈值的一半**，
属于**原理性不可测**，不是实现缺陷。所以「四步通过 + 一项不可测」是**忠实渲染器的能力上限**。

> 换句话说：这不是「谁家代码写得差」的排行榜，而是**像素口径本身的天花板**。
> 想越过它，只有两条路：换到对象级指标，或换分辨率并如实标注检出下限。

---

## 论文里有什么（30 秒版）

代码告诉你「跑出来是多少」，论文告诉你「这个数从哪儿来、什么时候失效」：

| 论文给的 | 一句话 |
|---|---|
| **闭式检出不限** | `δ(N)=Σ2πr·2·min(s,w)`、`ΔIoU≈δ/(L·w)`、`N*=max{N:ΔIoU≥δ_thr}` —— 像素指标从哪个尺度开始看不见，可以算出来 |
| **稀释律** | 同一退化：孤立页 30.44% → 合成真值页 2.47% → 工业图量级 **0.108%**；临界页墨 **L\* ≈ 76 510 mm** |
| **安慰剂校准** | 圆改成 360 边形（几何上等于没改）读数 **1.24%**，真实退化 `arc2line` 只有 **0.18%** —— 该退化与「零改动」无法区分 |
| **五步协议** | S1 列清单 / S2 断言线宽 / S3 拆到底 / S4 先量已知答案 / S5 报敏感度，每步都有可判定的通过条件 |
| **诚实的自评** | 用这套协议查自己：**四个实现没有一个五步全过**（本文渲染器 6 px/mm 下 S1、S2 就不过） |

## 这个仓库能干什么

1. **标定你自己的渲染器/评价器**：跑 `scripts/s5_calibrate.py`，拿到 S1–S5 的逐项判定（见 `docs/五步协议.md`）。
2. **复算论文里的每一个数**：`scripts/verify_facts.py` 逐条核账（公开环境应得 **PASS 440 ｜ FAIL 0**）。
3. **拿测试集做自己的对照**：25 个合成真值 DXF + 45 页扩展件 + 40 实例横评 fixture。

```bash
pip install -r requirements.txt

# 1) 复算账本（论文 4.17 节承诺：公开环境 440 条可复现）
python scripts/verify_facts.py            # 期望：PASS 440 ｜ FAIL 0 ｜ 覆盖 440/491

# 2a) 用仓库自带的参考渲染器跑一遍（开箱即用，不依赖任何私有代码）
python scripts/s5_calibrate.py \
    --renderer "python scripts/render_reference.py --dxf {dxf} --out {png} --ppm {ppm} --lw {lw}" \
    --ppm 6
#     本机实测：三档可分数 = 2 ｜ 判定 = FAIL ← 与论文表 30 的 ezdxf+matplotlib 一行同向

# 2b) 标定你自己的渲染器
python scripts/s5_calibrate.py --renderer "python my_render.py {dxf} {png} --ppm {ppm} --lw {lw}" --ppm 6

# 3) 只跑合成集上的对象级匹配（S4 的真值侧）
python scripts/e_s4_M.py --dir data/e1_pages --out out/s4.json
```

---

## 数据边界：哪些**没有**随仓库发布

| 未发布 | 原因 |
|---|---|
| 客户图纸 13 张（A–E、H–J、K–O） | 商业授权限制，**不提供图面、图名与坐标**，只提供匿名聚合统计（`data/A_aggregates.json`：页墨长度、圆半径多重集、丢失实体数） |
| 位图 PDF 与超大图（页面 5 m 宽） | 超出本文方法与链路覆盖范围 |
| 300 页扩展集与 40 页大图幅集（约 86 MB） | 体积过大，由固定随机种子的脚本重建（`scripts/e1_extend.py`、`strengthen_e26.py`） |

**因此**：凡是**由聚合量派生**的检查（ΔIoU、N\*、弦高范围、E3d 派生量等）在公开环境**都可以复算**；
只有 13 条直接读客户图纸像素的量**无法由公开用户独立重现**，它们被明确列为 MANUAL（见 `docs/复现指南.md`
与论文附录 A 的 45 条清单）。

> 一句话：**能给的都给，不能给的说清楚为什么不能给。** 我们不拿"涉密"当挡箭牌，也不假装全都开源了。

---

## 目录结构

```
edva-bench/
├── README.md                 # 本文件（中英）
├── LICENSE                   # 代码 Apache-2.0 + 数据 CC BY 4.0（分界见文件内说明）
├── NOTICE                    # 引用要求（Apache-2.0 §4(d)：随副本保留）
├── CITATION.cff              # 引用元数据
├── requirements.txt
├── data/
│   ├── e1_pages/             # 合成真值集 25 个 DXF + 4 个 text_drop 补充变体
│   ├── fixture.dxf           # 40 实例横评 fixture（5 类图元 × 5 + 3 档线宽 × 5）
│   ├── A_aggregates.json     # 客户图纸 A 的聚合统计（替代私有 DXF）
│   └── E*.json               # 论文全部统计产物（E0b…E64）
├── scripts/
│   ├── s5_calibrate.py       # ★ 五步协议标定驱动（详见 docs/五步协议.md）
│   ├── render_reference.py   # 参考渲染器（ezdxf+matplotlib），让标定开箱即用
│   ├── verify_facts.py       # 491 条账本逐条复算
│   ├── check_docs.py         # 正文数字 ↔ 账本对账
│   ├── e0b_survey4.py        # 五台实现横评（表 11/12）
│   ├── e3d_measure.py        # 单圆退化对称差实测（表 5/14/15）
│   ├── e1_synthetic.py       # 合成真值集生成
│   ├── e52–e64.py            # κ 标定、阈值稳健性、指标族、安慰剂等
│   └── draw_figures.py / e12_fig_vars.py / analyze_mass2.py   # 论文配图
├── docs/
│   ├── 五步协议.md            # ★ 重点：S1–S5 判据、怎么跑、失败了长什么样
│   ├── 复现指南.md            # 论文每个数对应哪条命令
│   └── 数据边界.md            # 授权与红线
└── tests/smoke.py            # 一条命令自检
```

---

## 论文与引用（**引用完全自愿**）

论文全文见 **DOI [10.5281/zenodo.25172915](https://doi.org/10.5281/zenodo.25172915)**（中/英文两份 PDF 都在该记录下）。
`docs/论文要点与边界.md` 是**一页导读**，把每个公式对到论文节号与对应脚本——不下载论文也能先看结构。

**引不引、怎么引，由你自己判断，与使用本仓库无关。**
如果你愿意引，格式如下（`CITATION.cff` 已备好，GitHub 页面右侧有 “Cite this repository” 按钮）：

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

## 已知限制（照论文 4.12 节原样列出）

1. 不报告页级 IoU 的绝对值（跨渲染器不可比，只报相对正确输出的 ΔIoU）；
2. 七张交付件里只有一张到 L4 完成度，其余停在几何级；
3. 未与商业软件做定量比较；
4. 位图 PDF 与超大图不在覆盖范围内；
5. S4 的 M 只能在合成集上算（真实图纸无对象级真值）；
6. MTEXT 命中率因采样点落不到字上而空缺；
7. **生态效度**：本文的受控退化是「整圈均匀多边形化」，真实退化多为局部非均匀，分类与定位不在本文能力范围内。
