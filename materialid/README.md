# materialid

## 题面（可直接粘贴）

材质 ID 缓冲（位域打包 + 压缩重映射）。约束：ID 打包位域布局可由接口导出，且与解析式 ≤1e-12；解包往返无损；必须对 ID 做去重压缩并按首次出现顺序重映射，逆映射往返 ≤1e-12；分桶后先按材质、再按透明标记稳定排序；各桶像素数之和等于总数（≤1e-12）；100 万像素不超过 600 ms；非法 ID 与非法标记可区分报错。 工作目录为仓库内的 materialid/。 验收：cd materialid && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd materialid && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
