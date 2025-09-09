import os
import oci
import oracledb
from zipfile import ZipFile
import time
import sys
import json
from dotenv import load_dotenv
load_dotenv()

# Handle multiple difference clients calling this module... Different clients may have different config files.
# If you save the config in memory, it will be reused by all clients which we don't want.
# May not matter as each deployment could be for a single use.

# OCI configuration will be loaded lazily when needed
config = None
db_list_client = None
db_client = None
compartment_id = None

def _get_oci_config():
    """Lazy initialization of OCI configuration"""
    global config, db_list_client, db_client, compartment_id
    
    if config is None:
        # Load OCI configuration from environment or config file
        # Set OCI_CONFIG_PROFILE environment variable or use default profile
        config = oci.config.from_file(profile_name=os.getenv("OCI_CONFIG_PROFILE", "DEFAULT"))
        db_list_client = oci.database.DatabaseClient(config)
        db_client = oci.database.DatabaseClient(config)
        
        # Load compartment ID from environment variable
        compartment_id = os.getenv("OCI_COMPARTMENT_ID")
        if not compartment_id:
            raise ValueError("OCI_COMPARTMENT_ID environment variable must be set")
    
    return config, db_list_client, db_client, compartment_id

# Module-level init flag for execute_adb_sql
EXECUTE_ADB_SQL_INIT = False

def create_adb(name: str, cpu_core_count: int = 1, data_storage_size_in_tbs: int = 1, admin_password: str = None):
    """
    Create a new Oracle Autonomous Database instance.
    
    Args:
        name (str): The display name and database name for the ADB
        cpu_core_count (int): Number of CPU cores (default: 1)
        data_storage_size_in_tbs (int): Storage size in terabytes (default: 1)
        admin_password (str): Admin password (if None, uses ADB_ADMIN_PASSWORD env var)
    
    Returns:
        str: The OCID of the created Autonomous Database instance
        
    Raises:
        ValueError: If required environment variables are not set
        Exception: If ADB creation fails
    """
    _, _, db_client, compartment_id = _get_oci_config()
    
    adb_request = oci.database.models.CreateAutonomousDatabaseDetails()

    adb_request.compartment_id = compartment_id
    adb_request.compute_count = cpu_core_count
    adb_request.compute_model = "ECPU"
    adb_request.data_storage_size_in_tbs = data_storage_size_in_tbs
    adb_request.db_name = name
    adb_request.display_name = name
    adb_request.db_workload = "OLTP"
    adb_request.license_model = adb_request.LICENSE_MODEL_BRING_YOUR_OWN_LICENSE
    # Use provided password or load from environment variable
    if admin_password is None:
        admin_password = os.getenv("ADB_ADMIN_PASSWORD")
        if not admin_password:
            raise ValueError("ADB_ADMIN_PASSWORD environment variable must be set or password must be provided")
    adb_request.admin_password = admin_password
    adb_request.is_auto_scaling_enabled = True

    adb_response = db_client.create_autonomous_database(
        create_autonomous_database_details=adb_request,
        retry_strategy=oci.retry.DEFAULT_RETRY_STRATEGY)

    print("Created Automated Database {}".format(adb_response.data.id))

    return adb_response.data.id

def delete_adb(adb_id):
    """
    Delete an Oracle Autonomous Database instance.
    
    Args:
        adb_id (str): The OCID of the Autonomous Database to delete
        
    Returns:
        str: Confirmation message
    """
    _, _, db_client, _ = _get_oci_config()
    response = db_client.delete_autonomous_database(adb_id)
    print(response)
    return "Deleted Autonomous Database"


def update_adb(db_client, adb_id):
    # Create the model and populate the values
    # See: https://docs.cloud.oracle.com/iaas/Content/Database/Tasks/adbcreating.htm
    adb_request = oci.database.models.UpdateAutonomousDatabaseDetails()

    adb_request.cpu_core_count = 2
    adb_request.data_storage_size_in_tbs = 2
    adb_request.is_auto_scaling_enabled = True

    adb_response = db_client.update_autonomous_database(adb_id,
                                                        update_autonomous_database_details=adb_request,
                                                        retry_strategy=oci.retry.DEFAULT_RETRY_STRATEGY)

    print("Created Automated Data Warehouse {}".format(adb_response.data.id))

    return adb_response.data.id


def update_adb_acl(db_client, adb_id):
    # Update adb Access Control List
    adb_request = oci.database.models.UpdateAutonomousDatabaseDetails()

    adb_request.whitelisted_ips = ["1.1.1.1/28", "3.3.3.3"]

    adb_response = db_client.update_autonomous_database(adb_id,
                                                        update_autonomous_database_details=adb_request,
                                                        retry_strategy=oci.retry.DEFAULT_RETRY_STRATEGY)

    print("ATP Shared instance Access Control List is being changed {}".format(adb_response.data.id))

    return adb_response.data.id


def update_adb_license_type(db_client, adb_id):
    # Update adb Licesnse Type
    adb_request = oci.database.models.UpdateAutonomousDatabaseDetails()

    adb_request.license_model = adb_request.LICENSE_MODEL_LICENSE_INCLUDED

    adb_response = db_client.update_autonomous_database(adb_id,
                                                        update_autonomous_database_details=adb_request,
                                                        retry_strategy=oci.retry.DEFAULT_RETRY_STRATEGY)

    print("ATP Shared instance License Type is being changed {}".format(adb_response.data.id))

    return adb_response.data.id

def _get_adb_wallet(adb_id):
    # Get the wallet for the Autonomous Database
    _, _, db_client, _ = _get_oci_config()
    print(f"Getting wallet for {adb_id}")
    wallet_response = db_client.generate_autonomous_database_wallet(autonomous_database_id=adb_id,
        generate_autonomous_database_wallet_details=oci.database.models.GenerateAutonomousDatabaseWalletDetails(
            generate_type=oci.database.models.GenerateAutonomousDatabaseWalletDetails.GENERATE_TYPE_SINGLE,
            password=os.getenv("ADB_WALLET_PASSWORD", "oracle99")
    ))

    # Save the wallet to a file
    with open("adb_wallet.zip", "wb") as wallet_file:
        for chunk in wallet_response.data.raw.stream(1024 * 1024, decode_content=False):
            wallet_file.write(chunk)
    with ZipFile("adb_wallet.zip", "r") as zip_ref:
        zip_ref.extractall("adb_wallet")

    return "Wallet downloaded successfully into adb_wallet folder"


def execute_adb_sql(adb_id, admin_password, sql_query, admin_call=False):
    """
    Execute an SQL query on an Oracle Autonomous Database instance.
    
    Args:
        adb_id (str): The OCID of the Autonomous Database
        admin_password (str): Admin password for the database
        sql_query (str): SQL query to execute
        admin_call (bool): Whether to connect as admin user (default: False)
        
    Returns:
        list or int: Query results (list for SELECT, rowcount for others)
    """
    global EXECUTE_ADB_SQL_INIT
    _, _, db_client, _ = _get_oci_config()
    print(f"Executing SQL query: {sql_query}")
    adb_details = db_client.get_autonomous_database(adb_id).data
    db_name = adb_details.db_name.lower()  # TNS names are usually lowercase
    tns_alias = f"{db_name}_high"

    # Set the wallet location
    wallet_dir = "adb_wallet"

    print(f"Connecting to {tns_alias} with wallet {wallet_dir}")

    if admin_call:
        user = "admin"
    else:
        user = db_name

    # --- INIT LOGIC ---
    if not EXECUTE_ADB_SQL_INIT:
        EXECUTE_ADB_SQL_INIT = True
        # 1. Download wallet
        _get_adb_wallet(adb_id)
        # Create schema (user and password are db_name and admin_password)
        _create_schema(adb_id, admin_password, db_name, admin_password)

    # Connect using oracledb with the wallet
    connection = oracledb.connect(
        user=user,
        password=admin_password,
        dsn=tns_alias,
        config_dir=wallet_dir,
        wallet_location=wallet_dir,
        wallet_password=os.getenv("ADB_WALLET_PASSWORD", "oracle99")
    )

    cursor = connection.cursor()
    cursor.execute(sql_query)

    # Fetch results if it's a SELECT, else return rowcount
    if sql_query.strip().lower().startswith("select"):
        result = cursor.fetchall()
    else:
        result = cursor.rowcount

    cursor.close()
    connection.close()
    return result


def _create_schema(adb_id, admin_password, user, password):
    print(f"Creating schema {user} with password {password}")
    plsql = f'''
    BEGIN

        EXECUTE IMMEDIATE 'CREATE USER {user} IDENTIFIED BY "{password}"';
        EXECUTE IMMEDIATE 'GRANT RESOURCE TO {user}';
        EXECUTE IMMEDIATE 'GRANT CONNECT TO {user}';
        EXECUTE IMMEDIATE 'GRANT UNLIMITED TABLESPACE TO {user}';
    END;
    '''
    return execute_adb_sql(adb_id, admin_password, plsql, True)



def get_tables_metadata(adb_id, admin_password):
    sql = """SELECT
    utc.table_name  AS "Table",
    utc.comments    AS "Label"
FROM
    USER_TAB_COMMENTS utc
ORDER BY
    utc.table_name
    """

    # 2. Call the existing execute_adb_sql function. It will return a list
    #    of tuples, like [('DOCS', 'Docs'), ('ORGS', 'Orgs'), ...].
    raw_results = execute_adb_sql(adb_id, admin_password, sql)

    print("raw_results")
    print(raw_results)
    # 3. Check if the function returned any data.
    if not raw_results or not isinstance(raw_results, list):
        return "No tables with comments were found or an error occurred."

    # 4. Process the list of tuples into the desired string format.
    formatted_parts = []
    for row in raw_results:
        # row[0] is the table_name, row[1] is the comment (label)
        table_name = row[0]
        label = row[1]
        formatted_parts.append(f'Table:"{table_name}", Label: "{label}"')

    print(formatted_parts)

    # 5. Join the individual formatted parts with a semicolon and space.
    return "; ".join(formatted_parts)



