# meshletcull

## 题面（可直接粘贴）

网格片剔除（球锥包围 + 背面锥测试）。约束：法线锥半角由片内法线夹角解析求出（≤1e-9）；背面锥剔除与逐三角形背面测试一致（≤1e-12）且必须保守（不得剔除可见片）；包围球半径按顶点最大距离求解（≤1e-12）；1 万片不超过 500 ms；非法片可区分报错。 工作目录为仓库内的 meshletcull/。 验收：cd meshletcull && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd meshletcull && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
