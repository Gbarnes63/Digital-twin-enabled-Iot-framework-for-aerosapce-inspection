import pandas as pd
import matplotlib.pyplot as plt
import os
import glob
from pathlib import Path

# Define the relative path to the data directory
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def get_latest_vibration_files():
    """Get the latest vibration raw and summary files from data directory"""
    raw_files = sorted(glob.glob(os.path.join(DATA_DIR, 'vibration_raw_*.csv')))
    summary_files = sorted(glob.glob(os.path.join(DATA_DIR, 'vibration_summary_*.csv')))
    
    if not raw_files:
        print("No vibration raw files found in data directory")
        return []
    
    # Return all files as pairs
    files = []
    for raw_file in raw_files:
        basename = os.path.basename(raw_file)
        # Extract timestamp from filename: vibration_raw_YYYYMMDD_HHMMSS.csv
        timestamp = basename.replace('vibration_raw_', '').replace('.csv', '')
        summary_file = os.path.join(DATA_DIR, f'vibration_summary_{timestamp}.csv')
        
        files.append({
            "label": f"Vibration {timestamp}",
            "raw": raw_file,
            "summary": summary_file
        })
    
    return files

def process_vibration_plots(label, raw_path, summary_path):
    """Plot vibration data from raw CSV file"""
    try:
        # Load the Raw Data
        df_raw = pd.read_csv(raw_path)
        
        print(f"Processing {label}...")
        print(f"  Columns found: {df_raw.columns.tolist()}")
        print(f"  Rows: {len(df_raw)}")
        
        # Identify x, y, z columns - handle both Raw_X and X formats
        x_col = next((c for c in df_raw.columns if c.lower() in ['x', 'raw_x']), None)
        y_col = next((c for c in df_raw.columns if c.lower() in ['y', 'raw_y']), None)
        z_col = next((c for c in df_raw.columns if c.lower() in ['z', 'raw_z']), None)
        
        if not all([x_col, y_col, z_col]):
            print(f"  Error: Could not find X, Y, Z columns in {raw_path}")
            return False
        
        target_cols = [x_col, y_col, z_col]
        
        # Requirement: Ignore rows where all axes are 0 (sensor dropouts/inactivity)
        df_filtered = df_raw[(df_raw[target_cols] != 0).any(axis=1)].reset_index(drop=True)
        print(f"  Rows after filtering zeros: {len(df_filtered)}")
        
        # Create figure with subplots
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        
        # Colors: Red (X), Green (Y), Blue (Z)
        colors = {x_col: 'red', y_col: 'green', z_col: 'blue'}
        axis_labels = {x_col: 'X', y_col: 'Y', z_col: 'Z'}
        
        # Plot 1: All axes on same plot
        for col in target_cols:
            ax1.plot(df_filtered.index, df_filtered[col], 
                    color=colors[col], 
                    label=f'{axis_labels[col]}-axis', 
                    linewidth=0.5, alpha=0.8)
        
        ax1.set_title(f"Raw Vibration Data: {label}", fontsize=14, fontweight='bold')
        ax1.set_xlabel("Sample Number")
        ax1.set_ylabel("Amplitude (g)")
        ax1.legend(loc='upper right', fontsize=10)
        ax1.grid(True, linestyle=':', alpha=0.6)
        
        # Plot 2: Individual subplots for each axis
        for idx, col in enumerate(target_cols):
            ax2.plot(df_filtered.index, df_filtered[col], 
                    color=colors[col], 
                    label=f'{axis_labels[col]}-axis', 
                    linewidth=0.7, alpha=0.8)
        
        ax2.set_title("Overlay View: All Axes", fontsize=12, fontweight='bold')
        ax2.set_xlabel("Sample Number")
        ax2.set_ylabel("Amplitude (g)")
        ax2.legend(loc='upper right', fontsize=10)
        ax2.grid(True, linestyle=':', alpha=0.6)
        
        plt.tight_layout()
        
        # Save with timestamp
        timestamp = label.split()[-1]
        save_name = os.path.join(DATA_DIR, f"vibration_plot_{timestamp}.png")
        plt.savefig(save_name, dpi=150)
        plt.close()
        
        print(f"  Plot saved: {save_name}")
        return True

    except FileNotFoundError as e:
        print(f"  File not found: {e}")
        return False
    except Exception as e:
        print(f"  Error processing {label}: {e}")
        return False

def main():
    """Main entry point"""
    print(f"Vibration data plotting utility")
    print(f"Data directory: {DATA_DIR}")
    
    files = get_latest_vibration_files()
    
    if not files:
        print("No vibration files found!")
        return
    
    print(f"\nFound {len(files)} vibration file(s) to process\n")
    
    success_count = 0
    for file_info in files:
        if process_vibration_plots(file_info['label'], file_info['raw'], file_info['summary']):
            success_count += 1
    
    print(f"Completed: {success_count}/{len(files)} plots generated")

if __name__ == "__main__":
    main()