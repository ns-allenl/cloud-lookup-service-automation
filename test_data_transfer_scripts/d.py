import os
import glob
import json
import psycopg2
import pymysql
import yaml
from pathlib import Path

# -------------------------------
# --- 載入 YAML 配置 ---
# -------------------------------
def load_config():
    """Load database configuration from YAML file"""
    config_path = Path(__file__).parent.parent / "automation_framework" / "configs" / "test_config.yaml"
    
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found at {config_path}")
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            db_configs = config.get('databases', {})
            
            # Adjust database hosts based on environment
            import os
            if os.path.exists("/.dockerenv"):
                # Running in container, use container_host
                for db_name, db_config in db_configs.items():
                    if 'container_host' in db_config:
                        db_config['host'] = db_config['container_host']
                        print(f"Using container host for {db_name}: {db_config['host']}")
            
            return db_configs
    except Exception as e:
        raise Exception(f"Error loading config file {config_path}: {e}")

# Load database configurations
db_configs = load_config()

postgres_conn_params = {
    'host': db_configs.get('postgres', {}).get('host', '127.0.0.1'),
    'port': db_configs.get('postgres', {}).get('port', 5432),
    'dbname': db_configs.get('postgres', {}).get('dbname', 'releasedb'),
    'user': db_configs.get('postgres', {}).get('user', 'postgres'),
    'password': db_configs.get('postgres', {}).get('password', '')
}

mysql_conn_params = {
    'host': db_configs.get('mysql', {}).get('host', '127.0.0.1'),
    'port': db_configs.get('mysql', {}).get('port', 3306),
    'user': db_configs.get('mysql', {}).get('user', 'admin'),
    'password': db_configs.get('mysql', {}).get('password', ''),
    'db': db_configs.get('mysql', {}).get('db', 'customer_access_utf8')
}

redshift_conn_params = {
    'host': db_configs.get('redshift', {}).get('host', '127.0.0.1'),
    'port': db_configs.get('redshift', {}).get('port', 5439),
    'user': db_configs.get('redshift', {}).get('user', 'admin'),
    'password': db_configs.get('redshift', {}).get('password', ''),
    'dbname': db_configs.get('redshift', {}).get('dbname', 'dev')
}

# -------------------------------
# --- 讀取檔案並按來源收集 Keys ---
# -------------------------------
def gather_keys_by_source(directories):
    """
    從指定目錄中的 .jsonl 檔案讀取資料，並根據檔案來源將 keys 分類。
    """
    # 建立檔案前綴與其對應的 DB 表格及 key 欄位的映射關係
    source_map = {
        'n_nrds_v4': {'table': 'n_nrds_v4', 'key_field': 'sha256'},
        'n_nods_v4': {'table': 'n_nods_v4', 'key_field': 'sha256'},
        'normalized_domains_v4': {'table': 'normalized_domains_v4', 'key_field': 'sha256'},
        'normalized_urls_v4': {'table': 'normalized_urls_v4', 'key_field': 'sha256'},
        'inline_db': {'table': 'inline_db', 'key_field': 'domain'},
        'urlc_release': {'table': 'urlc.urlc_release', 'key_field': 'url'}
    }

    # 初始化一個字典來存放每個表格對應的 keys 集合
    keys_by_table = {info['table']: set() for info in source_map.values()}

    for directory in directories:
        if not os.path.isdir(directory):
            print(f"Warning: Directory '{directory}' not found. Skipping.")
            continue

        search_path = os.path.join(directory, '*.jsonl')
        for filepath in glob.glob(search_path):
            filename = os.path.basename(filepath)
            matched_source = None

            # 根據檔案名稱判斷其來源
            for prefix in source_map:
                if filename.startswith(prefix):
                    matched_source = prefix
                    break

            if not matched_source:
                continue

            table_name = source_map[matched_source]['table']
            key_field = source_map[matched_source]['key_field']

            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    for line in f:
                        try:
                            data = json.loads(line.strip())
                            if key_field in data and data[key_field]:
                                keys_by_table[table_name].add(data[key_field])
                        except json.JSONDecodeError:
                            print(f"Warning: Skipping malformed JSON line in {filepath}")
            except Exception as e:
                print(f"Error reading file {filepath}: {e}")

    return keys_by_table

# -------------------------------
# --- 資料庫刪除 (Delete) 函式 (不需變動) ---
# -------------------------------
def delete_data_postgres(conn_params, table_name, column_name, keys_to_delete):
    if not keys_to_delete:
        print(f"No keys to delete for PostgreSQL table '{table_name}'. Skipping.")
        return
    conn_str = f"host='{conn_params['host']}' port='{conn_params['port']}' dbname='{conn_params['dbname']}' user='{conn_params['user']}' password='{conn_params['password']}'"
    conn = None
    try:
        conn = psycopg2.connect(conn_str)
        cur = conn.cursor()
        sql = f"DELETE FROM {table_name} WHERE {column_name} IN %s"
        cur.execute(sql, (tuple(keys_to_delete),))
        deleted_count = cur.rowcount
        conn.commit()
        print(f"Deleted {deleted_count} records from PostgreSQL table '{table_name}'.")
    except Exception as e:
        if conn: conn.rollback()
        print(f"Error deleting from PostgreSQL table '{table_name}': {e}")
    finally:
        if conn: cur.close(); conn.close()

def delete_data_mysql(conn_params, table_name, column_name, keys_to_delete):
    if not keys_to_delete:
        print(f"No keys to delete for MySQL table '{table_name}'. Skipping.")
        return
    conn = None
    try:
        conn = pymysql.connect(**conn_params)
        cur = conn.cursor()
        placeholders = ', '.join(['%s'] * len(keys_to_delete))
        sql = f"DELETE FROM {table_name} WHERE {column_name} IN ({placeholders})"
        cur.execute(sql, keys_to_delete)
        deleted_count = cur.rowcount
        conn.commit()
        print(f"Deleted {deleted_count} records from MySQL table '{table_name}'.")
    except Exception as e:
        if conn: conn.rollback()
        print(f"Error deleting from MySQL table '{table_name}': {e}")
    finally:
        if conn: cur.close(); conn.close()

delete_data_redshift = delete_data_postgres

# -------------------------------
# --- 主程式執行區塊 ---
# -------------------------------
if __name__ == '__main__':
    import sys
    
    # Get target directory from command line argument, or use default
    if len(sys.argv) > 1:
        target_directory = sys.argv[1]
        print(f"--- Reading keys from '{target_directory}' directory by source ---")
        target_directories = [target_directory]
    else:
        print("--- Reading keys from 'input/' and 'update/' directories by source ---")
        target_directories = ['input_allen/', 'update_allen/']
    
    keys_by_table = gather_keys_by_source(target_directories)

    # 打印收集到的 keys 摘要
    for table, keys in keys_by_table.items():
        print(f"Found {len(keys)} unique keys for table '{table}'.")

    print("\n--- Starting Cleanup Process ---")

    tables_to_clean = [
        {'deleter': delete_data_postgres, 'table': 'n_nrds_v4', 'column': 'sha256', 'params': postgres_conn_params},
        {'deleter': delete_data_postgres, 'table': 'n_nods_v4', 'column': 'sha256', 'params': postgres_conn_params},
        {'deleter': delete_data_postgres, 'table': 'normalized_domains_v4', 'column': 'sha256', 'params': postgres_conn_params},
        {'deleter': delete_data_postgres, 'table': 'normalized_urls_v4', 'column': 'sha256', 'params': postgres_conn_params},
        {'deleter': delete_data_mysql, 'table': 'inline_db', 'column': 'domain', 'params': mysql_conn_params},
        {'deleter': delete_data_redshift, 'table': 'urlc.urlc_release', 'column': 'url', 'params': redshift_conn_params}
    ]

    for config in tables_to_clean:
        table_name = config['table']
        # 從收集到的字典中，根據表格名稱取得對應的 keys 列表
        keys_for_this_table = list(keys_by_table.get(table_name, set()))

        # 傳入專屬的 keys 列表進行刪除
        config['deleter'](config['params'], table_name, config['column'], keys_for_this_table)

    print("\n--- Cleanup complete. ---")
