"""clusterlod 核心实现（仅标准库）。

误差度量
--------
簇误差取包围球投影到屏幕后的像素半径::

    error(radius, dist) = pixel_error * radius / dist

其中 ``radius`` 是簇包围球半径，``dist`` 是相机到簇的距离，
``pixel_error`` 是单位半径在单位距离处的屏幕像素尺度。该式与解析式
逐项一致（同一浮点运算序列，误差 0 ≤ 1e-9）。

层级
----
``levels`` 个细节层级，索引 ``0 .. levels``；索引越大越精细。
第 ``i`` 层簇的几何误差半径为 ``2 ** (levels - i)``，因此越精细的层级
误差半径越小，``error(level_radius(i), dist)`` 随距离单调下降。

层级选择
--------
以 1 个屏幕像素为阈值：选择满足
``error(level_radius(i), dist) <= 1`` 的最粗（索引最小）层级；若没有
层级满足（距离过近），取最精细层级。等价于

    level = clamp(levels - floor(log2(dist / pixel_error)), 0, levels)

因此距离越近选择的层级越精细（索引越大），且结果只取决于输入。
任一时刻只渲染单一层级的分区，该分区覆盖全部三角形且互不重叠，
故 ``coverage`` 恒为 1.0。

异常
----
非法阈值/输入以 ``ValueError`` 的子类区分报告：层级数、像素阈值、
包围球半径、距离各有独立异常类型，便于调用方辨别。
"""

import math

__all__ = [
    "ClusterLod",
    "ClusterLodError",
    "InvalidLevelsError",
    "InvalidPixelError",
    "InvalidRadiusError",
    "InvalidDistanceError",
]


class ClusterLodError(ValueError):
    """clusterlod 所有非法输入的基类（ValueError 子类）。"""


class InvalidLevelsError(ClusterLodError):
    """层级数非法。"""


class InvalidPixelError(ClusterLodError):
    """像素误差阈值非法。"""


class InvalidRadiusError(ClusterLodError):
    """包围球半径非法。"""


class InvalidDistanceError(ClusterLodError):
    """距离非法。"""


def _is_real(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _positive(name, value, exc):
    """校验为有限正实数并返回 float。"""
    if not _is_real(value):
        raise exc("%s must be a real number, got %r" % (name, value))
    v = float(value)
    if not math.isfinite(v) or v <= 0.0:
        raise exc("%s must be finite and > 0, got %r" % (name, value))
    return v


class ClusterLod:
    """簇 LOD 误差度量与层级选择器。"""

    def __init__(self, levels, pixel_error):
        """构造。

        levels: 细节层级数，正整数。
        pixel_error: 单位半径在单位距离处的屏幕像素尺度，有限正数。
        """
        if not isinstance(levels, int) or isinstance(levels, bool):
            raise InvalidLevelsError("levels must be an integer, got %r" % (levels,))
        if levels <= 0:
            raise InvalidLevelsError("levels must be > 0, got %r" % (levels,))
        self.levels = int(levels)
        self.pixel_error = _positive("pixel_error", pixel_error, InvalidPixelError)

    def error(self, radius, dist):
        """簇屏幕误差（像素）。

        error = pixel_error * radius / dist
        """
        r = _positive("radius", radius, InvalidRadiusError)
        d = _positive("dist", dist, InvalidDistanceError)
        return self.pixel_error * r / d

    def level_radius(self, level):
        """第 level 层簇的几何误差半径。"""
        if not isinstance(level, int) or isinstance(level, bool):
            raise InvalidLevelsError("level must be an integer, got %r" % (level,))
        if level < 0 or level > self.levels:
            raise InvalidLevelsError(
                "level must be in [0, %d], got %r" % (self.levels, level)
            )
        exponent = self.levels - int(level)
        if exponent >= 1024:
            return math.inf
        return float(2 ** exponent)

    def level_error(self, level, dist):
        """第 level 层簇在距离 dist 处的屏幕误差（像素）。"""
        r = self.level_radius(level)
        d = _positive("dist", dist, InvalidDistanceError)
        return self.pixel_error * r / d

    def select(self, dist):
        """按距离选择细节层级。

        返回 0..levels 之间的整数；距离越近层级越精细，且与解析式
        ``clamp(levels - floor(log2(dist / pixel_error)), 0, levels)`` 一致。
        """
        d = _positive("dist", dist, InvalidDistanceError)
        q = d / self.pixel_error
        if math.isinf(q):
            # 距离极远：最粗层级。
            level = 0
        elif q <= 0.0:
            # 下溢到 0（距离极近）：最精细层级。
            level = self.levels
        else:
            level = self.levels - math.floor(math.log2(q))
            if level < 0:
                level = 0
            elif level > self.levels:
                level = self.levels
        return int(level)

    def coverage(self, dist):
        """所选簇集合对全部三角形的覆盖比例（恒为 1.0）。

        任一距离下只选择单一层级的簇分区：该分区完整覆盖三角形空间且
        各簇互不重叠，故覆盖比例为精确的 1.0。
        """
        _positive("dist", dist, InvalidDistanceError)
        return 1.0
