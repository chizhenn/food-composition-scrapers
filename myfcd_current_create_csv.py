#!/usr/bin/env python3
"""
Essential CSV converter for MyFCD JSON files
Creates CSV with JSON arrays for nutrients by category
"""

import json
import pandas as pd
import os
from typing import Dict, List, Any

def create_csv_row(data: Dict[str, Any]) -> Dict[str, Any]:
    """Create CSV row with JSON arrays for nutrients by category"""
    
    # Basic food information
    row = {
        'ndb_no': data.get('ndb_no', ''),
        'description': data.get('description', ''),
        'food_group': data.get('food_group', ''),
        'url': data.get('url', ''),
        'provider': data.get('provider', ''),
        'image': data.get('image', ''),
        'source': data.get('source', ''),
        'published_date': data.get('published_date', '')
    }
    
    # Process nutrients by category (nested structure)
    nutrients = data.get('nutrients', {})
    category_counter = 1
    
    for category_name, nutrient_list in nutrients.items():
        # Create columns for this category
        category_col = f"category_{category_counter}"
        nutrients_col = f"nutrients_{category_counter}"
        
        row[category_col] = category_name
        row[nutrients_col] = json.dumps(nutrient_list, ensure_ascii=False)
        category_counter += 1
    
    return row

def convert_all_json_to_csv(datasets_dir: str = "datasets_myfcd_current") -> None:
    """Convert all JSON files to one comprehensive CSV"""
    
    print("Creating CSV from JSON files...")
    
    # Get all JSON files
    json_files = [f for f in os.listdir(datasets_dir) if f.endswith('.json') and not f.startswith('summary')]
    
    if not json_files:
        print("ERROR: No JSON files found!")
        return
    
    print(f"Found {len(json_files)} JSON files")
    
    # Process all files
    all_rows = []
    processed = 0
    
    for json_file in sorted(json_files):
        json_path = os.path.join(datasets_dir, json_file)
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            row = create_csv_row(data)
            all_rows.append(row)
            processed += 1
            
            if processed % 50 == 0:
                print(f"Processed {processed}/{len(json_files)} files...")
        
        except Exception as e:
            print(f"ERROR processing {json_file}: {e}")
    
    # Create DataFrame
    df = pd.DataFrame(all_rows)
    
    # Save CSV
    csv_path = os.path.join(datasets_dir, "myfcd_current.csv")
    df.to_csv(csv_path, index=False)
    
    print(f"SUCCESS: CSV created!")
    print(f"File: {csv_path}")
    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    
    return csv_path

def main():
    """Convert all JSON files to CSV"""
    try:
        csv_path = convert_all_json_to_csv()
        
        print(f"\nCSV conversion completed!")
        print(f"Use: pandas.read_csv('myfcd_current.csv')")
        print(f"Parse JSON arrays: json.loads(csv_row['Nutrients_1'])")
        
    except Exception as e:
        print(f"ERROR: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())