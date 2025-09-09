from mcp.server.fastmcp import FastMCP
from mcptools import create_adb as adb_create, delete_adb as adb_delete, execute_adb_sql as adb_execute_sql

app = FastMCP("Autonomous Database MCP")

@app.tool()
def create_adb(name: str, cpu_core_count: int = 1, data_storage_size_in_tbs: int = 1, admin_password: str = None):
    """
    MCP tool to create an Oracle Autonomous Database instance.

    Parameters:
    - name: The display name for the Autonomous Database
    - cpu_core_count: Number of CPU cores (default: 1)
    - data_storage_size_in_tbs: Storage size in terabytes (default: 1)
    - admin_password: The admin password for the database (if not provided, uses ADB_ADMIN_PASSWORD env var)

    Returns the OCID of the created Autonomous Database instance.
    """
    adb_id = adb_create(name, cpu_core_count, data_storage_size_in_tbs, admin_password)
    return f"Created Autonomous Database with ID: {adb_id}"

@app.tool()
def delete_adb(adb_id: str):
    """
    MCP tool to delete an Autonomous Database instance.
    """
    adb_delete(adb_id)
    return f"Deleted Autonomous Database with ID: {adb_id}"

@app.tool()
def execute_adb_sql(adb_id: str, sql_query: str, admin_password: str = None):
    """
    MCP tool to execute an SQL query on an Autonomous Database instance.
    """
    adb_execute_sql(adb_id, admin_password, sql_query)
    return f"Executed SQL query on Autonomous Database with ID: {adb_id}"


if __name__ == "__main__":
    app.run(transport="stdio")