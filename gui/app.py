# gui/app.py
from flask import Flask, render_template, send_file
import pandas as pd
import os
import json

app = Flask(__name__, template_folder='templates')

LOG_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'logs', 'activity_log.csv'))
CONNECTED_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'logs', 'connected_clients.json'))

@app.route('/')
def dashboard():
    if not os.path.exists(LOG_FILE_PATH):
        return "Log file not found."

    try:
        df = pd.read_csv(LOG_FILE_PATH, dtype=str)

        # Ensure important columns exist (backwards compatibility)
        if 'Result' not in df.columns:
            df['Result'] = ""

        # convert columns to proper types
        if 'Timestamp' in df.columns:
            df['Timestamp'] = pd.to_datetime(df['Timestamp'], errors='coerce')
            df = df.dropna(subset=['Timestamp'])
        else:
            df['Timestamp'] = pd.to_datetime('now')

        if 'ExecutionTime' in df.columns:
            df['ExecutionTime'] = pd.to_numeric(df['ExecutionTime'], errors='coerce').fillna(0)
        else:
            df['ExecutionTime'] = 0

        # Normalize SlowQuery to boolean
        if 'SlowQuery' in df.columns:
            df['SlowQuery'] = df['SlowQuery'].astype(str).str.lower().isin(['true','1','yes'])
        else:
            df['SlowQuery'] = False

        # Top metrics
        total_unique_clients = int(df['ClientID'].nunique())
        # client counts for pie
        client_counts = df['ClientID'].value_counts().to_dict()

        # slow vs fast counts
        slow_counts = {
            'Slow': int(df['SlowQuery'].sum()),
            'Fast': int((~df['SlowQuery']).sum())
        }

        # Queries per 5-minute interval
        df_temp = df.copy()
        df_temp.set_index('Timestamp', inplace=True)
        five_min_counts_series = df_temp['Query'].resample('5min').count().sort_index()
        five_min_counts = {
            timestamp.strftime('%Y-%m-%d %H:%M'): int(count)
            for timestamp, count in five_min_counts_series.items()
        }

        # connected clients (file-based)
        connected_clients = []
        if os.path.exists(CONNECTED_FILE):
            with open(CONNECTED_FILE, 'r', encoding='utf-8') as f:
                try:
                    connected_clients = json.load(f)
                except:
                    connected_clients = []

        return render_template(
            'dashboard.html',
            total_clients=total_unique_clients,
            current_connected=len(connected_clients),
            connected_clients=connected_clients,
            client_counts=client_counts,
            slow_counts=slow_counts,
            five_min_counts=five_min_counts
        )
    except Exception as e:
        return f"Error loading dashboard: {e}"

@app.route('/client/<client_id>')
def client_details(client_id):
    if not os.path.exists(LOG_FILE_PATH):
        return "Log file not found."

    try:
        df = pd.read_csv(LOG_FILE_PATH, dtype=str)
        # ensure columns exist
        if 'Result' not in df.columns:
            df['Result'] = ""

        # parse timestamp for sorting/display
        if 'Timestamp' in df.columns:
            df['Timestamp'] = pd.to_datetime(df['Timestamp'], errors='coerce')
            df = df.dropna(subset=['Timestamp'])
        else:
            df['Timestamp'] = pd.to_datetime('now')

        # cast SlowQuery
        if 'SlowQuery' in df.columns:
            df['SlowQuery'] = df['SlowQuery'].astype(str).str.lower().isin(['true','1','yes'])
        else:
            df['SlowQuery'] = False

        df_client = df[df['ClientID'].astype(str) == str(client_id)].sort_values(by='Timestamp', ascending=False)

        if df_client.empty:
            return f"No data for client {client_id}"

        total_queries = len(df_client)
        slow_queries = int(df_client['SlowQuery'].sum())

        # classify change vs view
        change_mask = ~df_client['Query'].str.lower().str.strip().str.startswith(('select','show','desc','describe'))
        change_count = int(change_mask.sum())
        view_count = int((~change_mask).sum())

        # prepare records for display
        records = []
        for _, row in df_client.iterrows():
            records.append({
                'Timestamp': row.get('Timestamp').strftime('%Y-%m-%d %H:%M:%S') if not pd.isnull(row.get('Timestamp')) else '',
                'Query': row.get('Query', ''),
                'Result': row.get('Result', '')
            })

        return render_template(
            'client_details.html',
            client_id=client_id,
            total_queries=total_queries,
            slow_queries=slow_queries,
            queries=records,
            change_count=change_count,
            view_count=view_count
        )
    except Exception as e:
        return f"Error loading client details: {e}"

@app.route('/logs')
def logs():
    if not os.path.exists(LOG_FILE_PATH):
        return "Log file not found."

    try:
        df = pd.read_csv(LOG_FILE_PATH, dtype=str)
        # ensure Result exists
        if 'Result' not in df.columns:
            df['Result'] = ""
        logs = df.to_dict(orient='records')
        return render_template('logs.html', logs=logs)
    except Exception as e:
        return f"An error occurred while loading the logs: {str(e)}"

@app.route('/download')
def download():
    if not os.path.exists(LOG_FILE_PATH):
        return "Log file not found."
    return send_file(LOG_FILE_PATH, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')
