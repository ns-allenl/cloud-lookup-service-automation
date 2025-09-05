import psycopg2
import psycopg2.extras
import pymysql
import json
import os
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
# --- 檔案讀取函式 ---
# -------------------------------
def read_jsonl(file_path):
    """讀取 JSONL 檔案，每行解析為一個字典。"""
    data = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    data.append(json.loads(line))
        print(f"Successfully read {len(data)} records from {file_path}")
        return data
    except FileNotFoundError:
        print(f"Error: File not found at {file_path}")
        return []
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON in {file_path}: {e}")
        return []

# -----------------------------------------------------
# --- 資料庫寫入 (Upsert) 函式 (已修改) ---
# -----------------------------------------------------
def upsert_data_postgres(conn_params, table_name, data_list, key_field):
    """
    逐筆檢查、確認並寫入資料到 PostgreSQL。
    如果紀錄存在，詢問是否更新；如果不存在，直接插入。
    """
    if not data_list: return
    conn_str = f"host='{conn_params['host']}' port='{conn_params['port']}' dbname='{conn_params['dbname']}' user='{conn_params['user']}' password='{conn_params['password']}'"
    conn, cur = None, None
    inserted_count, updated_count, skipped_count = 0, 0, 0

    try:
        conn = psycopg2.connect(conn_str)
        cur = conn.cursor()

        for record in data_list:
            key_value = record.get(key_field)
            if key_value is None:
                print(f"Skipping record due to missing key '{key_field}': {record}")
                skipped_count += 1
                continue

            # 1. 檢查紀錄是否存在
            check_sql = f"SELECT * FROM {table_name} WHERE {key_field} = %s"
            cur.execute(check_sql, (key_value,))
            existing_record = cur.fetchone()

            if existing_record:
                # --- 紀錄已存在，詢問是否更新 ---
                colnames = [desc[0] for desc in cur.description]
                existing_dict = dict(zip(colnames, existing_record))

                print("\n" + "-"*25 + f" Record Found in '{table_name}' " + "-"*25)
                print(f"Key: {key_field} = {key_value}")
                print("\n[EXISTING DATA IN DB]:")
                print(json.dumps(existing_dict, indent=2, default=str))
                print("\n[NEW DATA FROM FILE]:")
                print(json.dumps(record, indent=2, default=str))

                # Auto-update in automation environment
                update_cols = {k: v for k, v in record.items() if k != key_field}
                set_clause = ', '.join([f"{col} = %s" for col in update_cols.keys()])
                update_sql = f"UPDATE {table_name} SET {set_clause} WHERE {key_field} = %s"
                update_values = list(update_cols.values()) + [key_value]
                cur.execute(update_sql, tuple(update_values))
                print("--> Record UPDATED automatically.")
                updated_count += 1
            else:
                # --- 紀錄不存在，直接插入 ---
                print(f"\n- Record with key '{key_value}' not found in '{table_name}'. Inserting...")
                columns = record.keys()
                placeholders = ', '.join(['%s'] * len(columns))
                insert_sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})"
                insert_values = tuple(record.get(col) for col in columns)
                cur.execute(insert_sql, insert_values)
                print("--> Record INSERTED.")
                inserted_count += 1

        conn.commit()
        print(f"\nFinished processing for '{table_name}': {inserted_count} inserted, {updated_count} updated, {skipped_count} skipped.")

    except Exception as e:
        if conn: conn.rollback()
        print(f"An error occurred in table '{table_name}': {e}")
    finally:
        if cur: cur.close()
        if conn: conn.close()


def upsert_data_mysql(conn_params, table_name, data_list, key_field):
    """
    逐筆檢查、確認並寫入資料到 MySQL。
    """
    if not data_list: return
    conn, cur = None, None
    inserted_count, updated_count, skipped_count = 0, 0, 0
    try:
        conn = pymysql.connect(**conn_params)
        cur = conn.cursor(pymysql.cursors.DictCursor) # 使用 DictCursor 更方便

        for record in data_list:
            key_value = record.get(key_field)
            if key_value is None:
                print(f"Skipping record due to missing key '{key_field}': {record}")
                skipped_count += 1
                continue

            check_sql = f"SELECT * FROM {table_name} WHERE {key_field} = %s"
            cur.execute(check_sql, (key_value,))
            existing_record = cur.fetchone()

            if existing_record:
                print("\n" + "-"*25 + f" Record Found in '{table_name}' " + "-"*25)
                print(f"Key: {key_field} = {key_value}")
                print("\n[EXISTING DATA IN DB]:")
                print(json.dumps(existing_record, indent=2, default=str))
                print("\n[NEW DATA FROM FILE]:")
                print(json.dumps(record, indent=2, default=str))

                # Auto-update in automation environment
                update_cols = {k: v for k, v in record.items() if k != key_field}
                set_clause = ', '.join([f"`{col}` = %s" for col in update_cols.keys()])
                update_sql = f"UPDATE {table_name} SET {set_clause} WHERE {key_field} = %s"
                update_values = list(update_cols.values()) + [key_value]
                cur.execute(update_sql, tuple(update_values))
                print("--> Record UPDATED automatically.")
                updated_count += 1
            else:
                print(f"\n- Record with key '{key_value}' not found in '{table_name}'. Inserting...")
                columns = record.keys()
                placeholders = ', '.join(['%s'] * len(columns))
                insert_sql = f"INSERT INTO {table_name} (`{'`, `'.join(columns)}`) VALUES ({placeholders})"
                insert_values = tuple(record.get(col) for col in columns)
                cur.execute(insert_sql, insert_values)
                print("--> Record INSERTED.")
                inserted_count += 1

        conn.commit()
        print(f"\nFinished processing for '{table_name}': {inserted_count} inserted, {updated_count} updated, {skipped_count} skipped.")

    except Exception as e:
        if conn: conn.rollback()
        print(f"An error occurred in table '{table_name}': {e}")
    finally:
        if cur: cur.close()
        if conn: conn.close()

# Redshift 函式指向 PostgreSQL 的版本
upsert_data_redshift = upsert_data_postgres

# -------------------------------
# --- 主程式執行區塊 (已更新) ---
# -------------------------------
if __name__ == '__main__':
    # --- 完整的檔案與資料庫對應關係 ---
    ALL_FILES_CONFIG = {
        'n_nrds_v4_update_input.jsonl': {'upserter': upsert_data_postgres, 'table': 'n_nrds_v4', 'params': postgres_conn_params, 'key_field': 'sha256'},
        'n_nods_v4_update_input.jsonl': {'upserter': upsert_data_postgres, 'table': 'n_nods_v4', 'params': postgres_conn_params, 'key_field': 'sha256'},
        'normalized_domains_v4_update_input.jsonl': {'upserter': upsert_data_postgres, 'table': 'normalized_domains_v4', 'params': postgres_conn_params, 'key_field': 'sha256'},
        'normalized_urls_v4_update_input.jsonl': {'upserter': upsert_data_postgres, 'table': 'normalized_urls_v4', 'params': postgres_conn_params, 'key_field': 'sha256'},
        'inline_db_update_input.jsonl': {'upserter': upsert_data_mysql, 'table': 'inline_db', 'params': mysql_conn_params, 'key_field': 'domain'},
        'urlc_release_update_input.jsonl': {'upserter': upsert_data_redshift, 'table': 'urlc.urlc_release', 'params': redshift_conn_params, 'key_field': 'url'}
    }

    # --- 控制中心 ---
    import sys
    
    # Get data directory from command line argument, or use default
    if len(sys.argv) > 1:
        DATA_ROOT_DIR = sys.argv[1]
    else:
        DATA_ROOT_DIR = './input_allen'
    
    print(f"--- Using data directory: {DATA_ROOT_DIR} ---")
    
    # Only process files that actually exist in the directory
    existing_files = []
    for file_name in ALL_FILES_CONFIG.keys():
        full_file_path = os.path.join(DATA_ROOT_DIR, file_name)
        if os.path.exists(full_file_path):
            existing_files.append(file_name)
    
    files_to_process = {name: config for name, config in ALL_FILES_CONFIG.items() if name in existing_files}

    print("--- Starting Data Upsert Process ---")
    for file_name, config in files_to_process.items():
        print("\n" + "="*60)
        print(f"Processing file: {file_name} for table: {config['table']}")
        print("="*60)

        full_file_path = os.path.join(DATA_ROOT_DIR, file_name)
        records = read_jsonl(full_file_path)

        if records:
            # 呼叫新的 upsert 函式，並傳入 key_field
            config['upserter'](config['params'], config['table'], records, config['key_field'])

    print("\n" + "="*60)
    print("Data processing complete.")
