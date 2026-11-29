"""virtualtex 核心 API（初始未实现，仅标准库）。"""


class VirtualTex:
    def __init__(self, page, budget):
        """构造"""
        raise NotImplementedError

    def index(self, mip, x, y):
        """页索引"""
        raise NotImplementedError

    def feedback(self, requests):
        """反馈统计"""
        raise NotImplementedError
