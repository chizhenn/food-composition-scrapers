#!/usr/bin/env python3
"""
Script to combine all JSON files in the datasets_myfcd_current folder into a single JSON file.
"""

import json
import os
import glob
from pathlib import Path

def combine_json_files():
    """
    Combine all JSON files in the datasets_myfcd_current folder into a single JSON file.
    """
    # Define paths
    datasets_folder = "datasets_myfcd_current"
    output_file = "datasets_myfcd_current/myfcd_current.json"
    
    # Get all JSON files in the datasets_myfcd_current folder
    json_files = glob.glob(os.path.join(datasets_folder, "*.json"))
    
    # Filter out the output file if it already exists
    json_files = [f for f in json_files if not f.endswith("myfcd_current.json")]
    
    print(f"Found {len(json_files)} JSON files to combine")
    
    # List to store all food items
    all_food_items = []
    
    # Process each JSON file
    for json_file in sorted(json_files):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                all_food_items.append(data)
                print(f"Processed: {os.path.basename(json_file)}")
        except Exception as e:
            print(f"Error processing {json_file}: {e}")
    
    # Use the food items directly without any wrapper
    combined_data = all_food_items
    
    # Write the combined data to the output file
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(combined_data, f, indent=2, ensure_ascii=False)
        print(f"\nSuccessfully combined {len(all_food_items)} food items into {output_file}")
        print(f"File size: {os.path.getsize(output_file) / (1024*1024):.2f} MB")
    except Exception as e:
        print(f"Error writing combined file: {e}")

if __name__ == "__main__":
    combine_json_files()
