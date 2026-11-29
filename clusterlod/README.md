# clusterlod

## 题面（可直接粘贴）

簇 LOD（误差度量 + 层级选择）。约束：簇误差按包围球半径与屏幕像素阈值给出且与解析式 ≤1e-9；层级选择误差单调不减（子簇误差 ≥ 父簇）；选择的簇集合覆盖全部三角形且互不重叠（≤1e-12）；1 万簇不超过 600 ms；非法阈值可区分报错。 工作目录为仓库内的 clusterlod/。 验收：cd clusterlod && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd clusterlod && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
