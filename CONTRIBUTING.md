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

### 不接受什么

**不要发送**客户图纸、涉密数据、任何含客户单位名称或图号的截图与文件。
本仓库刻意不含这些内容；**外传属于法律与授权事故**，不是我们能"帮忙看看"的事。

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

### What we will not accept

**Do not send** client drawings, confidential data, or any screenshot or file containing a client
organisation name or drawing number. This repository deliberately contains none of it;
circulating such material is a legal and licensing incident, not something we can "take a look at".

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
