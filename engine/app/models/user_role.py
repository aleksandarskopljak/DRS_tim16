from enum import Enum


class UserRole(str, Enum):
    HIKER = "HIKER"
    AUTHOR = "AUTHOR"
    ADMIN = "ADMIN"
