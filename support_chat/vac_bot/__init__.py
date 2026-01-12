# vac_bot/__init__.py
from .chain import ask
from .loader import refresh
import asyncio

__all__ = ["ask", "refresh"]

# Optional: auto-refresh on import
# asyncio.create_task(refresh())