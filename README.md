# CloudLookup Test Automation Framework

🌐 **[中文版](README.md)**

## 📋 Project Overview

The CloudLookup Test Automation Framework is a comprehensive test automation system that integrates with TestRail management system, supporting data validation, database operations, and complete test report generation.

## ✨ Key Features

- 🔄 **Automated Data Testing** - Support for multiple data sources and formats
- 📊 **TestRail Integration** - Automatically upload test results to TestRail
- 💬 **Slack Notifications** - Automatically send test results to Slack channels
- 🗄️ **Multi-Database Support** - PostgreSQL, MySQL, Redshift
- 📈 **Rich Reports** - HTML format reports
- 🐳 **Docker Support** - Containerized deployment and execution
- ⚙️ **Flexible Configuration** - Multiple configuration methods and environment support

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- pip (Python package manager)
- Database connections (PostgreSQL, MySQL, Redshift)

### Installation

```bash
# 1. Clone the project
git clone <your-repo-url>
cd auto4

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure database and TestRail (optional)
cp robin.cfg.example robin.cfg
# Edit robin.cfg and fill in your settings
```

### Basic Usage

```bash
# Run pytest framework tests
python run_automation.py --pytest

# Run pytest tests and upload results to TestRail
python run_automation.py --pytest --robin

# Run CloudLookup business tests
python run_automation.py --case "1.2.1*"

# Run all tests (pytest + business tests)
python run_automation.py --all
```

## 📖 Detailed Usage Guide

### Test Execution Methods

#### 1. Pytest Framework Tests (TestRail Supported)
```bash
# Run basic framework tests
python run_automation.py --pytest

# Run all pytest tests (basic + regression)
python run_automation.py --pytest-all

# Run tests and upload to TestRail
python run_automation.py --pytest --robin

# Run specific test function
python run_automation.py --pytest --robin --test-function test_database_connections
```

#### 2. CloudLookup Business Tests
```bash
# Run specific test case
python run_automation.py --case "1.2.1 URLF ReleaseDB - n_nrds_v4"

# Run test cases matching pattern
python run_automation.py --case "1.2.1*"

# List all available test cases
python run_automation.py --list
```

#### 3. Direct pytest Usage
```bash
cd automation_framework/tests

# Run all marked tests
pytest --robin --tr-config ../../robin.cfg -v

# Run specific test
pytest --robin -k test_database_connections -v
```

### TestRail Integration

The project supports three TestRail configuration methods:

#### Environment Variables (Recommended)
```bash
export TESTRAIL_URL="https://yourcompany.testrail.io/"
export TESTRAIL_USERNAME="your_username@company.com"
export TESTRAIL_PASSWORD="your_api_key"
```

#### Configuration File
Edit `robin.cfg`:
```ini
[API]
url = https://yourcompany.testrail.io/
username = your_username@company.com
password = your_api_key
```

#### Command Line Parameters
```bash
pytest --robin \
  --tr-url "https://yourcompany.testrail.io/" \
  --tr-username "your_username@company.com" \
  --tr-password "your_api_key"
```

### Slack Notification Integration

The test framework supports automatically sending test results to Slack channels.

#### Quick Setup

1. **Create Slack Webhook**:
   - Go to [Slack API](https://api.slack.com/apps) to create a new App
   - Enable Incoming Webhooks
   - Copy the Webhook URL

2. **Configuration Methods**:

```bash
# Method 1: Environment variables (recommended)
export SLACK_WEBHOOK_URL='https://hooks.slack.com/services/YOUR/WEBHOOK/URL'

# Method 2: Configure in robin.cfg
[TESTRUN]
slack_webhook = https://hooks.slack.com/services/YOUR/WEBHOOK/URL
slack_channel = cloud-lookup-service-automation
slack_notify_level = failed  # all/failed/errors
```

For detailed Slack setup instructions, please refer to: [SLACK_SETUP_EN.md](SLACK_SETUP_EN.md)

## 🧪 Test Cases

### Framework Tests
- **C2451964** - `test_database_connections` - Database connectivity test
- **C2451964** - `test_framework_integration` - Framework integration test

### Regression Tests
- **C2451964** - URLF ReleaseDB data testing
- **C2451964** - DynamoDB priority testing
- **C2451964** - Batch job integration testing

## 📁 Project Structure

```
auto4/
├── automation_framework/          # Core test framework
│   ├── core/                     # Core functionality modules
│   │   ├── test_framework.py     # Core framework + compatibility layer
│   │   ├── data_manager.py       # Data management
│   │   └── test_executor.py      # Test executor
│   ├── configs/                  # Configuration files
│   ├── tests/                    # Test cases
│   │   ├── pytest_tests.py       # Basic framework tests
│   │   ├── regression_tests.py   # Regression tests
│   │   └── execution_tests.py    # Business test execution layer
│   └── reports/                  # Test reports
├── test_data/                    # Test data
├── requirements.txt              # Python dependencies
├── robin.cfg                     # TestRail configuration
└── run_automation.py            # Main execution script
```

## 🔧 Configuration

### Database Configuration

Edit `automation_framework/configs/test_config.yaml`:

```yaml
databases:
  postgres:
    host: "localhost"
    port: 5432
    dbname: "test_db"
    user: "test_user"
    password: "test_password"
  
  mysql:
    host: "localhost"
    port: 3306
    db: "test_db"
    user: "test_user"
    password: "test_password"
    
  redshift:
    host: "localhost"
    port: 5439
    dbname: "test_db"
    user: "test_user"
    password: "test_password"
```

### TestRail Configuration

Please refer to [TESTRAIL_SETUP_EN.md](TESTRAIL_SETUP_EN.md) for detailed configuration instructions.

## 📊 Reports

After test execution, you can find reports at the following locations:

- **Pytest HTML Report**: `reports/pytest_report.html`
- **Business Test HTML Report**: `reports/automation_report.html`
- **TestRail Report**: View directly on TestRail website
- **Console Output**: Real-time test results and summary

## 🐳 Docker Support

### Basic Container Operations
```bash
# Build and start container
cd automation_framework/docker
docker-compose up -d

# Run tests in container
cd automation_framework/scripts
./run_container_tests.sh --pytest
```

### TestRail Integration Container Testing
```bash
# Run container tests with TestRail integration
./run_container_tests.sh --pytest --robin

# Run specific test function
./run_container_tests.sh --pytest --robin --test-function test_database_connections
```

### Container Environment Variable Configuration
```bash
# Set TestRail environment variables and start container
export TESTRAIL_URL="https://yourcompany.testrail.io/"
export TESTRAIL_USERNAME="your_username@company.com"
export TESTRAIL_PASSWORD="your_api_key"

# Rebuild container to apply environment variables
cd automation_framework/docker
docker-compose down
docker-compose up -d
```

## 🛠 Troubleshooting

### Common Issues

1. **TestRail Authentication Failed (401)**
   - Check if API key is correct
   - Verify username format is correct

2. **Database Connection Failed**
   - Confirm database service is running
   - Check connection settings

3. **API Rate Limit (429)**
   - Wait 1-2 minutes before retrying
   - Reduce test execution frequency

### Diagnostic Tools

```bash
# Check configuration
python -c "
import configparser
cfg = configparser.ConfigParser()
cfg.read('robin.cfg')
print('Sections:', cfg.sections())
"
```

## 🤝 Contributing

1. Fork the project
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 📞 Support

If you have questions or need assistance, please:

1. Check the [Troubleshooting](#🛠-troubleshooting) section
2. Check existing Issues
3. Create a new Issue describing the problem

## 🔗 Related Documents

- [TestRail Setup Guide](TESTRAIL_SETUP_EN.md)
- [Slack Setup Guide](SLACK_SETUP_EN.md)
- [Architecture Refactoring Plan](ARCHITECTURE_REFACTOR_PLAN.md)

---

**Happy Testing!** 🚀
