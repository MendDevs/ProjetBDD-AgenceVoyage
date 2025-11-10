#!/usr/bin/env python3
"""
init_db.py

Creates the AgenceVoyage database and imports CSV files found in the repository.
Run: python3 init_db.py

The script prompts for MySQL connection info (host, user, password).
It executes `database.sql` and then imports CSV files using pandas (safe fallback
when LOAD DATA INFILE is not available).
"""
import os
import sys
import getpass
import mysql.connector
import pandas as pd

REPO_DIR = os.path.dirname(__file__)
SQL_FILE = os.path.join(REPO_DIR, 'database.sql')

CSV_MAP = {
    'proprietaire.csv': ('Proprietaire', None),
    'voiture.csv': ('Voiture', None),
    'client.csv': ('Client', None),
    'location.csv': ('Location', None)
}


def get_db_config():
    """Get database configuration from environment or config file"""
    try:
        # First try to get from .env file
        from dotenv import load_dotenv
        import os
        load_dotenv()
        return {
            'host': os.getenv('DB_HOST', 'localhost'),
            'user': os.getenv('DB_USER', 'root'),
            'password': os.getenv('DB_PASSWORD', ''),
        }
    except ImportError:
        # Fallback to config.py
        try:
            from config import DB_CONFIG
            return DB_CONFIG
        except ImportError:
            # Default values if no config is found
            return {
                'host': 'localhost',
                'user': 'root',
                'password': ''
            }

def connect_mysql():
    """Connect to MySQL using configuration"""
    config = get_db_config()
    return mysql.connector.connect(**config)


def execute_sql_file(conn, sql_path):
    """Execute SQL statements from a file.

    This parser supports custom DELIMITER directives (for procedures/triggers)
    and executes statements one by one. It avoids using cursor.execute(..., multi=True)
    which is not available on all connector cursors.
    """
    cursor = conn.cursor()
    delimiter = ';'
    statement = ''
    with open(sql_path, 'r', encoding='utf-8') as f:
        for raw_line in f:
            line = raw_line.rstrip('\n')
            stripped = line.strip()
            # Skip empty lines and comments
            if not stripped or stripped.startswith('--'):
                continue
            # Handle DELIMITER change
            if stripped.upper().startswith('DELIMITER'):
                parts = stripped.split()
                if len(parts) >= 2:
                    delimiter = parts[1]
                else:
                    delimiter = ';'
                continue

            statement += line + '\n'

            # Check if the statement ends with the current delimiter
            if stripped.endswith(delimiter):
                # Remove the delimiter from the end
                exec_stmt = statement.rstrip()[:-len(delimiter)].strip()
                if exec_stmt:
                    try:
                        cursor.execute(exec_stmt)
                    except Exception as e:
                        print(f"Error executing statement:\n{exec_stmt}\nError: {e}")
                        cursor.close()
                        raise
                # Reset for next statement
                statement = ''

    # If any trailing statement remains, execute it
    if statement.strip():
        try:
            cursor.execute(statement)
        except Exception as e:
            print(f"Error executing trailing statement:\n{statement}\nError: {e}")
            cursor.close()
            raise

    conn.commit()
    cursor.close()


def sanitize_df(df):
    # Replace common 'NULL' strings and NaN with None for connector
    df = df.replace({'NULL': None})
    df = df.where(pd.notnull(df), None)
    return df


def insert_dataframe(conn, table, df):
    if df is None or df.empty:
        print(f"No data to insert for {table}")
        return
    df = sanitize_df(df)
    cols = list(df.columns)
    placeholders = ','.join(['%s'] * len(cols))
    colnames = ','.join([f"`{c}`" for c in cols])
    sql = f"INSERT INTO {table} ({colnames}) VALUES ({placeholders})"
    data = [tuple(row) for row in df[cols].itertuples(index=False, name=None)]
    cursor = conn.cursor()
    try:
        cursor.executemany(sql, data)
        conn.commit()
        print(f"Inserted {cursor.rowcount} rows into {table}")
    except Exception as e:
        conn.rollback()
        print(f"Error inserting into {table}: {e}")
    finally:
        cursor.close()


def import_csvs(conn):
    # For each known CSV attempt to import
    # Import in safe order and with special handling for Location
    for fname, (table, _) in CSV_MAP.items():
        path = os.path.join(REPO_DIR, fname)
        if not os.path.exists(path):
            print(f"CSV not found, skipping: {path}")
            continue
        print(f"Reading {path}...")
        try:
            df = pd.read_csv(path, sep=';', dtype=str, encoding='utf-8')
        except Exception as e:
            print(f"Could not read {path}: {e}")
            continue

        if table.lower() == 'location':
            # For locations, insert row-by-row so a bad row doesn't stop the whole import
            insert_locations_rowwise(conn, df)
        else:
            insert_dataframe(conn, table, df)

        # After importing voitures, ensure 'etat' is set to 'disponible' for all rows
        if table.lower() == 'voiture':
            try:
                cur = conn.cursor()
                cur.execute("UPDATE Voiture SET etat = 'disponible' WHERE etat IS NULL OR etat = ''")
                conn.commit()
                cur.close()
                print('Ensured Voiture.etat defaults to disponible')
            except Exception as e:
                print(f'Warning: could not enforce Voiture.etat default: {e}')


def insert_locations_rowwise(conn, df):
    """Insert Location rows one-by-one with validation against Voiture and Client."""
    if df is None or df.empty:
        print('No Location data to insert')
        return

    df = sanitize_df(df)
    cur = conn.cursor()
    inserted = 0
    skipped = 0
    for i, row in df.iterrows():
        immat = row.get('immat') or row.get('Immat')
        codeC = row.get('CodeC') or row.get('codeC') or row.get('codec')
        numloc = row.get('numloc')
        try:
            # Check voiture exists and is available
            cur.execute('SELECT etat FROM Voiture WHERE immat = %s', (immat,))
            res = cur.fetchone()
            if not res:
                print(f"Skipping Location {numloc}: Voiture {immat} not found")
                skipped += 1
                continue
            v_etat = res[0]
            if v_etat is None or v_etat != 'disponible':
                # Attempt to set it to disponible for initial import
                print(f"Voiture {immat} has state '{v_etat}'; setting to 'disponible' for import")
                cur.execute("UPDATE Voiture SET etat = 'disponible' WHERE immat = %s", (immat,))
                conn.commit()

            # Build insert values using available columns
            cols = [c for c in df.columns]
            placeholders = ','.join(['%s'] * len(cols))
            colnames = ','.join([f"`{c}`" for c in cols])
            sql = f"INSERT INTO Location ({colnames}) VALUES ({placeholders})"
            values = [row[c] for c in cols]
            cur.execute(sql, tuple(values))
            conn.commit()
            inserted += 1
        except Exception as e:
            conn.rollback()
            print(f"Error inserting row numloc={numloc}, immat={immat}: {e}")
            skipped += 1
            continue

    cur.close()
    print(f'Inserted {inserted} Location rows, skipped {skipped}')


def main():
    print("AgenceVoyage DB initializer")
    try:
        print("Connecting to database using configuration...")
        conn = connect_mysql()
    except Exception as e:
        print(f"Cannot connect to MySQL: {e}")
        sys.exit(1)

    try:
        print('Executing schema (this may take a while)...')
        execute_sql_file(conn, SQL_FILE)
        print('Schema executed successfully.')

        # Now connect to the created database to insert data
        conn.database = 'AgenceVoyage'
        import_csvs(conn)

        print('Initialization finished.')
    finally:
        conn.close()


if __name__ == '__main__':
    main()
