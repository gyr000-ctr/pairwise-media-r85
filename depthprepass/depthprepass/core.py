"""depthprepass 核心 API（初始未实现，仅标准库）。"""


class DepthPrepass:
    def __init__(self, w, h, func):
        """构造"""
        raise NotImplementedError

    def write(self, x, y, z):
        """写深度"""
        raise NotImplementedError

    def depth(self, x, y):
        """读深度"""
        raise NotImplementedError

    def writes(self):
        """写入次数"""
        raise NotImplementedError
