# Copyright 2025-present DatusAI, Inc.
# Licensed under the Apache License, Version 2.0.
# See http://www.apache.org/licenses/LICENSE-2.0 for details.

"""Trino database connector for Datus Agent framework."""

import io
from typing import Any, Dict, List, Literal, Optional

from pandas import DataFrame
from pyarrow import Table
import trino
from sqlalchemy import create_engine

from datus.schemas.base import TABLE_TYPE
from datus.schemas.node_models import ExecuteSQLResult
from datus.tools.db_tools.base import BaseSqlConnector
from datus.tools.db_tools.config import ConnectionConfig
from datus.utils.constants import SQLType
from datus.utils.exceptions import DatusException, ErrorCode
from datus.utils.loggings import get_logger
from config import TrinoConfig

logger = get_logger(__name__)

# Valid result formats from BaseSqlConnector
QueryResultFormat = Literal["csv", "arrow", "pandas", "list", "dict", "json"]


class TrinoConnector(BaseSqlConnector):
    """
    Connector for Trino databases using trino client and SQLAlchemy.
    """

    def __init__(self, config):
        # Store config object
        self.config = config

        # Use our custom TrinoConfig for initialization
        # Convert DbConfig to our format

        # Check if config has to_dict method (DbConfig) or handle as dict (ConnectionConfig)
        if hasattr(config, "to_dict"):
            config_dict = config.to_dict()
            extra_fields = config_dict.get("extra") or {}
        else:
            # Handle as ConnectionConfig or dict
            config_dict = config.dict() if hasattr(config, "dict") else config
            extra_fields = config_dict.get("extra") or {}

        # Remove fields that are passed as explicit parameters
        extra_for_trino = {
            k: v
            for k, v in extra_fields.items()
            if k not in ["password", "catalog", "default_schema", "source"]
        }

        trino_config = TrinoConfig(
            host=config_dict.get("host", "localhost"),
            port=int(config_dict.get("port", "8080")),
            username=config_dict.get("username", ""),
            password=config_dict.get("password") or extra_fields.get("password"),
            catalog=config_dict.get("catalog") or extra_fields.get("catalog"),
            default_schema=config_dict.get("schema")
            or extra_fields.get("default_schema"),
            source=config_dict.get("source", "datus-trino"),
            **extra_for_trino,
        )

        # Create base config and pass to parent
        base_config = ConnectionConfig(timeout_seconds=trino_config.connection_timeout)
        super().__init__(base_config, dialect="trino")

        # Use TrinoConfig for all operations
        self.trino_config = trino_config

        # Trino connection
        self.trino_connection: Optional[trino.dbapi.Connection] = None

        # Set default namespace
        self.catalog_name = self.trino_config.catalog or ""
        self.database_name = self.trino_config.default_schema or ""
        self.schema_name = self.trino_config.default_schema or ""

    def connect(self):
        """Establish connection to Trino cluster."""
        if self.trino_connection:
            return

        try:
            # Prepare authentication if password provided
            auth = None
            if self.trino_config.password:
                from trino.auth import BasicAuthentication

                auth = BasicAuthentication(
                    self.trino_config.username, self.trino_config.password
                )

            self.trino_connection = trino.dbapi.connect(
                host=self.trino_config.host,
                port=self.trino_config.port,
                user=self.trino_config.username,
                auth=auth,
                catalog=self.trino_config.catalog,
                schema=self.trino_config.default_schema,
                source=self.trino_config.source,
                session_properties=self.trino_config.session_properties,
                http_headers=self.trino_config.http_headers,
                verify=self.trino_config.verify,
                request_timeout=self.trino_config.connection_timeout,
            )
            logger.info(
                f"Connected to Trino: {self.trino_config.host}:{self.trino_config.port}"
            )
        except Exception as e:
            logger.error(f"Failed to connect to Trino: {e}")
            raise DatusException(
                ErrorCode.DB_CONNECTION_FAILED,
                message_args={"error_message": str(e)},
            )

    def close(self):
        """Close database connection."""
        if self.trino_connection:
            self.trino_connection.close()
            self.trino_connection = None
            logger.info("Trino connection closed")

    def test_connection(self) -> bool:
        """Test Trino connection."""
        opened_here = self.trino_connection is None
        try:
            self.connect()
            if not self.trino_connection:
                return False
            cursor = self.trino_connection.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            return True
        except Exception as e:
            # Don't wrap in DatusException for test, just return False
            return False
        finally:
            if opened_here:
                self.close()

    def _handle_exception(self, e: Exception, sql: str = "") -> DatusException:
        """Convert Trino exceptions to DatusException."""
        if "COLUMN_NOT_FOUND" in str(e):
            return DatusException(
                ErrorCode.DB_TABLE_NOT_EXISTS,
                message_args={"table_name": "Unknown column", "error_message": str(e)},
            )
        elif "TABLE_NOT_FOUND" in str(e):
            return DatusException(
                ErrorCode.DB_TABLE_NOT_EXISTS,
                message_args={"table_name": "Unknown table", "error_message": str(e)},
            )
        elif "SYNTAX_ERROR" in str(e) or "PARSING_ERROR" in str(e):
            return DatusException(
                ErrorCode.DB_EXECUTION_SYNTAX_ERROR,
                message_args={"sql": sql, "error_message": str(e)},
            )
        else:
            return DatusException(
                ErrorCode.DB_EXECUTION_ERROR,
                message_args={"sql": sql, "error_message": str(e)},
            )

    def _execute_with_cursor(self, sql: str) -> List[Dict[str, Any]]:
        """Execute SQL using Trino cursor and return results as list of dictionaries."""
        if not self.trino_connection:
            raise DatusException(ErrorCode.DB_CONNECTION_FAILED)

        cursor = self.trino_connection.cursor()
        try:
            cursor.execute(sql)
            columns = (
                [desc[0] for desc in cursor.description] if cursor.description else []
            )
            rows = cursor.fetchall()

            # Convert to list of dictionaries
            result = []
            for row in rows:
                row_dict = {}
                for i, col_name in enumerate(columns):
                    row_dict[col_name] = row[i] if i < len(row) else None
                result.append(row_dict)

            return result
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise self._handle_exception(e, sql)

    def execute_query(
        self, sql: str, result_format: QueryResultFormat = "csv"
    ) -> ExecuteSQLResult:
        """Execute a SQL query and return results in specified format."""
        self.connect()
        try:
            result_data = self._execute_with_cursor(sql)

            # Convert to requested format
            if result_format == "csv":
                if result_data:
                    import pandas as pd

                    df = DataFrame(result_data)
                    sql_return = df.to_csv(index=False)
                else:
                    sql_return = ""
            elif result_format == "list":
                sql_return = result_data
            elif result_format == "dict":
                sql_return = {"data": result_data, "count": len(result_data)}
            elif result_format == "json":
                import json

                sql_return = json.dumps(result_data, default=str)
            elif result_format == "pandas":
                sql_return = DataFrame(result_data)
            elif result_format == "arrow":
                # Simplified arrow handling - return as DataFrame for compatibility
                if result_data:
                    sql_return = DataFrame(result_data)
                else:
                    sql_return = DataFrame()
            else:
                sql_return = str(result_data)

            return ExecuteSQLResult(
                success=True,
                sql_query=sql,
                sql_return=sql_return,
                row_count=len(result_data),
                result_format=result_format,
                error=None,
            )
        except Exception as e:
            error_message = f"Query execution failed: {e}"
            logger.error(error_message)
            datus_exception = self._handle_exception(e, sql)
            return ExecuteSQLResult(
                success=False,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format=result_format,
                error=str(datus_exception),
            )

    def execute(
        self,
        input_params: Any,
        result_format: Literal["csv", "arrow", "pandas", "list"] = "csv",
    ) -> ExecuteSQLResult:
        """Execute a SQL query against database."""
        sql = input_params.get("sql_query", "")
        return self.execute_query(sql, result_format)

    def get_tables(
        self, catalog_name: str = "", database_name: str = "", schema_name: str = ""
    ) -> List[str]:
        """Get list of tables in current schema."""
        try:
            # Use SHOW TABLES FROM schema if schema is available
            if schema_name or self.trino_config.default_schema:
                target_schema = schema_name or self.trino_config.default_schema
                result = self.execute_query(f"SHOW TABLES FROM {target_schema}")
            elif catalog_name and self.trino_config.default_schema:
                result = self.execute_query(
                    f"SHOW TABLES FROM {catalog_name}.{self.trino_config.default_schema}"
                )
            else:
                # Default to hive.default if no schema specified
                result = self.execute_query("SHOW TABLES FROM hive.default")

            if result.success and result.sql_return:
                # Parse CSV result to extract table names
                import pandas as pd
                from io import StringIO

                df = pd.read_csv(StringIO(result.sql_return))
                return df.iloc[:, 0].tolist() if len(df.columns) > 0 else []
            return []
        except Exception as e:
            logger.error(f"Failed to get tables: {e}")
            return []

    def get_schemas(self) -> List[str]:
        """Get list of schemas in current catalog."""
        try:
            # Use SHOW SCHEMAS FROM catalog if catalog is available
            if self.trino_config.catalog:
                result = self.execute_query(
                    f"SHOW SCHEMAS FROM {self.trino_config.catalog}"
                )
            else:
                # Default to hive catalog
                result = self.execute_query("SHOW SCHEMAS FROM hive")

            if result.success and result.sql_return:
                # Parse CSV result to extract schema names
                import pandas as pd
                from io import StringIO

                df = pd.read_csv(StringIO(result.sql_return))
                return df.iloc[:, 0].tolist() if len(df.columns) > 0 else []
            return []
        except Exception as e:
            logger.error(f"Failed to get schemas: {e}")
            return []

    def get_schema(
        self,
        catalog_name: str = "",
        database_name: str = "",
        schema_name: str = "",
        table_name: str = "",
    ) -> List[Dict[str, str]]:
        """Get schema information for specified table."""
        try:
            # If a specific table is requested, return its info
            if table_name:
                desc_result = self.execute_query(f"DESCRIBE {table_name}")
                if desc_result.success and desc_result.sql_return:
                    import pandas as pd
                    from io import StringIO

                    df = pd.read_csv(StringIO(desc_result.sql_return))

                    # Build columns list
                    columns = []
                    for _, row in df.iterrows():
                        col_desc = f"{row.get('Column', '')} {row.get('Type', '')}"
                        if row.get("Extra"):
                            col_desc += f" {row.get('Extra', '')}"
                        if row.get("Comment"):
                            col_desc += f" {row.get('Comment', '')}"
                        columns.append(col_desc)

                    return [{"table": table_name, "columns": "; ".join(columns)}]
            else:
                # If no specific table, return all tables with basic info
                tables = self.get_tables(catalog_name, database_name, schema_name)
                return [
                    {"table": table, "columns": "SELECT * FROM " + table + " LIMIT 0"}
                    for table in tables
                ]
        except Exception as e:
            logger.error(f"Failed to get schema: {e}")
            return []

    def get_databases(
        self, catalog_name: str = "", include_sys: bool = False
    ) -> List[str]:
        """Get list of databases in specified catalog."""
        try:
            # Trino doesn't have a concept of "databases" in the traditional sense
            # We'll return schemas as databases since Trino treats them similarly
            return self.get_schemas()
        except Exception as e:
            logger.error(f"Failed to get databases: {e}")
            return []

    def execute_queries(self, queries: List[str]) -> List[Any]:
        """Execute multiple SQL queries."""
        results = []
        for query in queries:
            try:
                result = self.execute_query(query, "list")
                results.append(result.sql_return if result.success else [])
            except Exception as e:
                logger.error(f"Query failed: {query}, Error: {e}")
                results.append([])
        return results

    def execute_csv(self, sql: str) -> ExecuteSQLResult:
        """Execute query and return CSV format."""
        return self.execute_query(sql, "csv")

    def execute_pandas(self, sql: str) -> ExecuteSQLResult:
        """Execute query and return pandas DataFrame."""
        return self.execute_query(sql, "pandas")

    def execute_arrow(self, sql: str) -> ExecuteSQLResult:
        """Execute query and return Arrow format."""
        return self.execute_query(sql, "arrow")

    def execute_insert(self, sql: str) -> ExecuteSQLResult:
        """Execute INSERT statement."""
        self.connect()
        if not self.trino_connection:
            raise DatusException(ErrorCode.DB_CONNECTION_FAILED)

        try:
            cursor = self.trino_connection.cursor()
            cursor.execute(sql)
            # Trino doesn't support traditional INSERT with row counts
            return ExecuteSQLResult(
                success=True,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format="csv",
                error=None,
            )
        except Exception as e:
            logger.error(f"INSERT execution failed: {e}")
            datus_exception = self._handle_exception(e, sql)
            return ExecuteSQLResult(
                success=False,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format="csv",
                error=str(datus_exception),
            )

    def execute_update(self, sql: str) -> ExecuteSQLResult:
        """Execute UPDATE/DELETE/MERGE statement."""
        self.connect()
        if not self.trino_connection:
            raise DatusException(ErrorCode.DB_CONNECTION_FAILED)

        try:
            cursor = self.trino_connection.cursor()
            cursor.execute(sql)
            # Trino doesn't support traditional UPDATE/DELETE with row counts
            return ExecuteSQLResult(
                success=True,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format="csv",
                error=None,
            )
        except Exception as e:
            logger.error(f"UPDATE execution failed: {e}")
            datus_exception = self._handle_exception(e, sql)
            return ExecuteSQLResult(
                success=False,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format="csv",
                error=str(datus_exception),
            )

    def execute_delete(self, sql: str) -> ExecuteSQLResult:
        """Execute DELETE statement."""
        return self.execute_update(sql)

    def execute_content_set(self, sql_query: str) -> ExecuteSQLResult:
        """Execute CONTENT SET statement."""
        return self.execute_update(sql_query)

    def execute_ddl(self, sql: str) -> ExecuteSQLResult:
        """Execute DDL statement."""
        self.connect()
        if not self.trino_connection:
            raise DatusException(ErrorCode.DB_CONNECTION_FAILED)

        try:
            cursor = self.trino_connection.cursor()
            cursor.execute(sql)
            return ExecuteSQLResult(
                success=True,
                sql_query=sql,
                sql_return="DDL executed successfully",
                row_count=0,
                result_format="csv",
                error=None,
            )
        except Exception as e:
            logger.error(f"DDL execution failed: {e}")
            datus_exception = self._handle_exception(e, sql)
            return ExecuteSQLResult(
                success=False,
                sql_query=sql,
                sql_return="",
                row_count=0,
                result_format="csv",
                error=str(datus_exception),
            )
