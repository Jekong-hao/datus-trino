# Datus Trino Adapter

[![PyPI version](https://img.shields.io/pypi/v/datus-trino.svg)](https://pypi.org/project/datus-trino/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

Trino database adapter for [Datus](https://datus.ai/) AI agent - enables seamless integration with Trino distributed SQL query engine.

## 🚀 Features

- **Full Trino Support**: Complete implementation of Trino database connectivity
- **Multiple Result Formats**: Support for CSV, JSON, Pandas DataFrame, and Arrow formats
- **Metadata Integration**: Table discovery, schema introspection, and DDL extraction
- **Connection Management**: Robust connection handling with timeout and retry support
- **Error Handling**: Comprehensive error mapping to Datus error codes
- **Authentication**: Support for basic authentication and SSL/TLS connections

## 📦 Installation

### Prerequisites

- Python >= 3.12
- [Datus Agent](https://pypi.org/project/datus-agent/) >= 0.2.0
- Access to a Trino cluster

### Install via pip

```bash
pip install datus-trino
```

The adapter will be automatically registered with Datus upon installation.

## 🔧 Configuration

Add Trino connection to your `agent.yml` configuration file under the `namespace` section:

```yaml
namespace:
  trino_analytics:
    type: trino
    host: "trino.example.com"
    port: 8443
    username: "your_username"
    password: "your_password"
    catalog: "hive"
    default_schema: "analytics"
    source: "datus-trino"
    connection_timeout: 30
    verify: true
```

### Configuration Parameters

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|----------|-------------|
| `type` | string | ✅ | Must be `"trino"` |
| `host` | string | ✅ | Trino server hostname |
| `port` | integer | ❌ | 8080 | Trino server port |
| `username` | string | ✅ | Username for authentication |
| `password` | string | ❌ | - | Password for authentication |
| `catalog` | string | ❌ | - | Default catalog (database) |
| `default_schema` | string | ❌ | - | Default schema |
| `source` | string | ❌ | "datus-trino" | Application source identifier |
| `session_properties` | dict | ❌ | - | Trino session properties |
| `http_headers` | dict | ❌ | - | Additional HTTP headers |
| `verify` | boolean | ❌ | true | Verify SSL certificates |
| `cert` | string | ❌ | - | Path to SSL certificate file |
| `connection_timeout` | integer | ❌ | 30 | Connection timeout in seconds |

## 🎯 Usage

### Basic Query Execution

```python
from datus.tools.db_tools import DBManager
from datus.configuration.agent_config import DbConfig, NamespaceConfig

# Configure Trino connection
trino_config = DbConfig(
    type="trino",
    host="trino.example.com",
    port=8443,
    username="admin",
    password="secret",
    catalog="hive",
    default_schema="analytics"
)

# Create namespace configuration
namespace_config = NamespaceConfig(
    analytics={"trino_cluster": trino_config}
)

# Initialize DB Manager
with DBManager({"analytics": namespace_config}) as manager:
    # Get connection
    conn = manager.get_conn("analytics", "trino", "trino_cluster")
    
    # Execute query
    result = conn.execute({
        "sql_query": "SELECT * FROM users LIMIT 10"
    })
    
    print(f"Rows returned: {result.row_count}")
    print(f"Data: {result.sql_return}")
```

### Datus CLI Usage

Once configured, you can use Trino directly in Datus CLI:

```bash
# Connect to Trino cluster
datus-cli --namespace analytics

# Execute queries
/chat "Show me the top 10 users by registration date"

# Explore metadata
/gen_semantic_model "Analyze analytics schema"
```

### Advanced Configuration

#### Basic Configuration Example

```yaml
namespace:
  # Your Trino server
  trino_db:
    type: trino
    host: "172.20.11.214"
    port: 9090
    username: "hadoop"
    catalog: 'hive'
    default_schema: 'default'
    password: ""
```

#### Production Configuration Example

```yaml
namespace:
  trino_production:
    type: trino
    host: "prod-trino.company.com"
    port: 8443
    username: "${TRINO_USER}"
    password: "${TRINO_PASSWORD}"
    catalog: 'data_warehouse'
    default_schema: 'analytics'
    ssl: true
    verify: true
    connection_timeout: 30
```

#### Kerberos Authentication

```yaml
namespace:
  trino_kerberos:
    type: trino
    host: "trino.example.com"
    port: 8443
    username: "user@example.com"
    session_properties:
      "hive.security.authentication": "KERBEROS"
      "hive.hadoop.kerberos.principal": "user@example.com"
```

#### SSL/TLS Configuration

```yaml
namespace:
  trino_secure:
    type: trino
    host: "trino.example.com"
    port: 8443
    username: "admin"
    password: "secret"
    cert: "/path/to/cert.pem"
    verify: true
    http_headers:
      "X-Custom-Header": "value"
```

## 🔍 Supported Operations

### Query Operations
- ✅ `SELECT` queries
- ✅ `INSERT` statements  
- ✅ `UPDATE` statements
- ✅ `DELETE` statements
- ✅ `MERGE` statements
- ✅ DDL statements (`CREATE`, `ALTER`, `DROP`)
- ✅ Metadata queries (`SHOW`, `DESCRIBE`)

### Result Formats
- ✅ CSV format
- ✅ JSON format
- ✅ Pandas DataFrame
- ✅ Apache Arrow (simplified)

### Metadata Operations
- ✅ List catalogs/schemas
- ✅ List tables and views
- ✅ Get table schemas
- ✅ Extract table DDL
- ✅ Get sample rows

## 🧪 Development

### Setup Development Environment

```bash
# Clone the repository
git clone https://github.com/datus-ai/datus-trino.git
cd datus-trino

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=datus_trino

# Run specific test
pytest tests/test_trino_adapter.py::TestTrinoConfig::test_trino_config_minimal
```

### Code Quality

```bash
# Format code
black datus_trino tests
isort datus_trino tests

# Type checking
mypy datus_trino
```

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

## 📝 Release Notes

### v0.1.0 (2025-02-02)
- ✨ Initial release
- ✅ Full Trino connectivity support
- ✅ Configuration management
- ✅ Basic query execution
- ✅ Metadata operations
- ✅ Error handling and logging
- ✅ Comprehensive test suite

## 📄 License

This project is licensed under the Apache License 2.0 - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- 📖 [Documentation](https://docs.datus.ai/)
- 🐛 [Issue Tracker](https://github.com/datus-ai/datus-trino/issues)
- 💬 [Community Slack](https://join.slack.com/t/datus-ai/shared_invite/zt-3g6h4fsdg-iOl5uNoz6A4GOc4xKKWUYg)
- 📧 [Email Support](mailto:support@datus.ai)

## 🙏 Acknowledgments

- [Trino](https://trino.io/) - Distributed SQL query engine
- [trino-python-client](https://github.com/trinodb/trino-python-client) - Python client library
- [Datus AI](https://datus.ai/) - AI-powered data engineering platform