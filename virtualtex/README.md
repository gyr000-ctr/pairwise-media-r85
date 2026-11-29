# virtualtex

## 题面（可直接粘贴）

虚拟纹理（页表 + 反馈）。约束：页表索引与（mip, x, y）为双射（往返 ≤1e-12）；反馈统计的页访问频次与采样数一致（≤1e-12）；每帧驻留页数不超过预算；淘汰按频次排序且稳定；1 万次不超过 500 ms；非法页尺寸可区分报错。 工作目录为仓库内的 virtualtex/。 验收：cd virtualtex && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd virtualtex && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
