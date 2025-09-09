# OCI Voice Copilot

A voice-enabled AI assistant that integrates with Oracle Cloud Infrastructure (OCI) Autonomous Database through Model Context Protocol (MCP) tools. This project combines speech-to-text, large language model processing, and text-to-speech to create an interactive voice interface for managing Oracle Autonomous Databases - allowing you to create ADB and also execute SQL (DDL & DML) against it.

## Features

- **Voice Interface**: Real-time speech-to-text and text-to-speech using Deepgram and Cartesia
- **OCI Integration**: Create, manage, and interact with Oracle Autonomous Databases
- **MCP Tools**: Extensible tool system using Model Context Protocol
- **OCI Generative AI Integration**: Uses OCI Generative AI Service via OpenAI-compatible gateway

## Architecture

```
Voice Input → Deepgram STT → OCI GenAI (via OpenAI Gateway) → MCP Tools → OCI/ADB → Response → Cartesia TTS → Voice Output
```

## Prerequisites

- Python 3.8 or higher
- Oracle Cloud Infrastructure account with Autonomous Database access
- Deepgram API key for speech-to-text
- Cartesia API key for text-to-speech
- OCI Generative AI Service access
- OpenAI-compatible gateway for OCI GenAI (see setup instructions below)

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/oci-voice-copilot.git
   cd oci-voice-copilot
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up OCI Generative AI Gateway**
   
   This project uses an OpenAI-compatible gateway to access OCI Generative AI Service. You'll need to set up the gateway first:
   
   ```bash
   # Clone the OCI GenAI Gateway (use the forked version with streaming tool-calls support)
   git clone https://github.com/shjanjua/OCI_GenAI_access_gateway.git
   cd OCI_GenAI_access_gateway
   
   # Install gateway dependencies
   pip install -r requirements.txt
   
   # Configure the gateway (see gateway README for detailed setup)
   # Set up OCI config file
   mkdir -p ~/.oci
   # Add your OCI config file to ~/.oci/config
   
   # Start the gateway
   cd app
   python app.py
   # The gateway will run on http://localhost:8088
   ```

4. **Set up OCI configuration**
   ```bash
   # Configure OCI CLI (if not already done)
   oci setup config
   
   # Or set up OCI config file manually
   mkdir -p ~/.oci
   # Add your OCI config file to ~/.oci/config
   ```

5. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your actual values
   ```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and configure the following variables:

#### OCI Configuration
- `OCI_CONFIG_PROFILE`: OCI config profile name (default: "DEFAULT")
- `OCI_COMPARTMENT_ID`: OCI compartment ID for ADB creation

#### Database Configuration
- `ADB_ADMIN_PASSWORD`: Admin password for Autonomous Database
- `ADB_WALLET_PASSWORD`: Wallet password (default: "oracle99")

#### Voice Services
- `DEEPGRAM_API_KEY`: Deepgram API key for speech-to-text
- `CARTESIA_API_KEY`: Cartesia API key for text-to-speech
- `CARTESIA_VOICE_ID`: Cartesia voice ID (default provided)

#### OCI Generative AI Gateway
- `CUSTOM_LLM_API_KEY`: API key for the OCI GenAI gateway (default: "ocigenerativeai")
- `CUSTOM_LLM_BASE_URL`: Base URL for the OCI GenAI gateway (default: "http://localhost:8088/v1")
- `CUSTOM_LLM_MODEL_NAME`: OCI GenAI model name to use (e.g., "cohere.command-latest")

### OCI Configuration

Ensure your OCI configuration file (`~/.oci/config`) contains:

```ini
[DEFAULT]
user=ocid1.user.oc1..your-user-id
fingerprint=your-key-fingerprint
key_file=~/.oci/oci_api_key.pem
tenancy=ocid1.tenancy.oc1..your-tenancy-id
region=your-region
```

### OCI Generative AI Gateway Configuration

The gateway requires specific configuration to work with streaming tool calls. In the gateway's `models.yaml`, ensure you have:

```yaml
tool_call: true
stream_tool_call: true
```

This enables the streaming tool call functionality that this voice copilot requires.

### Important: Gateway Requirements

This voice copilot requires the **forked version** of the OCI GenAI gateway that supports streaming tool calls. The original gateway ([jin38324/OCI_GenAI_access_gateway](https://github.com/jin38324/OCI_GenAI_access_gateway)) doesn't support streaming tool calls, which are essential for this voice interface.

**Use the forked version**: [shjanjua/OCI_GenAI_access_gateway](https://github.com/shjanjua/OCI_GenAI_access_gateway)

This fork includes the necessary modifications to support streaming tool calls that enable real-time voice interactions with database tools.

## Usage

### Running the Voice Bot

```bash
python voicebot.py
```

The voice bot will start and wait for voice input. You can interact with it using voice commands to:

- Create Autonomous Database instances
- Execute SQL queries (DDL & DML)
- Delete database instances

### Available MCP Tools

The system provides the following tools through the MCP server:

1. **create_adb**: Create a new Autonomous Database instance
2. **delete_adb**: Delete an Autonomous Database instance
3. **execute_adb_sql**: Execute SQL queries on a database

### Example Voice Commands

- "Create a new database called 'myapp' with 2 CPU cores"
- "Execute the query 'SELECT * FROM users' on database 'myapp'"
- "Create a table called 'customers' with columns id, name, email"
- "Delete the database 'myapp'"

## Project Structure

```
oci-voice-copilot/
├── voicebot.py          # Main voice bot application
├── mcpsrvr.py           # MCP server for database tools
├── mcptools.py          # Database management functions
├── toolstst.py          # Alternative tools implementation
├── requirements.txt     # Python dependencies
├── .env.example        # Environment variables template
├── .gitignore          # Git ignore rules
├── README.md           # This file
└── adb_wallet/         # Database wallet files (auto-generated)
```

## Development

### Adding New Tools

To add new MCP tools:

1. Add the function to `mcptools.py`
2. Register it in `mcpsrvr.py` using the `@app.tool()` decorator
3. The tool will be automatically available to the voice bot

### Testing

```bash
# Test MCP server directly
python mcpsrvr.py

# Test individual functions
python -c "from mcptools import create_adb; print(create_adb('test-db'))"
```

## Security Considerations

- Never commit `.env` files or OCI configuration files
- Use strong passwords for database instances
- Regularly rotate API keys
- Limit OCI permissions to minimum required
- Use environment variables for all sensitive configuration

## Troubleshooting

### Common Issues

1. **OCI Authentication Errors**
   - Verify OCI configuration file
   - Check API key permissions
   - Ensure correct region and compartment ID

2. **Database Connection Issues**
   - Verify wallet files are downloaded
   - Check database status (must be AVAILABLE)
   - Confirm network connectivity

3. **Voice Recognition Issues**
   - Check Deepgram API key and quota
   - Ensure clear audio input
   - Verify microphone permissions

4. **OCI GenAI Gateway Issues**
   - Verify gateway URL and API key
   - Check OCI GenAI model availability
   - Ensure gateway is running on correct port
   - Review gateway logs for OCI authentication issues
   - Verify `tool_call: true` and `stream_tool_call: true` in gateway's models.yaml
   - **Important**: Use the forked gateway version that supports streaming tool calls

### Debug Mode

Enable debug logging by setting:
```bash
export LOG_LEVEL=DEBUG
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Create an issue in the GitHub repository
- Check the troubleshooting section
- Review OCI documentation for database-related issues

## Acknowledgments

- [Pipecat](https://pipecat.ai/) for the voice AI framework
- [Oracle Cloud Infrastructure](https://cloud.oracle.com/) for database and generative AI services
- [OCI GenAI Access Gateway](https://github.com/jin38324/OCI_GenAI_access_gateway) for the original OpenAI-compatible gateway
- [Forked OCI GenAI Gateway](https://github.com/shjanjua/OCI_GenAI_access_gateway) with streaming tool-calls support
- [Deepgram](https://deepgram.com/) for speech-to-text
- [Cartesia](https://cartesia.ai/) for text-to-speech
