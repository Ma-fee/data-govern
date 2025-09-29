
class Ext:

    def __init__(self, data=None):
        """
        初始化Ext实例

        Args:
            data (dict, optional): 初始化数据字典
        """
        self._data = data or {}
        # 完整性
        self.completeness = None
        # 准确性
        self.accuracy = None
        # 规范性
        self.standardization = None
        # 一致性
        self.consistency = None
        # 及时性
        self.timeliness = None

        self.metadata = {}

    def __getitem__(self, key):
        """支持字典方式访问数据"""
        return self._data[key]

    def __setitem__(self, key, value):
        """支持字典方式设置数据"""
        self._data[key] = value

    def __contains__(self, key):
        """支持 in 操作符"""
        return key in self._data

    def get(self, key, default=None):
        """
        获取指定键的值

        Args:
            key: 键名
            default: 默认值

        Returns:
            键对应的值或默认值
        """
        return self._data.get(key, default)

    def set(self, key, value):
        """
        设置键值对

        Args:
            key: 键名
            value: 值
        """
        self._data[key] = value

    def to_dict(self):
        """
        将实例转换为字典

        Returns:
            dict: 包含所有数据的字典
        """
        result = self._data.copy()
        # 添加实例属性
        if self.completeness is not None:
            result['completeness'] = self.completeness
        if self.accuracy is not None:
            result['accuracy'] = self.accuracy
        if self.standardization is not None:
            result['standardization'] = self.standardization
        if self.consistency is not None:
            result['consistency'] = self.consistency
        if self.timeliness is not None:
            result['timeliness'] = self.timeliness
        return result

    @classmethod
    def from_dict(cls, data_dict):
        """
        将字典转换为ExecutionContext实例的类方法

        Args:
            data_dict (dict): 包含数据的字典

        Returns:
            ExecutionContext: 转换后的实例
        """
        # 创建新实例
        instance = cls()

        # 复制字典数据
        if isinstance(data_dict, dict):
            instance._data = data_dict.copy()

            # 提取特定属性
            instance.completeness = data_dict.get('completeness')
            instance.accuracy = data_dict.get('accuracy')
            instance.standardization = data_dict.get('standardization')
            instance.consistency = data_dict.get('consistency')
            instance.timeliness = data_dict.get('timeliness')
            instance.metadata = data_dict.get('metadata', {})

            # 从数据字典中移除这些特殊字段，避免重复存储
            special_fields = ['completeness', 'accuracy', 'standardization',
                            'consistency', 'timeliness', 'metadata']
            for field in special_fields:
                if field in instance._data:
                    del instance._data[field]

        return instance

    def update(self, other):
        """
        更新数据

        Args:
            other (dict or Ext): 要更新的数据
        """
        if isinstance(other, dict):
            self._data.update(other)
        elif isinstance(other, Ext):
            self._data.update(other._data)

    def keys(self):
        """返回数据键列表"""
        return self._data.keys()

    def values(self):
        """返回数据值列表"""
        return self._data.values()

    def items(self):
        """返回数据项列表"""
        return self._data.items()

    def __str__(self):
        """字符串表示"""
        return f"ExecutionContext({self.to_dict()})"

    def __repr__(self):
        """详细字符串表示"""
        return self.__str__()
