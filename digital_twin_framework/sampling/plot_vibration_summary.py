import pandas as pd
import matplotlib.pyplot as plt
import os
import glob

# Define the relative path to the data directory
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def get_latest_vibration_files():
    """Get the latest vibration raw and summary files from data directory"""
    raw_files = sorted(glob.glob(os.path.join(DATA_DIR, 'vibration_raw_*.csv')))
    
    if not raw_files:
        print("No vibration raw files found in data directory")
        return []
    
    files = []
    for raw_file in raw_files:
        basename = os.path.basename(raw_file)
        timestamp = basename.replace('vibration_raw_', '').replace('.csv', '')
        summary_file = os.path.join(DATA_DIR, f'vibration_summary_{timestamp}.csv')
        
        files.append({
            "label": f"Vibration {timestamp}",
            "raw": raw_file,
            "summary": summary_file,
            "timestamp": timestamp
        })
    return files

def process_summary_plots(label, summary_path, timestamp):
    """Plot RMS Magnitude from summary CSV file"""
    try:
        if not os.path.exists(summary_path):
            print(f"  Summary file not found: {summary_path}")
            return False

        df = pd.read_csv(summary_path)
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])
        
        plt.figure(figsize=(12, 6))
        plt.plot(df['Timestamp'], df['RMS Magnitude (m/s²)'], 
                 marker='o', linestyle='-', color='purple', linewidth=1.5, markersize=4)
        
        plt.title(f"Vibration RMS Magnitude: {label}", fontsize=14, fontweight='bold')
        plt.xlabel("Time", fontsize=10)
        plt.ylabel("RMS Magnitude (m/s²)", fontsize=10)
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.xticks(rotation=45)
        plt.tight_layout()

        save_name = os.path.join(DATA_DIR, f"rms_plot_{timestamp}.png")
        plt.savefig(save_name, dpi=150)
        plt.close()
        
        print(f"  RMS plot saved: {save_name}")
        return True
    except Exception as e:
        print(f"  Error processing summary {label}: {e}")
        return False

def process_vibration_plots(label, raw_path, timestamp):
    """Plot raw vibration data (X, Y, Z)"""
    try:
        df_raw = pd.read_csv(raw_path)
        
        # Identify columns
        x_col = next((c for c in df_raw.columns if c.lower() in ['x', 'raw_x']), None)
        y_col = next((c for c in df_raw.columns if c.lower() in ['y', 'raw_y']), None)
        z_col = next((c for c in df_raw.columns if c.lower() in ['z', 'raw_z']), None)
        
        if not all([x_col, y_col, z_col]):
            return False
        
        target_cols = [x_col, y_col, z_col]
        df_filtered = df_raw[(df_raw[target_cols] != 0).any(axis=1)].reset_index(drop=True)
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        colors = {x_col: 'red', y_col: 'green', z_col: 'blue'}
        
        for col in target_cols:
            ax1.plot(df_filtered.index, df_filtered[col], color=colors[col], label=f'{col}', linewidth=0.5)
            ax2.plot(df_filtered.index, df_filtered[col], color=colors[col], alpha=0.6)

        ax1.set_title(f"Raw Data: {label}")
        ax1.legend()
        plt.tight_layout()

        save_name = os.path.join(DATA_DIR, f"vibration_plot_{timestamp}.png")
        plt.savefig(save_name, dpi=150)
        plt.close()
        return True
    except Exception as e:
        print(f"  Error processing raw {label}: {e}")
        return False

def main():
    print("Vibration data analysis utility")
    
    files = get_latest_vibration_files()
    if not files:
        return

    for file_info in files:
        print(f"\nProcessing {file_info['label']}...")
        # Generate the Raw plot
        process_vibration_plots(file_info['label'], file_info['raw'], file_info['timestamp'])
        # Generate the RMS plot from summary
        process_summary_plots(file_info['label'], file_info['summary'], file_info['timestamp'])

if __name__ == "__main__":
    main()