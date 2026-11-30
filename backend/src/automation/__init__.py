"""
Automation module for FBR IRIS tax filing.
"""

from .iris_portal import IrisError, IrisPortal, get_user_iris_credentials

__all__ = ["IrisError", "IrisPortal", "get_user_iris_credentials"]
