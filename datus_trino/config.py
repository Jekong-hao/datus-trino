# Copyright 2025-present DatusAI, Inc.
# Licensed under the Apache License, Version 2.0.
# See http://www.apache.org/licenses/LICENSE-2.0 for details.

"""Trino-specific configuration for database adapter."""

from typing import Optional, Dict, Any
from datus.tools.db_tools.config import ConnectionConfig


class TrinoConfig:
    """Trino-specific configuration."""

    def __init__(
        self,
        host: str,
        port: int = 8080,
        username: str = "",
        password: Optional[str] = None,
        catalog: Optional[str] = None,
        default_schema: Optional[str] = None,
        source: str = "datus-trino",
        session_properties: Optional[Dict[str, str]] = None,
        http_headers: Optional[Dict[str, str]] = None,
        verify: bool = True,
        cert: Optional[str] = None,
        max_connections: int = 10,
        connection_timeout: int = 30,
        **extra_fields: Any,
    ):
        # Store all Trino-specific fields
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.catalog = catalog
        self.default_schema = default_schema
        self.source = source
        self.session_properties = session_properties
        self.http_headers = http_headers
        self.verify = verify
        self.cert = cert
        self.max_connections = max_connections
        self.connection_timeout = connection_timeout

        # Store any additional fields
        self.extra_fields = extra_fields

        # Initialize parent config
        self.parent_config = ConnectionConfig(timeout_seconds=connection_timeout)

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary for Datus compatibility."""
        result = {
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "catalog": self.catalog,
            "default_schema": self.default_schema,
            "source": self.source,
            "connection_timeout": self.connection_timeout,
            "verify": self.verify,
            "max_connections": self.max_connections,
        }

        # Add optional fields if they exist
        if self.cert:
            result["cert"] = self.cert
        if self.session_properties:
            result["session_properties"] = self.session_properties
        if self.http_headers:
            result["http_headers"] = self.http_headers

        # Add any extra fields
        if self.extra_fields:
            result.update(self.extra_fields)

        return result

    def get_connection_string(self) -> str:
        """Generate Trino connection string for display purposes."""
        auth_part = f"{self.username}"
        if self.password:
            auth_part += f":{self.password}"

        base_url = f"trino://{auth_part}@{self.host}:{self.port}"
        if self.catalog:
            base_url += f"/{self.catalog}"

        return base_url
