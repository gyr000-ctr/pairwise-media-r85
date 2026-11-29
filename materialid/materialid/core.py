"""materialid 核心 API（初始未实现，仅标准库）。"""


class MaterialId:
    def pack(self, mid, flags):
        """打包"""
        raise NotImplementedError

    def unpack(self, v):
        """解包"""
        raise NotImplementedError

    def buckets(self, buf):
        """分桶"""
        raise NotImplementedError
