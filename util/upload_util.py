import os
import random
from datetime import datetime
from fastapi import UploadFile

DEFAULT_ALLOWED_EXTENSION = [
    # 图片
    'bmp',
    'gif',
    'jpg',
    'jpeg',
    'png',
    # word excel powerpoint
    'doc',
    'docx',
    'xls',
    'xlsx',
    'ppt',
    'pptx',
    'html',
    'htm',
    'txt',
    # 压缩文件
    'rar',
    'zip',
    'gz',
    'bz2',
    # 视频格式
    'mp4',
    'avi',
    'rmvb',
    # pdf
    'pdf',
]
UPLOAD_PATH = 'temp/upload'

class UploadUtil:


    @classmethod
    async def check_file_extension(cls, file: UploadFile):
        """
        检查文件后缀是否合法

        :param file: 文件对象
        :return: 校验结果
        """
        file_extension = file.filename.rsplit('.', 1)[-1]
        if file_extension in DEFAULT_ALLOWED_EXTENSION:
            return True
        return False

    @classmethod
    async def upload_service(cls, file: UploadFile):

        if not UploadUtil.check_file_extension(file):
            raise Exception('文件类型不合法')
        else:
            try:
                os.makedirs(UPLOAD_PATH)
            except FileExistsError:
                pass
            filename = file.filename
            filepath = os.path.join(UPLOAD_PATH, filename)
            with open(filepath, 'wb') as f:
                # 流式写出大型文件，这里的10代表10MB
                for chunk in iter(lambda: file.file.read(1024 * 1024 * 10), b''):
                    f.write(chunk)
