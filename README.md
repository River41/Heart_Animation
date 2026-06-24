# 粒子心形动画

一个使用 PyQt6 实现的粒子动画：粒子从圆形旋转上升，最终汇聚成一枚跳动的心形。

## 效果预览

程序启动后会看到一个由粒子组成的圆环在屏幕下方旋转，随后粒子缓缓上升并汇聚成一颗 3D 心形。心形会持续旋转并带有呼吸般的脉动效果。按 `Esc` 键或等待动画结束可关闭窗口。

## 环境要求

- Python 3.10+
- PyQt6

## 安装

```bash
pip install -r requirements.txt
```

## 运行

```bash
python rotating_heart.py
```

## 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--color` | `#ff3366` | 心形颜色（`#RGB` 或 `#RRGGBB`） |
| `--circle-color` | `#30d5ff` | 初始圆环颜色 |
| `--heart-particles` | `1250` | 心形粒子总数 |
| `--circle-particles` | `520` | 圆环粒子数量 |
| `--merge-count` | `0` | 飞入心形的圆环粒子数，`0` 表示全部 |
| `--circle-radius` | `5.4` | 圆环半径 |
| `--spin-seconds` | `2.1` | 粒子上升前的旋转时间（秒） |
| `--merge-seconds` | `3.2` | 圆环粒子汇聚成心形的时间（秒） |
| `--final-seconds` | `2.6` | 汇聚完成后持续旋转的时间（秒） |
| `--no-auto-close` | 关闭 | 保留最后一帧，不自动关闭窗口 |
| `--opacity` | `1.0` | 窗口整体透明度（`0.05` ~ `1.0`） |
| `--decorated` | 关闭 | 保留标题栏和窗口边框 |

## 示例

```bash
python rotating_heart.py --color #ff0044 --circle-color #00ccff --heart-particles 1500 --circle-particles 600
```
