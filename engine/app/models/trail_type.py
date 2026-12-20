from enum import Enum


class TrailType(str, Enum):
    CIRCULAR = "CIRCULAR"
    ONE_WAY = "ONE_WAY"
    SUMMIT = "SUMMIT"
    RIDGE = "RIDGE"
    RIVERSIDE = "RIVERSIDE"
