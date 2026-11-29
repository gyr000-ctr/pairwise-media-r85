"""depthprepass 核心 API（仅标准库）。

模拟图形管线的深度预通道：DepthPrepass 对应一次预通道渲染过程，
而深度缓冲与写入计数是所有实例共享的同一块“硬件深度目标”——
因此新建一个预通道实例仍能读到之前实例写入的最近深度，clear()
则把这块共享目标整体复位。比较函数是每个实例各自的管线状态。
"""

import math

# 合法的深度比较函数（OpenGL 风格命名）。
_FUNCS = frozenset((
    "never",
    "less",
    "equal",
    "lequal",
    "greater",
    "notequal",
    "gequal",
    "always",
))


def _cmp(func, z, cur):
    """按比较函数判断片元深度 z 相对当前深度 cur 是否通过。"""
    if func == "never":
        return False
    if func == "always":
        return True
    if func == "less":
        return z < cur
    if func == "equal":
        return z == cur
    if func == "lequal":
        return z <= cur
    if func == "greater":
        return z > cur
    if func == "notequal":
        return z != cur
    # gequal
    return z >= cur


class DepthPrepass:
    # 共享的硬件深度目标：所有实例绑定同一块缓冲与同一个写入计数。
    _buffer = None
    _width = 0
    _height = 0
    _writes = 0

    def __init__(self, w, h, func):
        """构造一张绑定到共享深度目标的预通道。

        首次构造（或尺寸变化）时分配 w×h、初始深度 1.0 的缓冲并把
        写入计数清零；同尺寸的后续实例复用已有缓冲。非法尺寸或比较
        函数抛出 ValueError，且不会改动共享状态。
        """
        if not isinstance(w, int) or isinstance(w, bool) or w <= 0:
            raise ValueError("width must be a positive integer")
        if not isinstance(h, int) or isinstance(h, bool) or h <= 0:
            raise ValueError("height must be a positive integer")
        if not isinstance(func, str) or func not in _FUNCS:
            raise ValueError("invalid depth compare function: %r" % (func,))

        cls = type(self)
        if cls._buffer is None or cls._width != w or cls._height != h:
            cls._buffer = [1.0] * (w * h)
            cls._width = w
            cls._height = h
            cls._writes = 0

        self._func = func

    @classmethod
    def _index(cls, x, y):
        if (
            not isinstance(x, int) or isinstance(x, bool)
            or not isinstance(y, int) or isinstance(y, bool)
            or x < 0 or x >= cls._width or y < 0 or y >= cls._height
        ):
            raise ValueError("pixel position out of range: (%r, %r)" % (x, y))
        return y * cls._width + x

    def write(self, x, y, z):
        """向像素 (x, y) 写入深度 z。

        通过本实例的比较函数时更新共享深度并计入一次写入，返回 True；
        否则缓冲与计数保持不变，返回 False。NaN/无穷等非有限深度
        抛出 ValueError。
        """
        i = self._index(x, y)
        if not math.isfinite(z):
            raise ValueError("depth must be finite, got %r" % (z,))

        z = float(z)
        cls = type(self)
        cur = cls._buffer[i]
        if _cmp(self._func, z, cur):
            cls._buffer[i] = z
            cls._writes += 1
            return True
        return False

    def depth(self, x, y):
        """读取像素 (x, y) 的当前深度（float）。"""
        return type(self)._buffer[self._index(x, y)]

    def writes(self):
        """返回累计实际写入次数（int）。"""
        return type(self)._writes

    def clear(self):
        """清空共享深度缓冲（深度复位为 1.0）并把写入计数清零。"""
        cls = type(self)
        buf = cls._buffer
        for i in range(len(buf)):
            buf[i] = 1.0
        cls._writes = 0
