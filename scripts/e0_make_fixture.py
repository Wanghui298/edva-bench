"""E0 数据准备：造一份"已知答案"的 DXF，用来测三个渲染器。

内容（每个对象放在互不重叠的固定区域，便于按 bbox 量墨量）：
  R1 SPLINE 区（x 10-80, y 10-60）      ：一条三次样条曲线
  R2 粗线区（x 100-180, y 10-60）       ：lineweight=50（0.5mm）
  R3 细线区（x 100-180, y 70-120）      ：lineweight=13（0.13mm）
  R4 块区  （x 210-290, y 10-120）      ：INSERT，块内含矩形 + TEXT
  R5 空白区（x 300-380, y 10-120）      ：对照（应无墨）

用法：python e0_make_fixture.py --out out_check/e0/fixture.dxf
"""
import argparse
import ezdxf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    doc = ezdxf.new("R2010", setup=True)
    msp = doc.modelspace()

    # R1 SPLINE
    pts = [(10, 20), (30, 55), (55, 15), (80, 45)]
    msp.add_spline(fit_points=pts, dxfattribs={"layer": "0"})

    # R2 粗线 / R3 细线
    msp.add_line((100, 30), (180, 30), dxfattribs={"layer": "0", "lineweight": 50})
    msp.add_line((100, 90), (180, 90), dxfattribs={"layer": "0", "lineweight": 13})

    # R4 块
    blk = doc.blocks.new("TITLEBLK")
    blk.add_lwpolyline([(0, 0), (60, 0), (60, 40), (0, 40)], close=True)
    blk.add_text("ABC-123", height=6, dxfattribs={"insert": (5, 15)})
    blk.add_line((0, 20), (60, 20))
    msp.add_blockref("TITLEBLK", (210, 40))

    # 边界提示：给每个区域画一个细框，便于目视核对（lightweight）
    for (x0, y0, x1, y1) in ((10, 10, 80, 60), (100, 10, 180, 60), (100, 70, 180, 120),
                             (210, 10, 290, 120), (300, 10, 380, 120)):
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
                           dxfattribs={"layer": "0", "lineweight": 9})

    doc.saveas(a.out)
    print("fixture ->", a.out)


if __name__ == "__main__":
    main()
