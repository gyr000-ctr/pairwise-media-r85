"""clusterlod 核心 API（初始未实现，仅标准库）。"""


class ClusterLod:
    def __init__(self, levels, pixel_error):
        """构造"""
        raise NotImplementedError

    def error(self, radius, dist):
        """簇误差"""
        raise NotImplementedError

    def select(self, dist):
        """选择层级"""
        raise NotImplementedError
