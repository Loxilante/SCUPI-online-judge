import logging

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.db import models

logger = logging.getLogger(__name__)


def _fernet():
    # 用列表中的第一个密钥加密，任意一个都可以解密，便于轮换
    return MultiFernet([Fernet(key) for key in settings.FIELD_ENCRYPTION_KEYS])


def encrypt(value):
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value):
    return _fernet().decrypt(value.encode()).decode()


class EncryptedTextField(models.TextField):
    """在数据库中加密保存的文本。因为密文每次都不同，不能用它做查询条件。"""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return value if value is None else encrypt(value)

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        try:
            return decrypt(value)
        except InvalidToken:
            logger.error('无法解密 %s，请检查 FIELD_ENCRYPTION_KEYS', self.name)
            return ''
