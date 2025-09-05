"""
Data Manager Module - Handles all data operations and database interactions
"""
import os
import sys
import time
import logging
import subprocess
import yaml
import psycopg2
import pymysql
from pathlib import Path
from typing import Dict, List


class TimeoutError(Exception):
    """Custom timeout exception"""
    pass


class DataManager:
    """Manages data operations, database connections, and script execution"""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.test_data_root = self.project_root / "test_data"
        self.scripts_path = self.project_root / "test_data_transfer_scripts"
        self.c_script = self.scripts_path / "c.py"
        self.d_script = self.scripts_path / "d.py"
        
        # Initialize logger first
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load configuration from YAML file
        self.config = self._load_config()
        self.table_configs = self.config.get('table_configs', {})
        self.database_configs = self.config.get('databases', {})
        
        # Initialize execution logs
        self.execution_logs = []
    
    def _load_config(self) -> Dict:
        """Load configuration from YAML file"""
        config_path = self.project_root / "automation_framework" / "configs" / "test_config.yaml"
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found at {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                self.logger.info(f"Loaded configuration from {config_path}")
                
                # Adjust database hosts based on environment
                if os.path.exists("/.dockerenv"):
                    # Running in container, use container_host
                    for db_name, db_config in config.get('databases', {}).items():
                        if 'container_host' in db_config:
                            db_config['host'] = db_config['container_host']
                            self.logger.info(f"Using container host for {db_name}: {db_config['host']}")
                
                return config
        except Exception as e:
            raise Exception(f"Error loading config file {config_path}: {e}")
    
    def add_execution_log(self, message: str, level: str = "INFO"):
        """Add execution log message"""
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {level}: {message}"
        self.execution_logs.append(log_entry)
        self.logger.info(message)
    
    def get_execution_logs(self) -> List[str]:
        """Get all execution logs"""
        return self.execution_logs.copy()
    
    def clear_execution_logs(self):
        """Clear execution logs"""
        self.execution_logs.clear()

    def analyze_test_directory(self, test_dir: Path) -> Dict:
        """Analyze test directory structure and determine test scenario"""
        scenario = {"type": None, "files": [], "subdirs": []}
        
        if not test_dir.exists():
            return scenario
            
        files = list(test_dir.glob("*.jsonl"))
        subdirs = [d for d in test_dir.iterdir() if d.is_dir()]
        
        scenario["files"] = files
        scenario["subdirs"] = subdirs
        
        if files and not subdirs:
            scenario["type"] = "simple"  # Type 1: direct files only
        elif subdirs:
            # Check for DB and Update folders (case insensitive)
            has_db_folder = any(d.name.upper() in ["DB", "DDB"] for d in subdirs)
            has_update_folder = any(d.name.upper() == "UPDATE" for d in subdirs)
            
            if has_db_folder and has_update_folder:
                scenario["type"] = "db_update"  # Type 2: DB + Update folders
            else:
                # Check for nested structure - look for DDB and Update folders recursively
                ddb_folders = list(test_dir.rglob("DDB"))
                update_folders = list(test_dir.rglob("Update"))
                
                if ddb_folders and update_folders:
                    scenario["type"] = "db_update"  # Treat nested structure as db_update
                
        return scenario

    def get_data_files_from_directory(self, directory: Path) -> List[Path]:
        """Get all .jsonl files from directory recursively"""
        if not directory.exists():
            return []
        return list(directory.rglob("*.jsonl"))

    def count_records_in_file(self, file_path: Path) -> int:
        """Count records in JSONL file"""
        try:
            count = 0
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        count += 1
            return count
        except Exception as e:
            self.logger.error(f"Error counting records in {file_path}: {e}")
            return 0

    def execute_script(self, script_path: Path, data_directory: str) -> bool:
        """Execute c.py or d.py script with timeout and collect detailed logs"""
        if not script_path.exists():
            self.add_execution_log(f"Script not found: {script_path}", "ERROR")
            return False
        
        try:
            self.add_execution_log(f"Starting script: {script_path.name} on directory: {data_directory}")
            
            env = os.environ.copy()
            env['PYTHONPATH'] = str(self.project_root)
            
            original_cwd = os.getcwd()
            os.chdir(self.scripts_path)
            
            # Execute script with 60 second timeout
            cmd = [sys.executable, str(script_path), data_directory]
            result = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
            
            os.chdir(original_cwd)
            
            # Log script output
            if result.stdout:
                self.add_execution_log(f"Script {script_path.name} stdout:")
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        self.add_execution_log(f"  {line.strip()}")
            
            if result.stderr:
                self.add_execution_log(f"Script {script_path.name} stderr:", "WARNING")
                for line in result.stderr.strip().split('\n'):
                    if line.strip():
                        self.add_execution_log(f"  {line.strip()}", "WARNING")
            
            if result.returncode == 0:
                self.add_execution_log(f"Script {script_path.name} completed successfully (return code: {result.returncode})")
                return True
            else:
                self.add_execution_log(f"Script {script_path.name} failed with return code: {result.returncode}", "ERROR")
                return False
                
        except subprocess.TimeoutExpired:
            self.add_execution_log(f"Script {script_path.name} timed out after 60 seconds", "ERROR")
            return False
        except Exception as e:
            self.add_execution_log(f"Error executing script {script_path.name}: {e}", "ERROR")
            return False

    def get_db_record_count(self, table_name: str, db_type: str) -> int:
        """Get record count from database table"""
        try:
            if db_type.lower() == 'redshift':
                return self._get_redshift_count(table_name)
            elif db_type.lower() == 'mysql':
                return self._get_mysql_count(table_name)
            elif db_type.lower() == 'postgres':
                return self._get_postgres_count(table_name)
            else:
                raise ValueError(f"Unsupported database type: {db_type}")
        except Exception as e:
            self.logger.error(f"Error getting record count for {table_name} ({db_type}): {e}")
            raise  # Re-raise the exception instead of returning 0

    def _get_redshift_count(self, table_name: str) -> int:
        """Get record count from Redshift"""
        try:
            redshift_config = self.database_configs.get('redshift', {})
            
            connection = psycopg2.connect(
                host=redshift_config['host'],
                port=redshift_config['port'],
                database=redshift_config['dbname'],
                user=redshift_config['user'],
                password=redshift_config['password']
            )
            
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                result = cursor.fetchone()
                count = result[0] if result else 0
            
            connection.close()
            return count
            
        except Exception as e:
            self.logger.error(f"Redshift connection failed for {table_name}: {e}")
            raise  # Re-raise the exception instead of returning 0

    def _get_mysql_count(self, table_name: str) -> int:
        """Get record count from MySQL"""
        try:
            mysql_config = self.database_configs.get('mysql', {})
            
            connection = pymysql.connect(
                host=mysql_config['host'],
                port=mysql_config['port'],
                database=mysql_config['db'],
                user=mysql_config['user'],
                password=mysql_config['password']
            )
            
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                result = cursor.fetchone()
                count = result[0] if result else 0
            
            connection.close()
            return count
            
        except Exception as e:
            self.logger.error(f"MySQL connection failed for {table_name}: {e}")
            raise  # Re-raise the exception instead of returning 0

    def _get_postgres_count(self, table_name: str) -> int:
        """Get record count from PostgreSQL"""
        try:
            postgres_config = self.database_configs.get('postgres', {})
            
            connection = psycopg2.connect(
                host=postgres_config['host'],
                port=postgres_config['port'],
                database=postgres_config['dbname'],
                user=postgres_config['user'],
                password=postgres_config['password']
            )
            
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                result = cursor.fetchone()
                count = result[0] if result else 0
            
            connection.close()
            return count
            
        except Exception as e:
            self.logger.error(f"PostgreSQL connection failed for {table_name}: {e}")
            raise  # Re-raise the exception instead of returning 0

    def check_specific_records_exist(self, table_name: str, db_type: str, file_path: Path, key_field: str) -> Dict:
        """Check if specific records from file exist in database"""
        if not file_path.exists():
            return {"exists_count": 0, "file_count": 0, "match": False}
        
        try:
            # Count records in file
            file_count = self.count_records_in_file(file_path)
            
            if file_count == 0:
                return {"exists_count": 0, "file_count": 0, "match": True}
            
            # Get database count
            db_count = self.get_db_record_count(table_name, db_type)
            
            # For now, we'll use a simple comparison
            # In a more sophisticated implementation, we would check specific records
            match = (db_count >= file_count)
            
            return {
                "exists_count": db_count,
                "file_count": file_count,
                "match": match
            }
            
        except Exception as e:
            self.logger.error(f"Error checking records for {table_name}: {e}")
            return {"exists_count": 0, "file_count": 0, "match": False}

    def validate_data_upload(self, test_dir: Path) -> List[Dict]:
        """Validate data upload by comparing file counts with database counts"""
        validation_results = []
        data_files = self.get_data_files_from_directory(test_dir)
        
        for file_path in data_files:
            file_count = self.count_records_in_file(file_path)
            
            # Determine table name and database type from file path and config
            table_info = self._determine_table_info(file_path)
            
            if table_info:
                db_count = self.get_db_record_count(table_info['table'], table_info['db_type'])
                validation_results.append({
                    'file': str(file_path.name),
                    'file_count': file_count,
                    'exists_count': db_count,
                    'match': db_count >= file_count,
                    'table': table_info['table'],
                    'db_type': table_info['db_type']
                })
            else:
                validation_results.append({
                    'file': str(file_path.name),
                    'file_count': file_count,
                    'exists_count': 0,
                    'match': False,
                    'table': 'unknown',
                    'db_type': 'unknown'
                })
        
        return validation_results

    def _determine_table_info(self, file_path: Path) -> Dict:
        """Determine table name and database type from file path"""
        file_name = file_path.name.lower()
        
        # Map file patterns to tables and databases
        for table_name, config in self.table_configs.items():
            file_patterns = config.get('file_patterns', [])
            for pattern in file_patterns:
                if pattern.lower() in file_name:
                    return {
                        'table': table_name,
                        'db_type': config.get('database', 'unknown')
                    }
        
        return None
