# depthprepass

## 题面（可直接粘贴）

深度预通道（Z-prepass + 状态）。约束：预通道写入最近深度且与逐像素参考一致（≤1e-12）；第二遍相等深度必须通过（LEQUAL 语义，可测）；深度写入次数与像素覆盖数一致（≤1e-12）；清空后状态复位；1 万像素不超过 400 ms；非法比较函数可区分报错。 工作目录为仓库内的 depthprepass/。 验收：cd depthprepass && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd depthprepass && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
