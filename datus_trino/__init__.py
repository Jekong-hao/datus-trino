# Copyright 2025-present DatusAI, Inc.
# Licensed under the Apache License, Version 2.0.
# See http://www.apache.org/licenses/LICENSE-2.0 for details.

"""Datus Trino Database Adapter

A Trino database connector for the Datus Agent framework.
Supports SQL queries, metadata operations, and multiple result formats.
"""

__version__ = "0.1.0"

# Export main classes for easy import
from .config import TrinoConfig
from .connector import TrinoConnector

__all__ = ["TrinoConfig", "TrinoConnector", "register"]


def register():
    """Register Trino adapter with Datus registry."""
    # Import directly to avoid circular imports
    from .connector import TrinoConnector
    from datus.tools.db_tools.registry import ConnectorRegistry

    # Register Trino adapter with correct parameters
    ConnectorRegistry.register(
        db_type="trino", connector_class=TrinoConnector, display_name="Trino"
    )


# Auto-register on import
try:
    register()
except Exception as e:
    import warnings

    warnings.warn(f"Failed to register Trino adapter: {e}")
