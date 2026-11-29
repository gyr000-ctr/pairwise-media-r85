"""meshletcull 核心 API（初始未实现，仅标准库）。"""


class MeshletCull:
    def cone(self, normals):
        """法线锥"""
        raise NotImplementedError

    def bounds(self, verts):
        """包围球"""
        raise NotImplementedError

    def cull(self, verts, normals, view):
        """剔除判定"""
        raise NotImplementedError
