# API Documentation

## MCP Tools

The OCI Voice Copilot provides several tools through the Model Context Protocol (MCP) server that can be used to interact with Oracle Autonomous Databases.

### create_adb

Creates a new Oracle Autonomous Database instance.

**Parameters:**
- `name` (string): The display name and database name for the ADB
- `cpu_core_count` (integer, optional): Number of CPU cores (default: 1)
- `data_storage_size_in_tbs` (integer, optional): Storage size in terabytes (default: 1)
- `admin_password` (string, optional): Admin password (if not provided, uses ADB_ADMIN_PASSWORD env var)

**Returns:**
- String: The OCID of the created Autonomous Database instance

**Example:**
```json
{
  "name": "myapp-db",
  "cpu_core_count": 2,
  "data_storage_size_in_tbs": 1,
  "admin_password": "SecurePassword123!"
}
```

### delete_adb

Deletes an Oracle Autonomous Database instance.

**Parameters:**
- `adb_id` (string): The OCID of the Autonomous Database to delete

**Returns:**
- String: Confirmation message

**Example:**
```json
{
  "adb_id": "ocid1.autonomousdatabase.oc1.eu-frankfurt-1.abtheljsm..."
}
```

### execute_adb_sql

Executes an SQL query on an Oracle Autonomous Database instance.

**Parameters:**
- `adb_id` (string): The OCID of the Autonomous Database
- `sql_query` (string): SQL query to execute
- `admin_password` (string, optional): Admin password (if not provided, uses ADB_ADMIN_PASSWORD env var)

**Returns:**
- String: Confirmation message with execution details

**Example:**
```json
{
  "adb_id": "ocid1.autonomousdatabase.oc1.eu-frankfurt-1.abtheljsm...",
  "sql_query": "SELECT * FROM users WHERE active = 1",
  "admin_password": "SecurePassword123!"
}
```

## Voice Bot Configuration

### Environment Variables

The voice bot requires several environment variables to be configured:

#### Required Variables
- `DEEPGRAM_API_KEY`: Deepgram API key for speech-to-text
- `CARTESIA_API_KEY`: Cartesia API key for text-to-speech
- `CUSTOM_LLM_API_KEY`: API key for the OCI GenAI gateway
- `CUSTOM_LLM_BASE_URL`: Base URL for the OCI GenAI gateway
- `CUSTOM_LLM_MODEL_NAME`: OCI GenAI model name to use
- `OCI_COMPARTMENT_ID`: OCI compartment ID for ADB creation
- `ADB_ADMIN_PASSWORD`: Admin password for Autonomous Database

#### Optional Variables
- `OCI_CONFIG_PROFILE`: OCI config profile name (default: "DEFAULT")
- `ADB_WALLET_PASSWORD`: Wallet password (default: "oracle99")
- `CARTESIA_VOICE_ID`: Cartesia voice ID (default provided)
- `GATEWAY_STRIP_STREAM_OPTIONS`: Set to "1" if your gateway doesn't support stream_options
- `MCP_SERVER_CMD`: Custom MCP server command
- `MCP_SERVER_ARGS`: Custom MCP server arguments

## Error Handling

The system provides comprehensive error handling for common scenarios:

### OCI Authentication Errors
- Verify OCI configuration file
- Check API key permissions
- Ensure correct region and compartment ID

### Database Connection Issues
- Verify wallet files are downloaded
- Check database status (must be AVAILABLE)
- Confirm network connectivity

### Voice Recognition Issues
- Check Deepgram API key and quota
- Ensure clear audio input
- Verify microphone permissions

### OCI GenAI Gateway Issues
- Verify gateway URL and API key
- Check OCI GenAI model availability
- Ensure gateway is running on correct port
- Review gateway logs for OCI authentication issues
- Verify `tool_call: true` and `stream_tool_call: true` in gateway's models.yaml

## Security Considerations

- Never commit `.env` files or OCI configuration files
- Use strong passwords for database instances
- Regularly rotate API keys
- Limit OCI permissions to minimum required
- Use environment variables for all sensitive configuration

## Rate Limits

Be aware of the following rate limits:

- **Deepgram**: Check your plan's rate limits
- **Cartesia**: Check your plan's rate limits
- **OCI**: Follow OCI service limits for Autonomous Database operations
- **OCI GenAI Gateway**: Depends on your specific gateway configuration and OCI GenAI service limits

## Troubleshooting

### Common Issues

1. **"OCI_COMPARTMENT_ID environment variable must be set"**
   - Set the `OCI_COMPARTMENT_ID` environment variable with your compartment OCID

2. **"ADB_ADMIN_PASSWORD environment variable must be set"**
   - Set the `ADB_ADMIN_PASSWORD` environment variable or provide password in function call

3. **Database connection failures**
   - Ensure the database is in AVAILABLE state
   - Check wallet files are properly downloaded
   - Verify network connectivity

4. **Voice recognition not working**
   - Check Deepgram API key and quota
   - Ensure microphone permissions are granted
   - Test with clear audio input

### Debug Mode

Enable debug logging by setting:
```bash
export LOG_LEVEL=DEBUG
```

This will provide detailed logging information for troubleshooting.
