#!/usr/bin/env python3
"""
Script to combine all JSON files in the datasets_myfcd_industry folder into a single JSON file.
"""

import json
import os
import glob
from pathlib import Path

def combine_json_files():
    """
    Combine all JSON files in the datasets_myfcd_industry folder into a single JSON file.
    """
    datasets_folder = "datasets_myfcd_industry"
    output_file = "datasets_myfcd_industry/myfcd_industry.json"
    
    json_files = glob.glob(os.path.join(datasets_folder, "*.json"))
    
    json_files = [f for f in json_files if not f.endswith("myfcd_industry.json")]
    
    print(f"Found {len(json_files)} JSON files to combine")
    
    all_food_items = []
    
    for json_file in sorted(json_files):        
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                all_food_items.append(data)
                print(f"Processed: {os.path.basename(json_file)}")
        except Exception as e:
            print(f"Error processing {json_file}: {e}")
    
    combined_data = all_food_items
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(combined_data, f, indent=2, ensure_ascii=False)
        print(f"\nSuccessfully combined {len(all_food_items)} food items into {output_file}")
        print(f"File size: {os.path.getsize(output_file) / (1024*1024):.2f} MB")
    except Exception as e:
        print(f"Error writing combined file: {e}")

if __name__ == "__main__":
    combine_json_files()
