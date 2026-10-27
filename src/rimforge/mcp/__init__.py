"""MCP server package."""

from .auth import SCOPES_READ, SCOPES_READ_WRITE, ClientKey, KeyStore

__all__ = ["ClientKey", "KeyStore", "SCOPES_READ", "SCOPES_READ_WRITE"]
