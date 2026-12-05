#!/usr/bin/env python3
"""
Combine all individual JSON files into a single JSON file.
"""

import json
import os
import glob

def combine_json_files():
    """
    Combine all individual food JSON files into one JSON file.
    """
    # Define paths
    datasets_folder = "datasets_sg_hpb"
    output_file = "datasets_sg_hpb/sg_hpb_combined.json"
    
    # Get all JSON files in the datasets_sg_hpb folder
    json_files = glob.glob(os.path.join(datasets_folder, "*.json"))
    
    # Filter out the combined output file if it already exists
    json_files = [f for f in json_files if not f.endswith("sg_hpb_combined.json")]
    
    print(f"Found {len(json_files)} JSON files to combine")
    
    # List to store all food items
    all_food_items = []
    
    # Process each JSON file
    for json_file in sorted(json_files):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                all_food_items.append(data)
                
                if len(all_food_items) % 20 == 0:
                    print(f"Processed {len(all_food_items)} files...")
        
        except Exception as e:
            print(f"Error processing {json_file}: {e}")
    
    # Sort by food_id
    all_food_items.sort(key=lambda x: int(x.get('food_id', 0)))
    
    # Write the combined data to the output file
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_food_items, f, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Successfully combined {len(all_food_items)} food items")
        print(f"✓ Output: {output_file}")
        print(f"✓ File size: {os.path.getsize(output_file) / (1024*1024):.2f} MB")
    
    except Exception as e:
        print(f"Error writing combined file: {e}")

if __name__ == "__main__":
    combine_json_files()

